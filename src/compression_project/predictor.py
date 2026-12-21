"""A predictor that learns while it compresses, joined to a binary arithmetic coder.

This is the design of 3Blue1Brown's "Compression is Intelligence, part 3": a model predicts
what comes next, an arithmetic coder turns each prediction into ``-log2 p`` bits, and the model
is trained on the fly by gradient descent on exactly that cost. The decoder holds the same
model, starts it in the same state and repeats the same updates, so both sides always agree on
the prediction without anything extra being sent.

The file is coded one binary decision at a time, so every prediction is a single number: the
probability that the next bit is 1. A byte is the path from the root of a code tree to its leaf
(``codetree.py``): either its eight bits, most significant first, or a shorter path for common
bytes when the encoder measured a tree from the data. "The bits of the current byte seen so
far" below means the node of the tree that is being decided.

**Inputs.** A few simple predictors each look at a different context, together with the bits
of the current byte seen so far. Which contexts depends on the layout the encoder found:

- text (``period == 0``): the previous 1, 2 and 3 bytes; the current word (the letters since
  the last space or punctuation; outside a word this input knows only the tree node, an
  order-0 view); and the repeat input below;
- a layout (``period``, ``distance``): the previous byte; the byte ``distance`` positions back
  (the same byte of the previous number, or the pixel above); and a predicted value. For rows
  (``period == 1``) it is the value the neighbours predict: left + up - upper-left (exact on
  any plane of brightness). For numbers it is the same byte of the last two numbers continued
  in a straight line: 2 * previous - the one before. Both are kept inside 0..255. Each input
  also knows the position inside the number (``pos % period``).

Each context owns a probability that is nudged towards every bit that follows it; it moves
fast when the context is new and more slowly once it has been seen often (step
``1 / (n + 1.5)`` after ``n`` visits). The first input has its own table; the others share one
hashed table, where two contexts landing on the same slot is rare and only costs a slightly
worse prediction, never correctness.

**Repeat input.** Text repeats itself: names, phrases, markup. This is the Lempel-Ziv idea,
used as a prediction instead of a pointer. A dictionary remembers where the last
``REPEAT_KEY`` bytes were seen before. When they come up again, the byte that followed them
last time is taken as a guess for the next byte, and the copy is followed for as long as it
keeps being right. The input's probability says how far to trust the guess; it is learned
like the others, separately for each number of bytes the copy has been right so far (a copy
that has held for ten bytes is trusted more than a fresh one). A wrong bit drops the copy.

**Mixing.** The probabilities are combined by a one-neuron network. With
``stretch(p) = ln(p / (1 - p))`` and ``squash`` its inverse (the logistic function)::

    p = squash(w1 * stretch(p1) + w2 * stretch(p2) + w3 * stretch(p3) + ...)

After the bit is known, each weight takes one gradient step that lowers the coding cost
``-log2 p``: ``w_i += rate * (bit - p) * stretch(p_i)``. Inputs that predicted well gain
weight. When the bit was predicted almost for certain the step is skipped: there is nothing to
learn from it, and skipping saves time. There is one set of weights for each node of the code
tree (the bits seen so far).

**Stored blocks.** At the start of every block of 4096 bytes one decision says whether the
block is stored: then its bytes are coded as eight even decisions each (exactly 8 bits per
byte) and the inputs are not consulted. The encoder chooses (``structure.stored_blocks``); the
probability of a stored block is learned like any context.

**Parts.** A file can hold more than one kind of data (text, then a table, then an image).
The caller may give a layout for each part of ``PART`` bytes; the predictor switches inputs
at the part boundaries and keeps everything it has learned. The text inputs and the layout
inputs have their own sets of weights, so one does not disturb the other.

**Work budget.** The time goes into the decisions: each one asks every input. The encoder
knows the number of decisions before it starts (the code lengths times the byte counts, the
average code length of the course), so it can tell which inputs it can afford. Data that
needs many decisions per byte with the text inputs (program files, databases) is coded
``light``, without the word input: such data has no words, so the input adds little there
and costs a fifth of the time. Data with a layout that needs even more decisions per byte
(noisy sound, photographs) is coded ``thin``, with two layout inputs instead of three: rows
keep the byte before and the byte above, numbers keep the byte before and the trend.

**Coder.** The coder keeps an interval ``[low, high]`` of 32-bit integers, splits it in
proportion to ``p`` and keeps the part of the bit that occurred. When the top byte of ``low``
and ``high`` agree it is written out and the interval is stretched by 256.

Everything is integer arithmetic, so the decoder reproduces the encoder exactly on any machine.
"""

