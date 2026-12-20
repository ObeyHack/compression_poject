from compression_project.cli import main


def test_cli_roundtrip(tmp_path):
    original = tmp_path / "in.bin"
    encoded = tmp_path / "enc.bin"
    decoded = tmp_path / "dec.bin"
    original.write_bytes(bytes(range(256)) * 3)

    assert main(["encode", str(original), str(encoded)]) == 0
    assert main(["decode", str(encoded), str(decoded)]) == 0
    assert decoded.read_bytes() == original.read_bytes()
