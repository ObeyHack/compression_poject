"""Integer arithmetic coder (Witten, Neal and Cleary, 1987).

The encoder keeps an interval ``[low, high]`` of ``PRECISION``-bit integers that stands for a
sub-interval of [0, 1). Coding a symbol with probability ``(cum_high - cum_low) / total``
narrows the interval to that symbol's share, so after the whole message its width is the
product of the probabilities and about ``-log2 P(message)`` bits are needed to name a point
inside it (TA 6: at most two bits more than the ideal length).

Bits are sent as soon as they are known:

- the interval lies in the lower half: the next bit is 0, stretch the lower half to [0, 1);
- it lies in the upper half: the next bit is 1, stretch the upper half;
- it straddles the middle but lies in [1/4, 3/4): the next bit is not known yet, but it will be
  followed by its opposite. Stretch the middle half and remember one "pending" opposite bit.

The decoder repeats the same interval arithmetic on the received bits, so both sides stay in
step as long as they use the same probabilities.
"""

PRECISION = 32
FULL = 1 << PRECISION
HALF = FULL >> 1
QUARTER = FULL >> 2
MAX_TOTAL = 1 << 16  # totals must stay well below QUARTER so no symbol gets an empty interval


class Encoder:
    """Turns a sequence of ``(cum_low, cum_high, total)`` ranges into bytes."""

    def __init__(self) -> None:
        self.low = 0
        self.high = FULL - 1
        self.pending = 0
        self.out = bytearray()
        self.byte = 0
        self.nbits = 0

    def _bit(self, bit: int) -> None:
        self.byte = (self.byte << 1) | bit
        self.nbits += 1
        if self.nbits == 8:
            self.out.append(self.byte)
            self.byte = 0
            self.nbits = 0

    def _bit_plus_pending(self, bit: int) -> None:
        self._bit(bit)
        for _ in range(self.pending):
            self._bit(bit ^ 1)
        self.pending = 0

    def encode(self, cum_low: int, cum_high: int, total: int) -> None:
        """Narrow the interval to ``[cum_low, cum_high) / total`` of its current width."""
        width = self.high - self.low + 1
        self.high = self.low + width * cum_high // total - 1
        self.low = self.low + width * cum_low // total
        while True:
            if self.high < HALF:
                self._bit_plus_pending(0)
            elif self.low >= HALF:
                self._bit_plus_pending(1)
                self.low -= HALF
                self.high -= HALF
            elif self.low >= QUARTER and self.high < HALF + QUARTER:
                self.pending += 1
                self.low -= QUARTER
                self.high -= QUARTER
            else:
                break
            self.low <<= 1
            self.high = (self.high << 1) | 1

    def finish(self) -> bytes:
        """Send enough bits to pick a point inside the final interval and return all bytes."""
        self.pending += 1
        self._bit_plus_pending(0 if self.low < QUARTER else 1)
        if self.nbits:
            self.out.append(self.byte << (8 - self.nbits))
        return bytes(self.out)


class Decoder:
    """Reads the bytes written by ``Encoder``; missing bits at the end count as 0."""

    def __init__(self, data: bytes, start: int = 0) -> None:
        self.data = data
        self.pos = start * 8  # position in bits
        self.low = 0
        self.high = FULL - 1
        self.value = 0
        for _ in range(PRECISION):
            self.value = (self.value << 1) | self._bit()

    def _bit(self) -> int:
        index = self.pos >> 3
        bit = (self.data[index] >> (7 - (self.pos & 7))) & 1 if index < len(self.data) else 0
        self.pos += 1
        return bit

    def target(self, total: int) -> int:
        """Return the count in ``[0, total)`` that the next symbol's range must contain."""
        width = self.high - self.low + 1
        return ((self.value - self.low + 1) * total - 1) // width

    def decode(self, cum_low: int, cum_high: int, total: int) -> None:
        """Consume the symbol whose range is ``[cum_low, cum_high)``, exactly as the encoder did."""
        width = self.high - self.low + 1
        self.high = self.low + width * cum_high // total - 1
        self.low = self.low + width * cum_low // total
        while True:
            if self.high < HALF:
                pass
            elif self.low >= HALF:
                self.low -= HALF
                self.high -= HALF
                self.value -= HALF
            elif self.low >= QUARTER and self.high < HALF + QUARTER:
                self.low -= QUARTER
                self.high -= QUARTER
                self.value -= QUARTER
            else:
                break
            self.low <<= 1
            self.high = (self.high << 1) | 1
            self.value = (self.value << 1) | self._bit()
