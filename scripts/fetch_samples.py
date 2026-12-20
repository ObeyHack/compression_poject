"""Download the four course sample files into data/samples/ and verify their checksums.

The samples are not kept in the repository. They are fetched from the v0.0.2 tag,
the last version that contained them.
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/ObeyHack/compression_poject/v0.0.2/data/samples"
SAMPLES = {
    "Samp1.bin": "bbc49c4f097c0e1aac35f18c806f60483b42eb0498386fe5f22be77d69aecd9f",
    "Samp2.bin": "c83aa0c8daca58834a9eba6b749abbf132b265f090268fa5a308f773dc9d9a2f",
    "Samp3.bin": "1cd1969a3e0cb0e913f0e7e270f2a6333ce5513fe00cd39ee2ad5fe51f1b7dd2",
    "Samp4.bin": "3e2f1218c86ebe6a9148d8d9f746ac333dc712f9a71e27f6f77ab5a5fdfc7616",
}
TARGET = Path(__file__).resolve().parent.parent / "data" / "samples"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, expected in SAMPLES.items():
        path = TARGET / name
        if path.exists() and sha256(path.read_bytes()) == expected:
            print(f"{name}: already present")
            continue
        with urllib.request.urlopen(f"{BASE_URL}/{name}", timeout=60) as response:
            data = response.read()
        if sha256(data) != expected:
            print(f"{name}: checksum mismatch, not saved", file=sys.stderr)
            return 1
        path.write_bytes(data)
        print(f"{name}: downloaded ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
