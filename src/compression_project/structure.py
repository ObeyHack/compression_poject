"""Find hints of a layout in the data, so the predictor can look at the right earlier byte.

Nothing is known about the input in advance, so the layout is measured from the data itself.
The match rate at distance ``d`` is how often a byte has the same top five bits as the byte ``d``
positions before it. Two layouts leave a mark in it:

- numbers of 2, 4 or 8 bytes: the rate at the width of a number is well above the rate one
  position either side (high bytes of consecutive numbers are alike, and they do not line up
  at any other distance);
- rows of an image or a table: one distance, the row length, stands well above the typical
  rate, because a value resembles the value above it.

A mark is only a hint, so it is tested: ``find_layout`` compresses the start of the data with
the text inputs and with each hinted layout, and a layout is used only if it is at least 0.5%
smaller. The margin is small on purpose: a layout input needs more data to learn than the text
inputs, so a short test undersells it. Written text (mostly printable characters) always gets the text inputs: its lines can
look like rows, but it is predicted best from the letters just before.
"""

from compression_project.predictor import compress

TEXT = (0, 0)
SCAN_BYTES = 8192  # how much of the start of the data the row search looks at
TRIAL_BYTES = 4096  # how much of the start of the data the layouts are tested on
PRINTABLE = bytes(range(32, 127)) + b"\t\n\r"
MAX_ROW = 2048


def match_rates(data: bytes, distances: range | tuple[int, ...]) -> list[float]:
    """For each distance, the fraction of bytes whose top five bits equal those of the byte
    that far back.

    The data is turned into one big integer. Shifting it by ``d`` bytes and XOR-ing lines every
    byte up with the byte ``d`` earlier, and a byte that matches in its top five bits becomes 0
    under the mask.
    """
    whole = int.from_bytes(data, "big")
    mask = int.from_bytes(b"\xf8" * len(data), "big")
    rates = []
    for d in distances:
        n = len(data) - d
        if n <= 0:
            rates.append(0.0)
            continue
        diff = ((whole >> (8 * d)) ^ whole) & (mask >> (8 * d))
        rates.append(diff.to_bytes(n, "big").count(0) / n)
    return rates


def hints(data: bytes) -> list[tuple[int, int]]:
    """Layouts worth testing, as ``(period, distance)``: ``(k, k)`` for k-byte numbers and
    ``(1, row length)`` for rows."""
    found = []
    near = match_rates(data, range(1, 10))  # near[d - 1] is the rate at distance d
    for width in (2, 4, 8):
        if near[width - 1] > 1.5 * max(near[width - 2], near[width]):
            found.append((width, width))
            break
    head = data[:SCAN_BYTES]
    rates = match_rates(head, range(16, min(MAX_ROW, len(head) // 4) + 1))
    if rates:
        typical = sorted(rates)[len(rates) // 2]
        if max(rates) > 1.5 * typical:
            found.append((1, 16 + rates.index(max(rates))))
    return found


def find_layout(data: bytes, lengths: list[int] | None = None) -> tuple[int, int]:
    """Return the layout to use for ``data``: ``TEXT`` unless a hinted layout tests clearly better.

    ``lengths`` is the code tree the data will be coded with; the test uses it too.
    """
    if len(data.translate(None, PRINTABLE)) < len(data) // 10:
        return TEXT  # written text
    head = data[:TRIAL_BYTES]
    best, best_size = TEXT, len(compress(head, 0, 0, lengths)) * 0.995  # a layout must win by 0.5%
    for layout in hints(data):
        size = len(compress(head, *layout, lengths))
        if size < best_size:
            best, best_size = layout, size
    return best
