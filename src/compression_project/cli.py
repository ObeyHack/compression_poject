"""Command line interface: ``compression encode IN OUT`` and ``compression decode IN OUT``."""

import argparse
import sys
from pathlib import Path

from compression_project.decode import decode
from compression_project.encode import encode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="compression", description="Lossless file compressor.")
    parser.add_argument("command", choices=["encode", "decode"])
    parser.add_argument("input", type=Path, help="file to read")
    parser.add_argument("output", type=Path, help="file to write")
    args = parser.parse_args(argv)

    data = args.input.read_bytes()
    result = encode(data) if args.command == "encode" else decode(data)
    args.output.write_bytes(result)
    print(f"{args.command}: {len(data)} -> {len(result)} bytes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