from compression_project.codetree import FLAT, build_tree

MASK32 = 0xFFFFFFFF
TABLE_BITS = 22  # at most this many bits of slots shared by every input but the first
SPREAD = 0x9E3779B1  # odd constant that spreads the tree node over the table
HASH2, HASH3, HASH_WORD = 0x2F0B3A55, 0x6F4F2A13, 0x2545F491  # one odd multiplier per input
WORD_SEED = 0x5BD1E995  # keeps the empty word away from slot 0
LIMIT = 15  # visits after which a context stops slowing down its learning
REPEAT_KEY = 6  # bytes that must repeat before their earlier copy is used as a prediction
REPEAT_MASK = (1 << (8 * REPEAT_KEY)) - 1
BLOCK_BITS = 12  # blocks of 4096 bytes can be stored as they are
BLOCK_MASK = (1 << BLOCK_BITS) - 1
PART_BITS = 14  # each part of 16384 bytes can have its own layout
PART_MASK = (1 << PART_BITS) - 1
SETTLED = 16  # an error this small (in 1/4096) means the bit was predicted: nothing to learn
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
STRETCH_OF = [STRETCH[state >> 6] for state in range(1 << 18)]  # stretch of a state's probability


def _code_bits(symbol, count, p, low, high, value, nxt, coded, out):
    """Code the ``count`` low bits of ``symbol`` (most significant first), each with the same
    probability ``p`` (in 1/4096) of a 1, using the coder of ``_run``.

    Encoding (``out`` is the output) writes the bits; decoding (``out is None``) reads them from
    ``coded`` and returns them as ``symbol``. Returns the symbol and the new coder state.
    """
    p = 1 if p < 1 else min(p, 4095)
    result = 0
    for shift in range(count - 1, -1, -1):
        mid = low + ((high - low) >> 12) * p
        bit = (1 if value <= mid else 0) if out is None else (symbol >> shift) & 1
        if bit:
            high = mid
        else:
            low = mid + 1
        while low ^ high < 0x1000000:
            if out is None:
                value = ((value << 8) & MASK32) | coded[nxt]
                nxt += 1
                if nxt == len(coded):
                    coded += bytes(4096)
            else:
                out.append(high >> 24)
            low = (low << 8) & MASK32
            high = ((high << 8) & MASK32) | 0xFF
        result = (result << 1) | bit
    return result, low, high, value, nxt, coded


