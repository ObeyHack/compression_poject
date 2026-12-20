import os
from itertools import pairwise

import pytest

from compression_project.codetree import FLAT, alphabetic_lengths, build_tree
from compression_project.predictor import compress, decompress

SAMPLES = [b"", b"a", b"a" * 5000, b"ab" * 500, bytes(range(256)) * 2, os.urandom(3000)]
SAMPLES.append(b"the quick brown fox jumps over the lazy dog " * 50)


def paths(lengths):
    codes, _ = build_tree(lengths)
    return {value: bin(codes[value])[3:] for value in range(256) if lengths[value]}


@pytest.mark.parametrize("data", SAMPLES)
def test_code_is_prefix_free_and_keeps_byte_order(data):
    found = paths(alphabetic_lengths(data))
    assert set(data) <= set(found)
    codes = [found[value] for value in sorted(found)]
    assert codes == sorted(codes)  # alphabetic: byte order is code order
    for a, b in pairwise(codes):
        assert not b.startswith(a)  # neighbours in sorted order catch every prefix


def test_common_bytes_get_short_codes():
    data = b"e" * 1000 + b"etaoin" * 100 + bytes(range(256))
    lengths = alphabetic_lengths(data)
    assert lengths[ord("e")] < lengths[ord("z")] < 16


def test_flat_tree_is_the_eight_bits():
    assert paths(FLAT) == {value: format(value, "08b") for value in range(256)}


@pytest.mark.parametrize("data", SAMPLES)
def test_roundtrip_with_a_tree(data):
    lengths = alphabetic_lengths(data)
    assert decompress(compress(data, 0, 0, lengths), 0, len(data), 0, 0, lengths) == data


def test_constant_data_takes_one_decision_per_byte():
    data = b"\x00" * 65536
    assert len(compress(data, 0, 0, alphabetic_lengths(data))) < len(compress(data)) // 4
