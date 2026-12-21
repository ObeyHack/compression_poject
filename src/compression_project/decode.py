"""Decoder entry point: the inverse of ``encode`` (the format is described in ``encode.py``)."""

from compression_project.codetree import FLAT
from compression_project.predictor import decompress

STORED, PREDICTED, LIGHT = 0, 1, 2


def read_varint(data: bytes, pos: int) -> tuple[int, int]:
    """Return the varint that starts at ``data[pos]`` and the position just after it."""
    n = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        n |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return n, pos


def decode(encoded: bytes) -> bytes:
    """Reconstruct the original bytes from ``encode`` output alone."""
    length, pos = read_varint(encoded, 0)
    method = encoded[pos]
    pos += 1
    if method == STORED:
        return encoded[pos : pos + length]
    period, pos = read_varint(encoded, pos)
    distance, pos = read_varint(encoded, pos)
    size, pos = read_varint(encoded, pos)
    lengths = list(decompress(encoded[: pos + size], pos, 256)) if size else FLAT
    return decompress(encoded, pos + size, length, period, distance, lengths, method == LIGHT)
