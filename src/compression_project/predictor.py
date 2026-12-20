"""A predictor that learns while it compresses, joined to a binary arithmetic coder.

This is the design of 3Blue1Brown's "Compression is Intelligence, part 3": a model predicts
what comes next, an arithmetic coder turns each prediction into ``-log2 p`` bits, and the model
is trained on the fly by gradient descent on exactly that cost. The decoder holds the same
model, starts it in the same state and repeats the same updates, so both sides always agree on
the prediction without anything extra being sent.

The file is coded one bit at a time (the eight bits of each byte, most significant first), so
every prediction is a single number: the probability that the next bit is 1.

**Inputs.** Four simple predictors each look at a different context: the previous 1, 2, 3 and 4
bytes, together with the bits of the current byte seen so far. Each context owns a probability
that is nudged towards every bit that follows it; it moves fast when the context is new and
more slowly once it has been seen often (step ``1 / (n + 1.5)`` after ``n`` visits). The
order 2 to 4 contexts share one hashed table; two contexts landing on the same slot is rare
and only costs a slightly worse prediction, never correctness.

**Mixing.** The four probabilities are combined by a one-neuron network. With
``stretch(p) = ln(p / (1 - p))`` and ``squash`` its inverse (the logistic function)::

    p = squash(w1 * stretch(p1) + w2 * stretch(p2) + w3 * stretch(p3) + w4 * stretch(p4))

After the bit is known, each weight takes one gradient step that lowers the coding cost
``-log2 p``: ``w_i += rate * (bit - p) * stretch(p_i)``. Inputs that predicted well gain
weight. There is one set of weights for each position inside the byte (the bits seen so far).

**Coder.** The coder keeps an interval ``[low, high]`` of 32-bit integers, splits it in
proportion to ``p`` and keeps the part of the bit that occurred. When the top byte of ``low``
and ``high`` agree it is written out and the interval is stretched by 256.

Everything is integer arithmetic, so the decoder reproduces the encoder exactly on any machine.
"""

MASK32 = 0xFFFFFFFF
TABLE_BITS = 22  # slots shared by the order 2, 3 and 4 contexts
TABLE_MASK = (1 << TABLE_BITS) - 1
SPREAD = 0x9E3779B1  # odd constant that spreads the partial byte over the table
HASH2, HASH3, HASH4 = 0x2F0B3A55, 0x6F4F2A13, 0x3C6EF372  # one odd multiplier per order
LIMIT = 15  # visits after which a context stops slowing down its learning
NEW = 8192 << 4  # a fresh context: probability 1/2, seen 0 times


def _build_steps() -> tuple[list[int], list[int]]:
    """Tables giving a context's next state after a 0 and after a 1.

    A state is ``probability << 4 | visits``: the probability of a 1 in 1/16384 and the number
    of visits so far (at most ``LIMIT``). After ``n`` visits the probability moves
    ``1 / (n + 1.5)`` of the way to the bit that occurred, so it settles as evidence builds up.
    """
    after0, after1 = [], []
    for q in range(16384):
        for n in range(16):
            step = 65536 * 2 // (2 * n + 3)
            seen = min(n + 1, LIMIT)
            after0.append(((q - ((q * step) >> 16)) << 4) | seen)
            after1.append(((q + (((16384 - q) * step) >> 16)) << 4) | seen)
    return after0, after1


AFTER0, AFTER1 = _build_steps()


def _build_tables() -> tuple[list[int], list[int]]:
    """Integer tables: ``squash`` on -2047..2047 (index + 2048) and ``stretch`` on 0..4095.

    Both work in units of 1/256 for the stretched value and 1/4096 for probabilities. ``squash``
    interpolates 33 exact points of the logistic function; ``stretch`` is its inverse by search.
    """
    points = [1, 2, 3, 6, 10, 16, 27, 45, 73, 120, 194, 310, 488, 747, 1101, 1546, 2047, 2549]
    points += [2994, 3348, 3607, 3785, 3901, 3975, 4022, 4050, 4068, 4079, 4085, 4089, 4092]
    points += [4093, 4094]
    squash = [0] * 4096
    for x in range(-2047, 2048):
        part = x & 127
        cell = (x >> 7) + 16
        squash[x + 2048] = (points[cell] * (128 - part) + points[cell + 1] * part + 64) >> 7
    squash[0] = squash[1]
    stretch = [0] * 4096
    p = 0
    for x in range(-2047, 2048):
        top = squash[x + 2048]
        while p <= top:
            stretch[p] = x
            p += 1
    while p < 4096:
        stretch[p] = 2047
        p += 1
    return squash, stretch


SQUASH, STRETCH = _build_tables()


