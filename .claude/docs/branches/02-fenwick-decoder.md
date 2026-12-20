# 02 feature/fenwick-decoder: faster decoding with a Fenwick tree

Speed-up of branch 01. The compressed output is byte for byte the same; only the time changes.

## Thinking

- Profiling branch 01 showed 85% of decode time in one step: for every byte, the decoder rebuilt
  the running totals of all 256 counts (`accumulate`) to find which byte the target falls in.
  The encoder only needed one sum, so decoding was three times slower than encoding.
- Later steps use many context tables and more work per byte, and a laptop measured up to 4.7 s
  for branch 01. The 5-second limit needs headroom now, before the models get heavier.
- What the coder needs from the model is two operations on cumulative counts: "sum of counts
  below symbol s" and "which symbol's range holds target t", plus "add to one count". A Fenwick
  tree (binary indexed tree) does all three in about log2(256) = 8 steps.

## How it works

- `tree[i]` (1-based) holds the sum of the `i & -i` counts ending at position i: position 8
  holds counts 1..8, position 12 holds 9..12, position 13 holds only 13.
- Sum below s: add `tree[s]`, then drop the lowest set bit of s and repeat (at most 8 steps).
- Find target t: walk down from the largest power of two, stepping right whenever the block
  sum there is still not above t. This is a binary search on the cumulative counts.
- Add to a count: add to `tree[i]`, then move to `i + (i & -i)` and repeat.
- Halving all counts (rare) rebuilds the tree in one pass.

## Results

| Sample | Encoded | Before (enc + dec) | After (enc + dec) | Decode before / after |
|---|---:|---:|---:|---:|
| Samp1 | 41,553 | 0.59s | 0.38s | 0.43s / 0.23s |
| Samp2 | 27,216 | 0.51s | 0.32s | 0.41s / 0.19s |
| Samp3 | 62,679 | 0.71s | 0.49s | 0.51s / 0.29s |
| Samp4 | 42,377 | 0.58s | 0.39s | 0.44s / 0.23s |

Sizes are unchanged (same probabilities, same coder). Decoding is about twice as fast and now
costs about the same as encoding. The remaining time is mostly the bit-by-bit input and output
in `arithmetic.py`.
