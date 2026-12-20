"""Adaptive order-0 model: byte probabilities learned from the bytes coded so far.

Every byte value starts with a count of 1, so nothing ever has probability 0 (the Laplace
estimator). After coding a byte its count grows by ``INCREMENT``. A large increment makes the
model trust what it has seen sooner; the starting counts then matter less. When the total would
pass ``MAX_TOTAL`` every count is halved, which keeps the coder's arithmetic in range and lets
the model forget old statistics a little.

Encoder and decoder build the same model and update it with the same bytes, so they always
agree on the probabilities without sending them.
"""

from bisect import bisect_right
from itertools import accumulate

from compression_project.arithmetic import MAX_TOTAL, Decoder, Encoder

INCREMENT = 32


class AdaptiveModel:
    def __init__(self, symbols: int = 256) -> None:
        self.counts = [1] * symbols
        self.total = symbols

    def _update(self, symbol: int) -> None:
        self.counts[symbol] += INCREMENT
        self.total += INCREMENT
        if self.total > MAX_TOTAL:
            self.counts = [(c + 1) // 2 for c in self.counts]
            self.total = sum(self.counts)

    def encode(self, encoder: Encoder, symbol: int) -> None:
        low = sum(self.counts[:symbol])
        encoder.encode(low, low + self.counts[symbol], self.total)
        self._update(symbol)

    def decode(self, decoder: Decoder) -> int:
        cumulative = list(accumulate(self.counts))  # cumulative[s] = counts[0] + ... + counts[s]
        symbol = bisect_right(cumulative, decoder.target(self.total))
        high = cumulative[symbol]
        decoder.decode(high - self.counts[symbol], high, self.total)
        self._update(symbol)
        return symbol
