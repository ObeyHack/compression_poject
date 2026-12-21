import random

from compression_project import decode, encode
from compression_project.decode import LIGHT, PREDICTED, THIN, read_varint


def method(encoded: bytes) -> int:
    return encoded[read_varint(encoded, 0)[1]] & 3  # without the PARTS and THIN flags


def test_text_keeps_the_word_input():
    rng = random.Random(6)
    words = [b"the ", b"quick ", b"brown ", b"fox ", b"jumps ", b"over ", b"lazy ", b"dog. "]
    data = b"".join(rng.choice(words) for _ in range(3000))
    encoded = encode(data)
    assert method(encoded) == PREDICTED
    assert decode(encoded) == data


def test_data_with_many_decisions_per_byte_is_coded_light():
    rng = random.Random(7)
    records = [rng.randbytes(48) for _ in range(40)]  # every byte value is about as common
    data = b"".join(rng.choice(records) for _ in range(400))
    encoded = encode(data)
    assert method(encoded) == LIGHT
    assert len(encoded) < len(data) // 4
    assert decode(encoded) == data


def test_noisy_numbers_are_coded_thin():
    rng = random.Random(8)
    level = 0
    samples = bytearray()
    for _ in range(16384):  # 16-bit samples that drift, with noise in the low byte
        level = max(-30000, min(30000, level + rng.randint(-300, 300)))
        samples += (level & 0xFFFF).to_bytes(2, "little")
    data = bytes(samples)
    encoded = encode(data)
    assert encoded[read_varint(encoded, 0)[1]] & THIN
    assert len(encoded) < len(data) * 0.9
    assert decode(encoded) == data


def test_stored_blocks_do_not_count_as_work():
    numbers = b"".join((1000 + 3 * i).to_bytes(4, "big") for i in range(2048))
    data = numbers + rng_bytes(57344)
    encoded = encode(data)
    assert not encoded[read_varint(encoded, 0)[1]] & THIN
    assert decode(encoded) == data


def rng_bytes(count: int) -> bytes:
    return random.Random(9).randbytes(count)
