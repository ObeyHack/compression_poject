"""Print compression lengths for the four samples in lengths.txt format."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from decode import decode  # noqa: E402
from encode import encode  # noqa: E402

lengths = []
for i in range(1, 5):
    data = (ROOT / "data" / "samples" / f"Samp{i}.bin").read_bytes()
    t = time.perf_counter()
    enc = encode(data)
    assert decode(enc) == data, f"Samp{i}: round trip failed"
    dt = time.perf_counter() - t
    print(f"Samp{i}.bin: {len(data)} -> {len(enc)} bytes ({dt:.2f}s)", file=sys.stderr)
    lengths.append(len(enc))
print(",".join(map(str, lengths)))
