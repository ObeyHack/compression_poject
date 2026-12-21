import importlib.util
import re
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "build_submission.py"


def load_script():
    spec = importlib.util.spec_from_file_location("build_submission", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_zip_has_the_required_files_and_works_on_its_own(tmp_path):
    samples = []
    for n, content in enumerate([b"text " * 300, bytes(range(256)) * 4, b"", b"\x00" * 999], 1):
        samples.append(tmp_path / f"Samp{n}.bin")
        samples[-1].write_bytes(content)
    output = tmp_path / "project.zip"

    lengths = load_script().build(output, samples)

    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        archive.extractall(tmp_path / "unpacked")
    assert sorted(names) == ["decode.py", "encode.py", "lengths.txt", "names.txt"]
    assert (tmp_path / "unpacked" / "names.txt").read_bytes() == b"Sean Cherny"
    text = (tmp_path / "unpacked" / "lengths.txt").read_text()
    assert re.fullmatch(r"\d+,\d+,\d+,\d+\n?", text)
    assert [int(n) for n in text.split(",")] == lengths
    assert "def encode(data: bytes) -> bytes:" in (tmp_path / "unpacked" / "encode.py").read_text()
    assert (
        "def decode(encoded: bytes) -> bytes:" in (tmp_path / "unpacked" / "decode.py").read_text()
    )

    # A plain Python started in the unpacked folder can import and use both functions.
    program = (
        "from encode import encode; from decode import decode; "
        "data = bytes(range(200)) * 3; assert decode(encode(data)) == data"
    )
    subprocess.run([sys.executable, "-S", "-c", program], check=True, cwd=tmp_path / "unpacked")

    # Each file works with nothing beside it.
    for name in ("encode", "decode"):
        alone = tmp_path / f"{name}-alone"
        alone.mkdir()
        (alone / f"{name}.py").write_bytes((tmp_path / "unpacked" / f"{name}.py").read_bytes())
        program = f"from {name} import {name}; assert callable({name})"
        subprocess.run([sys.executable, "-S", "-c", program], check=True, cwd=alone)