def _run(
    source: bytes,
    length: int,
    period: int,
    distance: int,
    lengths: list[int],
    raw: list[int],
    light: bool,
    parts: list[tuple[int, int]],
    thin: bool,
    decoding: bool,
) -> bytes:
    """Code ``length`` bytes in either direction; both directions share every model step.

    Encoding reads the bytes of ``source`` and returns the coded bits. Decoding reads the coded
    bits in ``source`` and returns the bytes. ``period`` and ``distance`` choose the inputs
    (see the module docstring); ``period == 0`` means the text inputs, and ``light`` leaves the
    word input out of them. ``parts``, when not empty, gives the layout of each part instead.
    ``thin`` gives a layout two inputs instead of three.
    """
    squash, stretch, after0, after1 = SQUASH, STRETCH_OF, AFTER0, AFTER1
    codes, child = build_tree(lengths)
    # The shared table: about 48 slots per byte, so a short input does not pay for a big table.
    bits = min(TABLE_BITS, max(16, (length * 48).bit_length()))
    mask, spread = (1 << bits) - 1, SPREAD
    settled = SETTLED
    text = period == 0
    words = text and not light  # the word input is in use
    third = text or not thin  # the third input is in use
    j3 = v3 = s3 = 0
    t1 = [NEW] * (1 << 19)  # first input: indexed directly by (phase, previous byte, tree node)
    table = [NEW] * (1 << bits)  # the other inputs share this hashed table
    # One set of weights per tree node, for the text inputs and for the layout inputs.
    text_weights = [[16384, 16384, 16384, 16384, 16384] for _ in range(256)]
    layout_weights = [[21845, 21845, 21845, 0, 0] for _ in range(256)]
    weights = text_weights if text else layout_weights
    low, high = 0, MASK32
    last4 = 0  # the previous four bytes as one integer
    word = 0  # the letters of the current word, hashed into one integer (0 outside a word)
    j4 = v4 = s4 = 0
    # The repeat input (text only): where the last copy of the recent bytes continues.
    seen: dict[int, int] = {}  # the last REPEAT_KEY bytes as one integer -> position after them
    recent = 0  # the last REPEAT_KEY bytes as one integer
    repeat_at = repeat_len = 0  # where the copy continues, and how many bytes it has been right
    guess = 0  # the code of the byte the copy predicts, or 0 while there is no prediction
    repeats = [NEW] * 32  # indexed by (min(repeat_len, 15), predicted bit)
    j5 = v5 = s5 = expected = trust = gl = 0  # gl: length of the guessed code
    if decoding:
        history = out = bytearray()
        coded = source + bytes(4)  # missing bytes read as 0
        value = int.from_bytes(coded[:4], "big")
        nxt = 4
    else:
        history = source
        out = bytearray()
        coded, value, nxt = b"", 0, 0  # used only when decoding
    flag_state = NEW  # learns how often a block is stored
    stored = 0

    for pos in range(length):
        if parts and pos & PART_MASK == 0:  # a new part: switch to its layout
            period, distance = parts[pos >> PART_BITS]
            text = period == 0
            words = text and not light
            third = text or not thin
            weights = text_weights if text else layout_weights
            if not text:
                guess = repeat_len = 0  # the repeat input belongs to the text inputs
        # --- contexts for this byte ---
        if text:
            b1 = (last4 & 0xFF) << 8
            h2 = ((last4 & 0xFFFF) * HASH2) >> 10
            h3 = ((last4 & 0xFFFFFF) * HASH3) >> 10
            h4 = ((word + WORD_SEED) * HASH_WORD) >> 10
        else:
            phase = pos % period
            near = last4 & 0xFF
            far = history[pos - distance] if pos >= distance else 0
            b1 = ((phase << 8) | near) << 8
            h2 = (((phase << 8) | far) * HASH2) >> 10
            if period == 1:  # rows: the value the left, upper and upper-left neighbours predict
                corner = history[pos - distance - 1] if pos > distance else 0
                guide = near + far - corner
                guide = 0 if guide < 0 else min(guide, 255)
                h3 = ((guide + 0x9E37) * HASH_WORD) >> 10
            else:  # numbers: the same byte of the last two numbers continued in a straight line
                older = history[pos - 2 * distance] if pos >= 2 * distance else 0
                guide = 2 * far - older
                guide = 0 if guide < 0 else min(guide, 255)
                h3 = ((((phase << 8) | guide) + 0x9E37) * HASH_WORD) >> 10
                if not third:
                    h2 = h3  # thin numbers: the trend takes the place of the last number
        if decoding:
            code = cl = 0  # the code of this byte and its length (known only when encoding)
        else:
            code = codes[source[pos]]
            cl = code.bit_length() - 1
        if pos & BLOCK_MASK == 0:  # a new block: is it stored?
            stored, low, high, value, nxt, coded = _code_bits(
                raw[pos >> BLOCK_BITS] if not decoding else 0,
                1,
                flag_state >> 6,
                low,
                high,
                value,
                nxt,
                coded,
                out if not decoding else None,
            )
            flag_state = (AFTER1 if stored else AFTER0)[flag_state]
        if stored:  # eight even decisions: the byte as it is
            byte, low, high, value, nxt, coded = _code_bits(
                0 if decoding else source[pos],
                8,
                2048,
                low,
                high,
                value,
                nxt,
                coded,
                out if not decoding else None,
            )
            node = 256 + byte
        else:
            node = 1  # the node of the code tree this bit decides
            depth = 0
            while node < 256:
                depth += 1
                # --- predict ---
                add = node * spread
                j1 = b1 | node
                j2 = (h2 + add) & mask
                v1 = t1[j1]
                v2 = table[j2]
                s1 = stretch[v1]
                s2 = stretch[v2]
                w = weights[node]
                x = w[0] * s1 + w[1] * s2
                if words:  # the full text inputs: the third and the word input
                    j3 = (h3 + add) & mask
                    j4 = (h4 + add) & mask
                    v3 = table[j3]
                    v4 = table[j4]
                    s3 = stretch[v3]
                    s4 = stretch[v4]
                    x += w[2] * s3 + w[3] * s4
                elif third:
                    j3 = (h3 + add) & mask
                    v3 = table[j3]
                    s3 = stretch[v3]
                    x += w[2] * s3
                if guess:
                    expected = (guess >> (gl - depth)) & 1
                    j5 = trust | expected
                    v5 = repeats[j5]
                    s5 = stretch[v5]
                    x += w[4] * s5
                x >>= 16
                if x > 2047:
                    x = 2047
                elif x < -2047:
                    x = -2047
                p = squash[x + 2048]  # probability of a 1, in 1/4096
                # --- code the bit: split the interval in proportion to p ---
                mid = low + ((high - low) >> 12) * p
                if decoding:
                    bit = 1 if value <= mid else 0
                else:
                    bit = (code >> (cl - depth)) & 1
                if bit:
                    high = mid
                else:
                    low = mid + 1
                while low ^ high < 0x1000000:  # the top bytes agree
                    if decoding:
                        value = ((value << 8) & MASK32) | coded[nxt]
                        nxt += 1
                        if nxt == len(coded):
                            coded += bytes(4096)
                    else:
                        out.append(high >> 24)
                    low = (low << 8) & MASK32
                    high = ((high << 8) & MASK32) | 0xFF
                # --- learn: one gradient step on the cost of this bit, unless it was predicted ---
                err = (bit << 12) - p
                if err > settled or err < -settled:
                    w[0] += (s1 * err) >> 10
                    w[1] += (s2 * err) >> 10
                    after = after1 if bit else after0
                    t1[j1] = after[v1]
                    table[j2] = after[v2]
                    if words:
                        w[2] += (s3 * err) >> 10
                        w[3] += (s4 * err) >> 10
                        table[j3] = after[v3]
                        table[j4] = after[v4]
                    elif third:
                        w[2] += (s3 * err) >> 10
                        table[j3] = after[v3]
                    if guess:
                        w[4] += (s5 * err) >> 10
                        repeats[j5] = after[v5]
                if guess and expected != bit:
                    guess = 0  # the copy was wrong about this byte
                node = child[(node << 1) | bit]
        byte = node - 256
        if decoding:
            out.append(byte)
        last4 = ((last4 << 8) | byte) & MASK32
        if words:
            lower = byte | 32  # upper case letters as lower case
            if 97 <= lower <= 122 or byte >= 128:  # a letter (bytes from 128 on: UTF-8 letters)
                word = (word * HASH2 + lower) & MASK32
            else:
                word = 0
        if text:
            # --- follow the copy, or look for one ---
            if guess:
                repeat_len += 1
                repeat_at += 1
            else:
                repeat_len = 0
            recent = ((recent << 8) | byte) & REPEAT_MASK
            if not repeat_len and recent in seen:
                repeat_at = seen[recent]
                repeat_len = 1
            seen[recent] = pos + 1
            if repeat_len:
                guess = codes[history[repeat_at]]
                gl = guess.bit_length() - 1
                trust = min(repeat_len, 15) << 1
            else:
                guess = 0

    if decoding:
        return bytes(out)
    # Finish: the fewest bytes that name a number inside [low, high] (missing bytes read as 0).
    for count in (1, 2, 3, 4):
        value = high & ~((1 << (32 - 8 * count)) - 1)
        if value >= low:
            out += value.to_bytes(4, "big")[:count]
            break
    return bytes(out)


