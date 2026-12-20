"""Encoder entry point.

Format: the input length as a varint (7 bits per byte, high bit set on all but the last byte),
then the bits written by the learning predictor and its arithmetic coder (``predictor.py``).
The decoder stops after that many bytes, so no end-of-data symbol is needed.
"""

from compression_project.predictor import compress


def write_varint(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    out.append(n)
    return bytes(out)


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    return write_varint(len(data)) + compress(data)
