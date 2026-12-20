"""Encoder entry point: adaptive order-0 arithmetic coding.

Format: the input length as a varint (7 bits per byte, high bit set on all but the last byte),
then the arithmetic-coded bytes. The decoder stops after that many symbols, so no end-of-data
symbol is needed.
"""

from compression_project.arithmetic import Encoder
from compression_project.model import AdaptiveModel


def write_varint(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    out.append(n)
    return bytes(out)


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    encoder = Encoder()
    model = AdaptiveModel()
    for byte in data:
        model.encode(encoder, byte)
    return write_varint(len(data)) + encoder.finish()
