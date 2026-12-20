"""Encoder entry point.

Format (varints: 7 bits per byte, high bit set on all but the last byte):

- the input length;
- one method byte: ``STORED`` (the input follows as it is) or ``PREDICTED``;
- for ``PREDICTED``: the layout as two varints (``period`` and ``distance``, see
  ``structure.py``), then the bits written by the learning predictor (``predictor.py``).

The encoder does not know what kind of data it gets. It measures the layout from the data, and
data that does not compress at all (already compressed, random) is stored, so the output is
never more than a few bytes longer than the input.
"""

from compression_project.predictor import compress
from compression_project.structure import find_layout

STORED, PREDICTED = 0, 1


def write_varint(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    out.append(n)
    return bytes(out)


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    period, distance = find_layout(data)
    coded = compress(data, period, distance)
    body = bytes([PREDICTED]) + write_varint(period) + write_varint(distance) + coded
    if len(body) > len(data):
        body = bytes([STORED]) + data
    return write_varint(len(data)) + body
