"""Adaptive order-0 model: byte probabilities learned from the bytes coded so far.

Every byte value starts with a count of 1, so nothing ever has probability 0 (the Laplace
estimator). After coding a byte its count grows by ``INCREMENT``. A large increment makes the
model trust what it has seen sooner; the starting counts then matter less. When the total would
pass ``MAX_TOTAL`` every count is halved, which keeps the coder's arithmetic in range and lets
the model forget old statistics a little.

Encoder and decoder build the same model and update it with the same bytes, so they always
agree on the probabilities without sending them.

The coder needs the cumulative count below a symbol, and the decoder must find the symbol whose
cumulative range holds a target. A Fenwick tree (binary indexed tree) gives both, and the update
after each byte, in about log2(256) = 8 steps instead of summing all 256 counts.
"""

from compression_project.arithmetic import MAX_TOTAL, Decoder, Encoder

INCREMENT = 32


class AdaptiveModel:
    def __init__(self, symbols: int = 256) -> None:
        self.size = symbols
        self.top = 1 << (symbols - 1).bit_length()  # highest power of two <= size, for searching
        if self.top > symbols:
            self.top >>= 1
        self._rebuild([1] * symbols)

    def _rebuild(self, counts: list[int]) -> None:
        """Set all counts. ``tree[i]`` (1-based) holds the sum of the ``i & -i`` counts ending at i."""
        self.counts = counts
        self.total = sum(counts)
        self.tree = [0] + counts[:]
        for i in range(1, self.size + 1):
            parent = i + (i & -i)
            if parent <= self.size:
                self.tree[parent] += self.tree[i]

    def _below(self, symbol: int) -> int:
        """Sum of the counts of all symbols smaller than ``symbol``."""
        total = 0
        i = symbol
        while i:
            total += self.tree[i]
            i &= i - 1
        return total

    def _find(self, target: int) -> tuple[int, int]:
        """Return the symbol whose cumulative range holds ``target``, and the count below it."""
        pos = 0
        below = 0
        step = self.top
        while step:
            nxt = pos + step
            if nxt <= self.size and below + self.tree[nxt] <= target:
                pos = nxt
                below += self.tree[nxt]
            step >>= 1
        return pos, below

    def _update(self, symbol: int) -> None:
        self.counts[symbol] += INCREMENT
        self.total += INCREMENT
        if self.total > MAX_TOTAL:
            self._rebuild([(c + 1) // 2 for c in self.counts])
            return
        i = symbol + 1
        while i <= self.size:
            self.tree[i] += INCREMENT
            i += i & -i

    def encode(self, encoder: Encoder, symbol: int) -> None:
        low = self._below(symbol)
        encoder.encode(low, low + self.counts[symbol], self.total)
        self._update(symbol)

    def decode(self, decoder: Decoder) -> int:
        symbol, low = self._find(decoder.target(self.total))
        decoder.decode(low, low + self.counts[symbol], self.total)
        self._update(symbol)
        return symbol
