# Step 6: A code tree measured from the data

Step 5 made text slower: more than half of its bits gained a fifth input. Every new input
costs time, and a laptop runs about 2.4 times slower than the cloud machine, so the 5-second
limit decides what we can add. This step makes room by coding fewer binary decisions.

## Thinking

- The predictor codes a byte as eight binary decisions, its eight bits. The time is
  proportional to the number of decisions, but the size is not: the arithmetic coder spends
  about `-log2 p` bits on each decision, so splitting a byte into decisions in another way
  changes the size very little (the chain rule: the cost of a byte is the sum of the costs of
  its decisions, whatever they are).
- Any prefix-free code gives such a split: a byte is the path from the root of the code tree
  to its leaf (lecture 6, Kraft; lecture 7, Huffman). With short paths for common bytes, the
  average number of decisions is close to the entropy of the byte counts: 5.5 for Samp1, 3.4
  for Samp2, 5.3 for Samp4, instead of 8.
- A Huffman code would scatter the byte values: `'3'` and `'4'` would end up far apart in the
  tree. The layout inputs (the byte above without its low bits) and the learning in general
  rely on close values sharing the top of their path. An *alphabetic* code keeps the order of
  the values, so every node is a range of values, as in the eight-bit tree. It is built by
  splitting the used values, in order, where the counts on each side are closest to equal
  (each decision then carries about one bit). It is a little longer than Huffman (at most 2
  bits) and was smaller than Huffman in every test but one (random bytes, by 2 bytes).
- The decoder needs the tree before it starts, so the encoder sends it: the two-part code of
  lecture 8 (first the model, then the data with it). The code lengths determine an alphabetic
  code, and they compress well with the predictor itself (30 to 120 bytes).
- Data whose average code length is near 8 (compressed data, noisy samples) gains little time
  and would pay for the description, so it keeps the eight-bit tree.

## How it works

- `codetree.py`: `alphabetic_lengths(data)` counts the bytes and splits the used values
  recursively at the most balanced point; `build_tree(lengths)` hands out the codes in byte
  order (each is the previous one plus one, cut or extended to its length) and numbers the
  inner nodes (`n` leaves have `n - 1` inner nodes, so node numbers stay below 256 and every
  table indexed by "the bits seen so far" works unchanged).
- `predictor.py`: the inner loop walks the tree, `node = child[2 * node + bit]`, until it
  reaches a leaf, instead of always taking eight steps. The repeat input predicts the bits of
  the guessed byte's code. One byte value alone gets a second, unused leaf, so constant data
  takes one decision per byte.
- `encode.py`: a tree is used when it saves at least one decision in eight (average code length
  at most 7). The header holds its size and its code lengths, coded with the text inputs; size
  0 means the eight-bit tree.
- Two smaller speed changes: the shared table is sized by the input length (about 48 slots per
  byte, up to 2^22), and the layout test on the first 4 KB uses the tree and that smaller
  table. The layout test went from 0.17 s to about 0.1 s.

## Results

| Sample | Decisions per byte | Before (v0.5.0) | After | Change | Time before | Time after |
|---|---:|---:|---:|---:|---:|---:|
| Samp1 | 5.51 | 17,523 | 17,478 | -45 | 1.56 s | 1.31 s |
| Samp2 | 3.35 | 21,099 | 21,079 | -20 | 1.15 s | 0.71 s |
| Samp3 | 8 (no tree) | 59,479 | 59,475 | -4 | 1.41 s | 1.43 s |
| Samp4 | 5.32 | 34,493 | 34,477 | -16 | 1.25 s | 1.02 s |
| Total | | 132,594 | 132,509 | -85 | | |

Times are encode plus decode on the cloud machine, the best of three runs. The tree description
is included in the sizes; the coding itself saves about as much as the description costs.

Data that is not in the samples (64 KB each):

| Data | Before | After |
|---|---:|---:|
| Program binary (ELF) | 17,710 | 17,662 |
| Go API list (text) | 6,671 | 6,613 |
| Hebrew text (UTF-8) | 12,136 | 12,083 |
| Python source code | 9,734 | 9,559 |
| Comma-separated table | 11,480 | 11,681 |
| Smooth image, 16-bit sound, random | about the same (eight-bit tree) | |

The table is the one loss (+1.7%): 27 symbols, mostly digits, where the eight-bit tree already
shares the `0x3?` prefix of all digits.

## What it leaves to improve

- Samp3 is now the slowest file (no tree: its bytes are close to uniform), at about 1.45 s.
- The time saved pays for a correction stage after the neuron (about -600 bytes over the four
  samples, about +20% time per decision), which did not fit before this step.
