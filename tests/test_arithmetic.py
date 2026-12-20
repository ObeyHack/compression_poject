import random

from compression_project import encode
from compression_project.arithmetic import Decoder, Encoder


def test_coder_roundtrip_with_skewed_ranges():
    rng = random.Random(0)
    total = 1000
    # Symbol 0 is very likely, the rest share a tiny range: exercises the pending-bit path.
    ranges = [(0, 990), (990, 995), (995, 999), (999, 1000)]
    symbols = [rng.choices(range(4), weights=[990, 5, 4, 1])[0] for _ in range(5000)]

    encoder = Encoder()
    for s in symbols:
        encoder.encode(*ranges[s], total)
    decoder = Decoder(encoder.finish())

    decoded = []
    for _ in symbols:
        target = decoder.target(total)
        s = next(i for i, (low, high) in enumerate(ranges) if low <= target < high)
        decoder.decode(*ranges[s], total)
        decoded.append(s)
    assert decoded == symbols


def test_repetitive_input_compresses():
    assert len(encode(b"a" * 10000)) < 200
