"""Benchmark the codec on the course samples and report what it did.

The codec is only called through its public ``encode`` and ``decode``; nothing in
``src/`` knows it is being measured. With ``-v`` the script also shows, for each sample,
which functions of the package ran, how long each took and how many bytes each returned,
using a profiling hook that is switched on only for that call.

    uv run python scripts/bench.py                  # one line per sample
    uv run python scripts/bench.py -v               # plus the tree of steps the encoder took
    uv run python scripts/bench.py -v --decode      # also trace the decoder
    uv run python scripts/bench.py --sample 3       # only Samp3.bin
    uv run python scripts/bench.py --json bench.json --markdown bench.md --compare old.json

``--json`` writes the results for later comparison (the release attaches it), ``--markdown``
writes a table for release notes and CI summaries, and ``--compare`` adds the change against
an earlier ``--json`` file.
"""

import argparse
import json
import math
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import compression_project
from compression_project import decode, encode

PACKAGE_DIR = str(Path(compression_project.__file__).resolve().parent)
SAMPLES_DIR = ROOT / "data" / "samples"
TIME_LIMIT = 5.0  # seconds, per the guidelines, for encode plus decode of a 66 KB file


def entropy_bits_per_byte(data: bytes) -> float:
    """Order-0 empirical entropy: the bound for a code that sees each byte on its own."""
    n = len(data)
    if n == 0:
        return 0.0
    return -sum(c / n * math.log2(c / n) for c in Counter(data).values())


# --- Tracing: a tree of the package's function calls, built from a profiling hook ---


@dataclass
class Step:
    name: str
    start: float
    seconds: float = 0.0
    out_bytes: int | None = None
    out_hash: int | None = None
    children: list["Step"] = field(default_factory=list)


def trace_call(func, arg: bytes):
    """Run ``func(arg)`` and return its result and the tree of package calls it made."""
    root = Step(func.__name__, time.perf_counter())
    stack = [root]

    def hook(frame, event, value):
        code = frame.f_code
        if event not in ("call", "return") or not code.co_filename.startswith(PACKAGE_DIR):
            return
        if event == "call":
            step = Step(code.co_qualname if hasattr(code, "co_qualname") else code.co_name, 0.0)
            stack[-1].children.append(step)
            stack.append(step)
            step.start = time.perf_counter()
        elif len(stack) > 1:
            step = stack.pop()
            step.seconds = time.perf_counter() - step.start
            if isinstance(value, (bytes, bytearray)):
                step.out_bytes = len(value)
                step.out_hash = hash(bytes(value))

    sys.setprofile(hook)
    try:
        result = func(arg)
    finally:
        sys.setprofile(None)
    root.seconds = time.perf_counter() - root.start
    root.out_bytes = len(result)
    root.out_hash = hash(bytes(result))
    # The public function itself is the first traced call; show its body as the root's children.
    if len(root.children) == 1 and root.children[0].name == func.__name__:
        root.children = root.children[0].children
    return result, root


def print_tree(step: Step, final_hash: int, prefix: str = "") -> None:
    for i, child in enumerate(step.children):
        last = i == len(step.children) - 1
        size = f"→ {child.out_bytes:,} B" if child.out_bytes is not None else ""
        mark = "  ✓ final output" if child.out_hash == final_hash else ""
        branch = "└─ " if last else "├─ "
        line = f"{prefix}{branch}{child.name}"
        print(f"{line:<44} {child.seconds:8.3f}s  {size}{mark}")
        print_tree(child, final_hash, prefix + ("   " if last else "│  "))


# --- Measuring ---


def measure(path: Path, verbose: bool, trace_decode: bool) -> dict:
    data = path.read_bytes()
    if verbose:
        print(f"\n{path.name}  {len(data):,} bytes")
        start = time.perf_counter()
        encoded, tree = trace_call(encode, data)
        print_tree(tree, tree.out_hash)
        if not tree.children:
            print("└─ (no package functions called inside encode)")
        enc_s = time.perf_counter() - start
    else:
        start = time.perf_counter()
        encoded = encode(data)
        enc_s = time.perf_counter() - start

    if verbose and trace_decode:
        print("decode")
        start = time.perf_counter()
        decoded, tree = trace_call(decode, encoded)
        print_tree(tree, tree.out_hash)
        dec_s = time.perf_counter() - start
    else:
        start = time.perf_counter()
        decoded = decode(encoded)
        dec_s = time.perf_counter() - start

    h = entropy_bits_per_byte(data)
    return {
        "sample": path.name,
        "original": len(data),
        "encoded": len(encoded),
        "roundtrip": decoded == data,
        "bits_per_byte": 8 * len(encoded) / len(data) if data else 0.0,
        "entropy_bits_per_byte": h,
        "entropy_bound": math.ceil(h * len(data) / 8),
        "encode_seconds": enc_s,
        "decode_seconds": dec_s,
    }


