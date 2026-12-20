"""Find hints of a layout in the data, so the predictor can look at the right earlier byte.

Nothing is known about the input in advance, so the layout is measured from the data itself.
``match_rate(data, d)`` is how often a byte has the same top five bits as the byte ``d``
positions before it. Two layouts leave a mark in it:

- numbers of 2, 4 or 8 bytes: the rate at the width of a number is well above the rate one
  position either side (high bytes of consecutive numbers are alike, and they do not line up
  at any other distance);
- rows of an image or a table: one distance, the row length, stands well above the typical
  rate, because a value resembles the value above it.

A mark is only a hint, so it is tested: ``find_layout`` compresses the start of the data with
the text inputs and with each hinted layout, and a layout is used only if it is clearly
smaller. Written text (mostly printable characters) always gets the text inputs: its lines can
look like rows, but it is predicted best from the letters just before.
"""

from compression_project.predictor import compress

TEXT = (0, 0)
SCAN_BYTES = 8192  # how much of the start of the data the row search looks at
TRIAL_BYTES = 8192  # how much of the start of the data the layouts are tested on
PRINTABLE = bytes(range(32, 127)) + b"\t\n\r"
MAX_ROW = 2048


def match_rate(data: bytes, distance: int) -> float:
    """Fraction of bytes whose top five bits equal those of the byte ``distance`` earlier."""
    n = len(data) - distance
    if n <= 0:
        return 0.0
    # XOR the data with a shifted copy of itself as two big integers: equal bits become 0.
    diff = int.from_bytes(data[distance:], "big") ^ int.from_bytes(data[:n], "big")
    diff &= int.from_bytes(b"\xf8" * n, "big")
    return diff.to_bytes(n, "big").count(0) / n


def hints(data: bytes) -> list[tuple[int, int]]:
    """Layouts worth testing, as ``(period, distance)``: ``(k, k)`` for k-byte numbers and
    ``(1, row length)`` for rows."""
    found = []
    for width in (2, 4, 8):
        rate = match_rate(data, width)
        beside = max(match_rate(data, width - 1), match_rate(data, width + 1))
        if rate > 1.5 * beside:
            found.append((width, width))
            break
    head = data[:SCAN_BYTES]
    rates = [match_rate(head, d) for d in range(16, min(MAX_ROW, len(head) // 4) + 1)]
    if rates:
        typical = sorted(rates)[len(rates) // 2]
        if max(rates) > 1.5 * typical:
            found.append((1, 16 + rates.index(max(rates))))
    return found


def find_layout(data: bytes) -> tuple[int, int]:
    """Return the layout to use for ``data``: ``TEXT`` unless a hinted layout tests clearly better."""
    if len(data.translate(None, PRINTABLE)) < len(data) // 10:
        return TEXT  # written text
    head = data[:TRIAL_BYTES]
    best, best_size = TEXT, len(compress(head)) * 0.985  # a layout must win by 1.5%
    for layout in hints(data):
        size = len(compress(head, *layout))
        if size < best_size:
            best, best_size = layout, size
    return best
