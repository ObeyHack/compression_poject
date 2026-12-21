"""Build ``project.zip``, the course submission, from the package and check it.

The guidelines ask for ``encode.py``, ``decode.py`` and ``lengths.txt`` at the top level of the
zip, and allow helper modules next to them. The zip therefore holds::

    encode.py              a few lines: defines encode(data) by calling the package
    decode.py              the same for decode(encoded)
    lengths.txt            the four sample lengths, "a,b,c,d"
    compression_project/   the package from src/, unchanged (without the command line tool)

Before the zip is written it is tested the way a grader would use it. The files are unpacked
into an empty folder, and for every sample one fresh, plain Python process (no project, no
extra packages) loads ``encode.py`` and encodes, and a second fresh process loads ``decode.py``
and decodes. The result must equal the sample and stay inside the time limit. The lengths in
``lengths.txt`` come from that run, so they are the lengths of the code in the zip.

    uv run python scripts/build_submission.py                 # writes project.zip
    uv run python scripts/build_submission.py -o /tmp/p.zip   # somewhere else
"""

import argparse
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "compression_project"
SAMPLES = [ROOT / "data" / "samples" / f"Samp{n}.bin" for n in (1, 2, 3, 4)]
LEFT_OUT = {"cli.py"}  # the command line tool is not part of the submission
TIME_LIMIT = 5.0  # seconds for encode plus decode of one sample, per the guidelines

# The top-level files. They put their own folder on the import path first, so the package
# beside them is found however the grader loads them.
WRAPPER = '''"""{name}() for the course check. The algorithm is in compression_project/."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from compression_project.{name} import {name} as _{name}  # noqa: E402


def {name}({argument}: bytes) -> bytes:
    return _{name}({argument})
'''
ARGUMENT = {"encode": "data", "decode": "encoded"}  # the parameter names of the guidelines

# What one fresh process runs: load <folder>/<name>.py by its path, call its function on the
# bytes of one file and write the result to another.
CALL = """
import importlib.util, sys
folder, name, source, target = sys.argv[1:5]
spec = importlib.util.spec_from_file_location(name, folder + "/" + name + ".py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with open(source, "rb") as f:
    data = f.read()
with open(target, "wb") as f:
    f.write(getattr(module, name)(data))
"""


def submission_files() -> dict[str, bytes]:
    """The files of the zip without ``lengths.txt``, as ``{name in the zip: content}``."""
    files = {
        f"{name}.py": WRAPPER.format(name=name, argument=argument).encode()
        for name, argument in ARGUMENT.items()
    }
    for path in sorted(PACKAGE.glob("*.py")):
        if path.name not in LEFT_OUT:
            files[f"compression_project/{path.name}"] = path.read_bytes()
    return files


def call(folder: Path, name: str, source: Path, target: Path) -> float:
    """Run ``encode`` or ``decode`` from ``folder`` in a fresh plain Python; return seconds."""
    start = time.perf_counter()
    # -I: no current folder, no user packages and no environment variables on the import path.
    subprocess.run(
        [sys.executable, "-I", "-c", CALL, str(folder), name, str(source), str(target)],
        check=True,
        cwd=target.parent,
    )
    return time.perf_counter() - start


def check(folder: Path, samples: list[Path], work: Path) -> list[int]:
    """Round-trip every sample through the unpacked submission; return the encoded lengths."""
    lengths = []
    for sample in samples:
        encoded, decoded = work / f"{sample.stem}.enc", work / f"{sample.stem}.dec"
        seconds = call(folder, "encode", sample, encoded) + call(folder, "decode", encoded, decoded)
        if decoded.read_bytes() != sample.read_bytes():
            raise SystemExit(f"{sample.name}: decode(encode(x)) != x")
        if seconds > TIME_LIMIT:
            raise SystemExit(f"{sample.name}: {seconds:.2f}s is over the {TIME_LIMIT:.0f}s limit")
        size = encoded.stat().st_size
        print(f"{sample.name}: {sample.stat().st_size:,} -> {size:,} bytes  {seconds:.2f}s")
        lengths.append(size)
    return lengths


def build(output: Path, samples: list[Path]) -> list[int]:
    """Check the submission files on ``samples`` and write them to ``output``."""
    missing = [str(path) for path in samples if not path.exists()]
    if missing:
        raise SystemExit(f"Samples not found (run ./scripts/install.sh): {', '.join(missing)}")
    files = submission_files()
    with tempfile.TemporaryDirectory() as tmp:
        folder, work = Path(tmp) / "project", Path(tmp) / "work"
        work.mkdir()
        for name, content in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(content)
        lengths = check(folder, samples, work)
    files["lengths.txt"] = (",".join(map(str, lengths)) + "\n").encode()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            # A fixed date, so the same code always gives the same zip.
            archive.writestr(zipfile.ZipInfo(name, (2026, 12, 21, 0, 0, 0)), content)
    return lengths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "project.zip")
    args = parser.parse_args()
    lengths = build(args.output, SAMPLES)
    print(f"Total: {sum(lengths):,} bytes")
    print(f"Wrote {args.output} (lengths.txt: {','.join(map(str, lengths))})")


if __name__ == "__main__":
    main()
