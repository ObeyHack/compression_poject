"""The order in which the bits of a byte are decided: a code tree measured from the data.

The predictor codes one binary decision at a time. The plain way is the eight bits of the byte,
which takes eight decisions for every byte, however common it is. But any prefix-free code
works: each byte becomes the path from the root of the code tree to its leaf, and the predictor
codes the left/right choices along the path. The arithmetic coder still spends about
``-log2 p`` bits on each choice, so the size hardly depends on the tree, but the time does: it
grows with the number of decisions. A code with short paths for common bytes (lecture 7:
average length close to the entropy) makes the predictor faster.

The tree here is an *alphabetic* code: it keeps the order of the byte values, so every node
stands for a range of values, as the nodes of the plain eight-bit tree do. Numbers that are
close stay close in the tree, which the layout inputs rely on. It is built by splitting the
used values, in order, where the counts on both sides are as close to equal as possible; each
split costs one decision, and a balanced split carries about one bit of information.

The decoder must have the same tree before it starts, so the encoder sends the code lengths
(they determine the tree, see ``build_tree``). This is the two-part code of lecture 8: first
the model, then the data coded with it.
"""

from typing import List, Tuple

FLAT = [8] * 256  # the plain eight-bit tree


def alphabetic_lengths(data: bytes) -> List[int]:
    """Code length of each byte value (0 for values that do not occur) in an alphabetic code
    split by counts."""
    counts = [0] * 256
    for value in set(data):
        counts[value] = data.count(value)
    used = [value for value in range(256) if counts[value]]
    lengths = [0] * 256
    if not used:
        return lengths
    if len(used) == 1:  # one value: a second, unused leaf keeps it at one decision
        used = sorted(used + [used[0] ^ 1])
    stack = [(0, len(used), 0)]  # ranges of ``used`` still to split, with their depth
    while stack:
        lo, hi, depth = stack.pop()
        if hi - lo == 1:
            lengths[used[lo]] = depth
            continue
        total = sum(counts[used[i]] for i in range(lo, hi))
        best_k, best_gap, left = lo + 1, None, 0
        for k in range(lo + 1, hi):
            left += counts[used[k - 1]]
            gap = abs(total - 2 * left)
            if best_gap is None or gap < best_gap:
                best_k, best_gap = k, gap
        stack.append((lo, best_k, depth + 1))
        stack.append((best_k, hi, depth + 1))
    return lengths


def build_tree(lengths: List[int]) -> Tuple[List[int], List[int]]:
    """The code of each byte value and the tree, from the code lengths of an alphabetic code.

    Codes are handed out in byte order: each is the previous code plus one, cut or extended to
    its own length. ``codes[value]`` is the code behind a leading 1 (so its length is
    ``bit_length() - 1``). The tree has numbered nodes, the root is 1, and
    ``child[2 * node + bit]`` is the next node, or ``256 + value`` at a leaf. A code with ``n``
    leaves has ``n - 1`` inner nodes, so node numbers stay below 256.
    """
    codes = [0] * 256
    child = [0] * 512
    code, prev, nodes = -1, 0, 1
    for value, n in enumerate(lengths):
        if not n:
            continue
        code += 1
        code = code << (n - prev) if n >= prev else code >> (prev - n)
        prev = n
        codes[value] = (1 << n) | code
        node = 1
        for d in range(n - 1, 0, -1):
            slot = (node << 1) | ((code >> d) & 1)
            if not child[slot]:
                nodes += 1
                child[slot] = nodes
            node = child[slot]
        child[(node << 1) | (code & 1)] = 256 + value
    return codes, child
