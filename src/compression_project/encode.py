"""Encoder entry point.

Format (varints: 7 bits per byte, high bit set on all but the last byte):

- the input length;
- one method byte: ``STORED`` (the input follows as it is), ``PREDICTED`` or ``LIGHT``
  (predicted without the word input, for data that needs many decisions per byte);
  ``PARTS`` is added to either when the parts of the file have layouts of their own, and
  ``THIN`` when layouts use two inputs instead of three;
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
from compression_project.structure import find_layout, find_parts, is_text, stored_blocks

STORED, PREDICTED, LIGHT, PARTS, THIN = 0, 1, 2, 4, 8
TREE_LIMIT = 7.8  # use a code tree only if it saves at least one decision in forty
# The work budget, in decisions per byte. Above these the predictor asks fewer inputs:
WORK_LIMIT = 6  # written text goes without the word input
BINARY_LIMIT = 5.5  # other data with the text inputs goes without the word input
THIN_LIMIT = 7  # layouts go with two inputs instead of three


def write_varint(n: int) -> bytes:
    out = bytearray()
    while n >= 0x80:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    out.append(n)
    return bytes(out)


def choose_tree(data: bytes) -> tuple[list[int], bytes]:
    """The code lengths to use for ``data`` and their coded form (empty for the plain tree).

    A tree costs its description (about 30 to 120 bytes) and saves time in proportion to the
    decisions it removes, so it is used only when the average code length is short enough.
    """
    lengths = alphabetic_lengths(data)
    decisions = sum(lengths[value] * data.count(value) for value in set(data))
    if not data or decisions > TREE_LIMIT * len(data):
        return FLAT, b""
    return lengths, compress(bytes(lengths))


def work(data: bytes, lengths: list[int], raw: list[int]) -> float:
    """The decisions the predictor will make, per byte of ``data``: the code length of every
    byte in the tree, where stored blocks (``raw``) count nothing."""
    kept = b"".join(data[i << 12 : (i + 1) << 12] for i, mark in enumerate(raw) if not mark)
    return sum(lengths[value] * kept.count(value) for value in set(kept)) / max(len(data), 1)


def encode(data: bytes) -> bytes:
    """Return the complete compressed file for ``data``."""
    lengths, tree = choose_tree(data)
    raw = stored_blocks(data)
    load = work(data, lengths, raw)
    light = load > (WORK_LIMIT if is_text(data) else BINARY_LIMIT)
    thin = load > THIN_LIMIT
    period, distance = find_layout(data, lengths, light, thin)
    parts = find_parts(data, (period, distance), lengths, light, raw, thin)
    coded = compress(data, period, distance, lengths, raw, light, parts, thin)
    method = (LIGHT if light else PREDICTED) | (PARTS if parts else 0) | (THIN if thin else 0)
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
