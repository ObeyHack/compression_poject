import math
import os
import random
import struct

from compression_project import decode, encode
from compression_project.predictor import compress, decompress
from compression_project.structure import TEXT, find_layout, hints, stored_blocks


def numbers16() -> bytes:
    rng = random.Random(2)
    return b"".join(struct.pack(">H", 1000 + rng.randrange(300)) for _ in range(8000))


def image(width: int = 300, height: int = 80) -> bytes:
    rng = random.Random(3)
    return bytes(
        min(255, max(0, int(120 + 70 * math.sin(x / 25) + 40 * math.cos(y / 9) + rng.gauss(0, 3))))
        for y in range(height)
        for x in range(width)
    )


def test_numbers_are_found_by_their_width():
    assert find_layout(numbers16()) == (2, 2)


def test_rows_are_found_by_their_length():
    assert find_layout(image()) == (1, 300)


def test_written_text_keeps_the_text_inputs():
    rows = "".join(f"{i:05d},item{i % 7},ok\n" for i in range(2000)).encode()
    assert hints(rows)  # lines of equal length look like rows
    assert find_layout(rows) == TEXT


def test_random_data_is_stored():
    data = os.urandom(5000)
    assert len(encode(data)) <= len(data) + 4
    assert decode(encode(data)) == data


def test_layouts_roundtrip():
    for data in (numbers16(), image(), b"", b"x"):
        for layout in (TEXT, (2, 2), (8, 8), (1, 300)):
            assert decompress(compress(data, *layout), 0, len(data), *layout) == data
        assert decode(encode(data)) == data


def test_a_layout_makes_structured_data_smaller():
    data = numbers16()
    assert len(compress(data, 2, 2)) < len(compress(data))


def test_stored_blocks_marks_only_incompressible_blocks():
    text = b"The entropy of a source bounds its compression. " * 90  # 4320 bytes
    noise = os.urandom(4096 * 2)
    marks = stored_blocks(text[:4096] + noise + text[:4096] + b"tail")
    assert marks == [0, 1, 1, 0, 0]
