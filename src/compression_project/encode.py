"""Encoder entry point.

Format (varints: 7 bits per byte, high bit set on all but the last byte):

- the input length;
- one method byte: ``STORED`` (the input follows as it is), ``PREDICTED`` or ``LIGHT``
  (predicted without the word input, for data that needs many decisions per byte);
  ``PARTS`` is added to either when the parts of the file have layouts of their own;
- for ``PREDICTED`` and ``LIGHT``: the layout as two varints (``period`` and ``distance``, see
  ``structure.py``); the code tree (``codetree.py``) as a varint size followed by its code
  lengths, coded with the text inputs of the predictor (size 0: the plain eight-bit tree);
  with ``PARTS``, the number of parts and a layout (two varints) for each;
  then the bits written by the learning predictor (``predictor.py``), which also carry, for
  each block of 4096 bytes, whether it is stored as it is.

The encoder does not know what kind of data it gets. It measures the layout and the code tree
from the data, and data that does not compress at all (already compressed, random) is stored,
so the output is never more than a few bytes longer than the input.
"""

from compression_project.codetree import FLAT, alphabetic_lengths
from compression_project.predictor import compress
from compression_project.structure import find_layout, find_parts, stored_blocks

STORED, PREDICTED, LIGHT, PARTS = 0, 1, 2, 4
TREE_LIMIT = 7  # use a code tree only if it saves at least one decision in eight
WORK_LIMIT = 6  # above this many decisions per byte the text inputs go without the word input


def write_varint(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    out.append(n)
    return bytes(out)


def choose_tree(data: bytes) -> tuple[list[int], bytes, bool]:
    """The code lengths to use for ``data``, their coded form (empty for the plain tree) and
    whether the data needs more than ``WORK_LIMIT`` decisions per byte.

    A tree costs its description (about 30 to 120 bytes) and saves time in proportion to the
    decisions it removes, so it is used only when the average code length is short enough.
    """
    lengths = alphabetic_lengths(data)
    decisions = sum(lengths[value] * data.count(value) for value in set(data))
    if not data or decisions > TREE_LIMIT * len(data):
        return FLAT, b"", True
    return lengths, compress(bytes(lengths)), decisions > WORK_LIMIT * len(data)


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    lengths, tree, light = choose_tree(data)
    period, distance = find_layout(data, lengths, light)
    raw = stored_blocks(data)
    parts = find_parts(data, (period, distance), lengths, light, raw)
    coded = compress(data, period, distance, lengths, raw, light, parts)
    method = (LIGHT if light else PREDICTED) | (PARTS if parts else 0)
    body = bytes([method]) + write_varint(period) + write_varint(distance)
    body += write_varint(len(tree)) + tree
    if parts:
        body += write_varint(len(parts))
        for layout in parts:
            body += write_varint(layout[0]) + write_varint(layout[1])
    body += coded
    if len(body) > len(data):
        body = bytes([STORED]) + data
    return write_varint(len(data)) + body
