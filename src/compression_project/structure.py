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

A file can hold several kinds of data one after another. ``find_parts`` looks at each part of
16384 bytes on its own: where a part shows a strong mark that the layout of the whole file
does not explain, the part is tested too, and it gets its own layout if that is at least 10%
smaller there.
"""

from math import log2

from compression_project.predictor import PART_BITS, compress

TEXT = (0, 0)
SCAN_BYTES = 8192  # how much of the start of the data the row search looks at
TRIAL_BYTES = 4096  # how much of the start of the data the layouts are tested on
PRINTABLE = bytes(range(32, 127)) + b"\t\n\r"
MAX_ROW = 2048
STRONG = 2.5  # a mark this far above its surroundings is rarely an accident
PART_TRIAL = 2048  # how much of the start of a part its layouts are tested on
PART_MARGIN = 0.9  # a part gets its own layout only if it tests at least 10% smaller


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


def marks(data: bytes, scan: int = SCAN_BYTES, row: int = 0) -> list[tuple[tuple[int, int], float]]:
    """Every candidate layout with its strength: how many times its match rate stands above
    its surroundings. Candidates are ``(k, k)`` for k-byte numbers and ``(1, row length)`` for
    the best row length found in the first ``scan`` bytes, and for ``row`` if it is given."""
    found = []
    near = match_rates(data, range(1, 10))  # near[d - 1] is the rate at distance d
    for width in (2, 4, 8):
        around = max(near[width - 2], near[width])
        if around:
            found.append(((width, width), near[width - 1] / around))
    head = data[:scan]
    rates = match_rates(head, range(16, min(MAX_ROW, len(head) // 4) + 1))
    if rates:
        typical = sorted(rates)[len(rates) // 2]
        if typical:
            found.append(((1, 16 + rates.index(max(rates))), max(rates) / typical))
            if 16 <= row < 16 + len(rates):
                found.append(((1, row), rates[row - 16] / typical))
    return found


def hints(data: bytes) -> list[tuple[int, int]]:
    """Layouts worth testing: the marks that stand 1.5 times above their surroundings."""
    return [layout for layout, strength in marks(data) if strength > 1.5]


def find_layout(
    data: bytes, lengths: list[int] | None = None, light: bool = False, thin: bool = False
) -> tuple[int, int]:
    """Return the layout to use for ``data``: ``TEXT`` unless a hinted layout tests clearly better.

    ``lengths`` is the code tree the data will be coded with, ``light`` whether its text
    inputs go without the word input and ``thin`` whether layouts get two inputs; the test
    uses all three too.
    """
    if is_text(data):
        return TEXT
    head = data[:TRIAL_BYTES]
    best, best_size = (
        TEXT,
        len(compress(head, 0, 0, lengths, None, light)) * 0.995,
    )  # a layout must win by 0.5%
    for layout in hints(data):
        size = len(compress(head, *layout, lengths, None, light, None, thin))
        if size < best_size:
            best, best_size = layout, size
    return best


def is_text(data: bytes) -> bool:
    """Written text: at least 90% printable characters."""
    return len(data.translate(None, PRINTABLE)) < len(data) // 10


def find_parts(
    data: bytes,
    whole: tuple[int, int],
    lengths: list[int] | None = None,
    light: bool = False,
    raw: list[int] | None = None,
    thin: bool = False,
) -> list[tuple[int, int]]:
    """Return a layout for each part of the data, or ``[]`` when ``whole``, the layout chosen
    for the whole file, suits every part.

    A part is tested only when there is a reason to doubt ``whole`` there: the part is written
    text, or it shows a strong mark of another layout, or it shows no mark of ``whole`` at all.
    The test compresses the start of the part with ``whole`` and with the other candidates. A
    candidate that lost before is not tried again (the text inputs get a second chance), a part that shows the mark of the layout its
    neighbour just got takes it without a test, and a part that starts with a stored block
    (``raw``, see ``stored_blocks``) is not tested at all, so the tests stay few.
    """
    size = 1 << PART_BITS
    parts: list[tuple[int, int]] = []
    losses: dict[tuple[int, int], int] = {}
    for start in range(0, len(data), size):
        part = data[start : start + size]
        previous = parts[-1] if parts else whole
        if len(part) < TRIAL_BYTES or (raw and raw[start >> 12]):  # too short, or stored
            parts.append(previous)
            continue
        if is_text(part):
            seen, strong, candidates = [], [], [TEXT]
        else:
            found = marks(part, TRIAL_BYTES, whole[1] if whole[0] == 1 else 0)
            seen = [layout for layout, strength in found if strength > 1.5]
            found.sort(key=lambda mark: -mark[1])
            strong = [layout for layout, strength in found[:2] if strength > STRONG]  # clearest two
            candidates = strong + ([TEXT] if whole != TEXT and whole not in seen else [])
        if previous == whole and whole in seen:
            parts.append(whole)  # the part shows the mark of the whole file's layout
            continue
        if previous != whole and (previous in strong or (previous == TEXT and not seen)):
            parts.append(previous)  # more of what the part before was found to be
            continue
        candidates = [
            c for c in candidates if c != whole and losses.get(c, 0) < (2 if c == TEXT else 1)
        ]
        if not candidates:
            parts.append(whole)
            continue
        head = part[:PART_TRIAL]
        best, best_size = (
            whole,
            len(compress(head, *whole, lengths, None, light, None, thin)) * PART_MARGIN,
        )
        for layout in candidates:
            tested = len(compress(head, *layout, lengths, None, light, None, thin))
            if tested < best_size:
                best, best_size = layout, tested
            else:
                losses[layout] = losses.get(layout, 0) + 1
        parts.append(best)
    return parts if any(layout != whole for layout in parts) else []


def stored_blocks(data: bytes, block: int = 4096, limit: float = 7.9) -> list[int]:
    """Mark the blocks of ``data`` that look incompressible: 1 where the byte counts of the
    block have an empirical entropy of at least ``limit`` bits per byte, else 0.

    A block of already compressed data (the inside of a JPEG or a zip file) has nearly uniform
    byte counts; its empirical entropy over 4096 bytes is about 7.95 bits even when every value
    is equally likely, while text or numbers stay far below. The predictor cannot code such a
    block in fewer than 8 bits per byte, and trying costs time and a little size, so it is
    stored as it is.
    """
    marks = []
    for start in range(0, len(data), block):
        part = data[start : start + block]
        n = len(part)
        if n < block:
            marks.append(0)  # too short to judge; the predictor handles it
            continue
        entropy = -sum(c / n * log2(c / n) for c in (part.count(v) for v in set(part)))
        marks.append(1 if entropy >= limit else 0)
    return marks
