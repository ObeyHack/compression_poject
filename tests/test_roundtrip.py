import os
from pathlib import Path

import pytest

from decode import decode
from encode import encode

SAMPLES = sorted((Path(__file__).parent.parent / "data" / "samples").glob("Samp*.bin"))


@pytest.mark.parametrize(
    "data",
    [b"", b"\x00", b"a" * 1000, bytes(range(256)) * 4, os.urandom(4096)],
    ids=["empty", "one-byte", "run", "all-bytes", "random"],
)
def test_roundtrip(data):
    assert decode(encode(data)) == data


@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.name)
def test_roundtrip_samples(path):
    data = path.read_bytes()
    assert decode(encode(data)) == data