def compress(
    data: bytes,
    period: int = 0,
    distance: int = 0,
    lengths: list[int] | None = None,
    raw: list[int] | None = None,
    light: bool = False,
    parts: list[tuple[int, int]] | None = None,
    thin: bool = False,
) -> bytes:
    """Return the coded bits of ``data`` (the caller stores the length and the layout).

    ``light`` leaves the word input out of the text inputs (see "Work budget" in the module
    docstring); the caller stores it too. ``parts`` gives a layout for each part of ``PART``
    bytes in place of ``period`` and ``distance`` (see "Parts"), and ``thin`` gives layouts two
    inputs instead of three; the caller stores both as well.

    ``raw`` marks, for each block of 4096 bytes, whether it is stored as it is (1) or predicted
    (0); the marks are coded in the bits, so ``decompress`` does not need them.
    """
    if lengths is None:
        lengths = FLAT
    if raw is None:
        raw = [0] * ((len(data) >> BLOCK_BITS) + 1)
    return _run(data, len(data), period, distance, lengths, raw, light, parts or [], thin, False)


def decompress(
    coded: bytes,
    start: int,
    length: int,
    period: int = 0,
    distance: int = 0,
    lengths: list[int] | None = None,
    light: bool = False,
    parts: list[tuple[int, int]] | None = None,
    thin: bool = False,
) -> bytes:
    """Rebuild ``length`` bytes from the bits of ``coded`` that begin at byte ``start``."""
    if lengths is None:
        lengths = FLAT
    return _run(
        coded[start:], length, period, distance, lengths, [], light, parts or [], thin, True
    )