def git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


# --- Reporting ---


def change(new: int, old: int | None) -> str:
    if old is None:
        return ""
    if new == old:
        return "no change"
    return f"{new - old:+,} ({(new - old) / old:+.1%})" if old else f"{new - old:+,}"


def markdown(report: dict, previous: dict | None) -> str:
    old = {r["sample"]: r for r in previous["results"]} if previous else {}
    since = f" vs {previous.get('label') or previous['commit'][:7]}" if previous else ""
    lines = [
        f"### Compression results ({report['commit'][:7]})",
        "",
        f"| Sample | Original | Encoded | Change{since} | Bits/byte | Order-0 entropy | Time |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in report["results"]:
        prev = old.get(r["sample"], {}).get("encoded")
        seconds = r["encode_seconds"] + r["decode_seconds"]
        lines.append(
            f"| {r['sample']} | {r['original']:,} | {r['encoded']:,} | {change(r['encoded'], prev)}"
            f" | {r['bits_per_byte']:.3f} | {r['entropy_bits_per_byte']:.3f} | {seconds:.2f}s |"
        )
    total = report["total_encoded"]
    # Compare totals only over the samples both runs measured.
    common = [old[r["sample"]]["encoded"] for r in report["results"] if r["sample"] in old]
    prev_total = sum(common) if previous and len(common) == len(report["results"]) else None
    lines += [
        f"| **Total** | {report['total_original']:,} | **{total:,}** | {change(total, prev_total)} | | | |",
        "",
        f"`lengths.txt`: `{','.join(str(r['encoded']) for r in report['results'])}`",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("-v", "--verbose", action="store_true", help="show the encoder's steps")
    parser.add_argument("--decode", action="store_true", help="with -v, trace the decoder too")
    parser.add_argument("--sample", type=int, action="append", help="sample number (repeatable)")
    parser.add_argument("--samples-dir", type=Path, default=SAMPLES_DIR)
    parser.add_argument("--json", type=Path, help="write the results as JSON")
    parser.add_argument("--markdown", type=Path, help="write a Markdown table of the results")
    parser.add_argument("--compare", type=Path, help="earlier --json file to compare against")
    parser.add_argument("--label", default="", help="name for this run, such as a version")
    args = parser.parse_args(argv)

    paths = sorted(args.samples_dir.glob("Samp*.bin"))
    if args.sample:
        paths = [p for p in paths if int(p.stem.removeprefix("Samp")) in args.sample]
    if not paths:
        print(f"No samples in {args.samples_dir}; run scripts/fetch_samples.py", file=sys.stderr)
        return 1

    results = [measure(p, args.verbose, args.decode) for p in paths]
    report = {
        "label": args.label,
        "commit": git("rev-parse", "HEAD"),
        "subject": git("log", "-1", "--format=%s"),
        "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": sys.version.split()[0],
        "results": results,
        "total_original": sum(r["original"] for r in results),
        "total_encoded": sum(r["encoded"] for r in results),
    }
    previous = None
    if args.compare and args.compare.exists():
        previous = json.loads(args.compare.read_text())
    old = {r["sample"]: r["encoded"] for r in previous["results"]} if previous else {}

    print()
    for r in results:
        seconds = r["encode_seconds"] + r["decode_seconds"]
        flags = "" if r["roundtrip"] else "  ROUND TRIP FAILED"
        if seconds > TIME_LIMIT:
            flags += f"  OVER {TIME_LIMIT:.0f}s LIMIT"
        diff = change(r["encoded"], old.get(r["sample"]))
        print(
            f"{r['sample']}: {r['original']:,} -> {r['encoded']:,} bytes"
            f"  {r['bits_per_byte']:.3f} bits/byte (order-0 entropy {r['entropy_bits_per_byte']:.3f})"
            f"  {seconds:.2f}s{'  ' + diff if diff else ''}{flags}"
        )
    print(f"Total: {report['total_original']:,} -> {report['total_encoded']:,} bytes")

    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    if args.markdown:
        args.markdown.write_text(markdown(report, previous))
    ok = all(r["roundtrip"] for r in results)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
