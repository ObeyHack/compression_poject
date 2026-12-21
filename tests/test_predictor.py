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


def test_repeated_passage_costs_little_the_second_time():
    rng = random.Random(2)
    letters = b"abcdefghijklmnopqrstuvwxyz "
    passage = bytes(rng.choice(letters) for _ in range(3000))
    once = len(compress(passage))
    twice = len(compress(passage + passage))
    assert twice < once + 100
    assert decompress(compress(passage + passage), 0, 6000) == passage + passage


def test_repeat_that_breaks_off_still_roundtrips():
    rng = random.Random(3)
    passage = bytes(rng.choice(b"abcdef ") for _ in range(400))
    # Copies that agree for a while and then differ exercise dropping and finding a copy.
    data = b"".join(passage[: rng.randrange(8, 400)] + b"#" for _ in range(40))
    assert decompress(compress(data), 0, len(data)) == data


def test_words_in_new_orders_are_cheap():
    rng = random.Random(3)
    words = [b"Information", b"entropy", b"channel", b"capacity", b"divergence", b"code"]
    seps = [b" ", b", ", b". ", b"\n"]
    data = b"".join(rng.choice(words) + rng.choice(seps) for _ in range(1500))
    # log2(6) + log2(4) = 4.6 bits of choice per word of about 9 bytes.
    assert len(compress(data)) < len(data) // 12


@pytest.mark.parametrize("marks", [[0, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 1], [0, 1, 1, 0, 1, 0]])
def test_stored_blocks_roundtrip(marks):
    data = os.urandom(9000) + b"some text that repeats. " * 500
    assert decompress(compress(data, 0, 0, None, marks), 0, len(data)) == data


def test_stored_block_costs_its_length():
    data = os.urandom(4096 * 3)
    assert len(compress(data, 0, 0, None, [1, 1, 1, 1])) <= len(data) + 8


def test_light_roundtrip_and_differs():
    rng = random.Random(4)
    words = [b"alpha ", b"beta ", b"gamma ", b"delta "]
    data = b"".join(rng.choice(words) for _ in range(500))
    light = compress(data, 0, 0, None, None, True)
    assert decompress(light, 0, len(data), 0, 0, None, True) == data
    assert light != compress(data)  # the word input is really left out


def test_parts_switch_the_layout_inside_the_data():
    rng = random.Random(8)
    words = [b"alpha ", b"beta ", b"gamma ", b"delta "]
    text = b"".join(rng.choice(words) for _ in range(4000))[:16384]
    numbers = b"".join((1000 + 3 * i + rng.randint(0, 2)).to_bytes(4, "big") for i in range(4096))
    data = text + numbers
    parts = [(0, 0), (4, 4)]
    coded = compress(data, 0, 0, None, None, False, parts)
    assert decompress(coded, 0, len(data), 0, 0, None, False, parts) == data
    assert len(coded) < len(compress(data)) * 0.8  # one layout for both halves is far worse
