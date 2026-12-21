"""Build ``project.zip``, the course submission, from the package and check it.

The guidelines ask for ``encode.py``, ``decode.py`` and ``lengths.txt`` at the top level of the
zip, and the course staff also asked for ``names.txt``. The zip holds exactly these four files::

    encode.py     defines encode(data: bytes) -> bytes, with all the code it needs
    decode.py     defines decode(encoded: bytes) -> bytes, with all the code it needs
    lengths.txt   the four sample lengths, "a,b,c,d"
    names.txt     the team members, one name per line

Each of the two Python files stands alone: it is the modules of the package it needs, joined
one after the other in the order they depend on each other, with the lines that import from
the package taken out. Nothing else is changed, so the code in the zip is the code in ``src/``.

Before the zip is written it is tested the way a grader would use it. The files are unpacked
into an empty folder, and for every sample one fresh, plain Python process (no project, no
extra packages) loads ``encode.py`` and encodes, and a second fresh process loads ``decode.py``
and decodes. The result must equal the sample and stay inside the time limit. The lengths in
``lengths.txt`` come from that run, so they are the lengths of the code in the zip.

    uv run python scripts/build_submission.py                 # writes project.zip
    uv run python scripts/build_submission.py -o /tmp/p.zip   # somewhere else
    uv run python scripts/build_submission.py --name "A B" --name "C D"   # other team members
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
# The modules each file is made of, in the order they depend on each other (the last one
# defines the function the course asks for).
MODULES = {
    "encode": ("codetree", "predictor", "structure", "encode"),
    "decode": ("codetree", "predictor", "decode"),
}
NAMES = ["Sean Cherny"]  # the team, written to names.txt
OWN_IMPORT = "from compression_project."  # these lines are dropped: the code is in the file
TIME_LIMIT = 5.0  # seconds for encode plus decode of one sample, per the guidelines

HEADER = '''"""{name}() for the course check, in one file.

Built by scripts/build_submission.py from the compression_project package: the modules
{modules}, one after the other, unchanged except that the imports between
them are removed. Each part starts with the description of its module.
"""
'''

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


def one_file(name: str) -> bytes:
    """``encode.py`` or ``decode.py``: the modules it needs, joined into one file."""
    parts = [HEADER.format(name=name, modules=", ".join(f"{m}.py" for m in MODULES[name]))]
    for module in MODULES[name]:
        lines = (PACKAGE / f"{module}.py").read_text().splitlines()
        if any(
            line.lstrip().startswith(OWN_IMPORT) and line.rstrip().endswith("(") for line in lines
        ):
            raise SystemExit(f"{module}.py: an import from the package spans several lines")
        kept = [line for line in lines if not line.startswith(OWN_IMPORT)]
        parts.append(
            f"\n\n# ---------- {module}.py ----------\n\n" + "\n".join(kept).strip() + "\n"
        )
    return "".join(parts).encode()


def submission_files() -> dict[str, bytes]:
    """The files of the zip without ``lengths.txt``, as ``{name in the zip: content}``."""
    return {f"{name}.py": one_file(name) for name in MODULES}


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


def build(output: Path, samples: list[Path], names: list[str] = NAMES) -> list[int]:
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
    files["names.txt"] = "\n".join(names).encode()  # no newline after the last name
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            # A fixed date, so the same code always gives the same zip.
            archive.writestr(zipfile.ZipInfo(name, (2026, 12, 21, 0, 0, 0)), content)
    return lengths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=ROOT / "project.zip")
    parser.add_argument("--name", action="append", help="a team member; repeat for each one")
    args = parser.parse_args()
    lengths = build(args.output, SAMPLES, args.name or NAMES)
    print(f"Total: {sum(lengths):,} bytes")
    print(f"Wrote {args.output} (lengths.txt: {','.join(map(str, lengths))})")


if __name__ == "__main__":
    main()
