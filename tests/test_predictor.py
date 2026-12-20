import os
import random

import pytest

from compression_project.predictor import compress, decompress


@pytest.mark.parametrize(
    "data",
    [b"", b"\xff", b"ab" * 500, bytes(range(256)) * 2, os.urandom(2000)],
    ids=["empty", "one-byte", "repeat", "all-bytes", "random"],
)
def test_bits_roundtrip(data):
    assert decompress(compress(data), 0, len(data)) == data


def test_decoder_starts_at_offset():
    data = b"offset " * 50
    assert decompress(b"\x00\x01\x02" + compress(data), 3, len(data)) == data


def test_predictable_input_costs_almost_nothing():
    assert len(compress(b"a" * 10000)) < 100


def test_learns_structure_longer_than_one_byte():
    rng = random.Random(1)
    words = [b"alpha ", b"beta ", b"gamma ", b"delta "]
    data = b"".join(rng.choice(words) for _ in range(2000))
    # Two bits of choice per word of 5 to 6 bytes: far below one bit per byte.
    assert len(compress(data)) < len(data) // 8