def compress(data: bytes) -> bytes:
    """Return the coded bits of ``data`` (the length is stored by the caller)."""
    squash, stretch, after0, after1 = SQUASH, STRETCH, AFTER0, AFTER1
    mask, spread = TABLE_MASK, SPREAD
    t1 = [NEW] * 65536  # order 1: indexed directly by (previous byte, partial byte)
    table = [NEW] * (1 << TABLE_BITS)
    weights = [[16384, 16384, 16384, 16384] for _ in range(256)]
    low, high = 0, MASK32
    out = bytearray()
    last4 = 0  # the previous four bytes as one integer

    for byte in data:
        b1 = (last4 & 0xFF) << 8
        h2 = ((last4 & 0xFFFF) * HASH2) >> 10
        h3 = ((last4 & 0xFFFFFF) * HASH3) >> 10
        h4 = (last4 * HASH4) >> 10
        c0 = 1  # the bits of this byte seen so far, behind a leading 1
        for shift in (7, 6, 5, 4, 3, 2, 1, 0):
            bit = (byte >> shift) & 1
            # --- predict ---
            add = c0 * spread
            j1 = b1 | c0
            j2 = (h2 + add) & mask
            j3 = (h3 + add) & mask
            j4 = (h4 + add) & mask
            v1 = t1[j1]
            v2 = table[j2]
            v3 = table[j3]
            v4 = table[j4]
            s1 = stretch[v1 >> 6]
            s2 = stretch[v2 >> 6]
            s3 = stretch[v3 >> 6]
            s4 = stretch[v4 >> 6]
            w = weights[c0]
            x = (w[0] * s1 + w[1] * s2 + w[2] * s3 + w[3] * s4) >> 16
            if x > 2047:
                x = 2047
            elif x < -2047:
                x = -2047
            p = squash[x + 2048]  # probability of a 1, in 1/4096
            # --- code the bit ---
            mid = low + ((high - low) >> 12) * p
            if bit:
                high = mid
            else:
                low = mid + 1
            while (low ^ high) & 0xFF000000 == 0:
                out.append(high >> 24)
                low = (low << 8) & MASK32
                high = ((high << 8) & MASK32) | 0xFF
            # --- learn ---
            err = (bit << 12) - p
            w[0] += (s1 * err) >> 10
            w[1] += (s2 * err) >> 10
            w[2] += (s3 * err) >> 10
            w[3] += (s4 * err) >> 10
            after = after1 if bit else after0
            t1[j1] = after[v1]
            table[j2] = after[v2]
            table[j3] = after[v3]
            table[j4] = after[v4]
            c0 = (c0 << 1) | bit
        last4 = ((last4 << 8) | byte) & MASK32

    # Finish: the fewest bytes that name a number inside [low, high] (missing bytes read as 0).
    for count in (1, 2, 3, 4):
        value = high & ~((1 << (32 - 8 * count)) - 1)
        if value >= low:
            out += value.to_bytes(4, "big")[:count]
            break
    return bytes(out)


def decompress(coded: bytes, start: int, length: int) -> bytes:
    """Rebuild ``length`` bytes from the bits of ``coded`` that begin at byte ``start``."""
    squash, stretch, after0, after1 = SQUASH, STRETCH, AFTER0, AFTER1
    mask, spread = TABLE_MASK, SPREAD
    t1 = [NEW] * 65536
    table = [NEW] * (1 << TABLE_BITS)
    weights = [[16384, 16384, 16384, 16384] for _ in range(256)]
    low, high = 0, MASK32
    out = bytearray()
    last4 = 0
    source = coded[start:] + bytes(4)  # missing bytes read as 0
    value = int.from_bytes(source[:4], "big")
    pos = 4
    end = len(source)

    for _ in range(length):
        b1 = (last4 & 0xFF) << 8
        h2 = ((last4 & 0xFFFF) * HASH2) >> 10
        h3 = ((last4 & 0xFFFFFF) * HASH3) >> 10
        h4 = (last4 * HASH4) >> 10
        c0 = 1
        for _shift in (7, 6, 5, 4, 3, 2, 1, 0):
            # --- predict (identical to compress) ---
            add = c0 * spread
            j1 = b1 | c0
            j2 = (h2 + add) & mask
            j3 = (h3 + add) & mask
            j4 = (h4 + add) & mask
            v1 = t1[j1]
            v2 = table[j2]
            v3 = table[j3]
            v4 = table[j4]
            s1 = stretch[v1 >> 6]
            s2 = stretch[v2 >> 6]
            s3 = stretch[v3 >> 6]
            s4 = stretch[v4 >> 6]
            w = weights[c0]
            x = (w[0] * s1 + w[1] * s2 + w[2] * s3 + w[3] * s4) >> 16
            if x > 2047:
                x = 2047
            elif x < -2047:
                x = -2047
            p = squash[x + 2048]
            # --- read the bit: which part of the interval holds the value ---
            mid = low + ((high - low) >> 12) * p
            if value <= mid:
                bit = 1
                high = mid
            else:
                bit = 0
                low = mid + 1
            while (low ^ high) & 0xFF000000 == 0:
                low = (low << 8) & MASK32
                high = ((high << 8) & MASK32) | 0xFF
                value = ((value << 8) & MASK32) | (source[pos] if pos < end else 0)
                pos += 1
            # --- learn (identical to compress) ---
            err = (bit << 12) - p
            w[0] += (s1 * err) >> 10
            w[1] += (s2 * err) >> 10
            w[2] += (s3 * err) >> 10
            w[3] += (s4 * err) >> 10
            after = after1 if bit else after0
            t1[j1] = after[v1]
            table[j2] = after[v2]
            table[j3] = after[v3]
            table[j4] = after[v4]
            c0 = (c0 << 1) | bit
        byte = c0 & 0xFF
        out.append(byte)
        last4 = ((last4 << 8) | byte) & MASK32
    return bytes(out)
