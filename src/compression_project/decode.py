"""Decoder entry point: the inverse of ``encode``."""

from compression_project.predictor import decompress


def read_varint(data: bytes) -> tuple[int, int]:
    """Return the varint at the start of ``data`` and the number of bytes it used."""
    n = shift = pos = 0
    while True:
        byte = data[pos]
        pos += 1
        n |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return n, pos


def decode(encoded: bytes) -> bytes:
    """Reconstruct the original bytes from ``encode`` output alone."""
    length, start = read_varint(encoded)
    return decompress(encoded, start, length)
