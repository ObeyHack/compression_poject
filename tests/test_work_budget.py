import random

from compression_project import decode, encode
from compression_project.decode import LIGHT, PREDICTED, read_varint


def method(encoded: bytes) -> int:
    return encoded[read_varint(encoded, 0)[1]]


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
