# Plan

The compressor is built step by step. Each step is small enough to run, measure with
`uv run python scripts/bench.py` and understand before the next one. Sizes in the "expect" lines
are estimates from throwaway measurements on Dec 20, not results.

Reference points (bytes, Samp1..Samp4): xz -9e = 19,364 / 23,856 / 60,316 / 39,728
(total 143,264); order-0 entropy = 43,189 / 27,041 / 64,123 / 43,312.

## What the samples are

Each sample is a 192-byte MATLAB 5.0 header (only the creation date differs) followed by one
`uint8` 1x65536 variable named `Delta`. The 64 KB payload is itself another file:

| Sample | Payload |
|---|---|
| Samp1 | English Wikipedia wikitext |
| Samp2 | Big-endian 16-bit integers, clustered near multiples of 48 |
| Samp3 | Start of a GeoTIFF with JPEG tiles: 9.9 KB of tags, tile byte counts and tile offsets, then JPEG entropy-coded data |
| Samp4 | Start of an uncompressed 8-bit TIFF: pixels from byte 8, rows of 512 pixels |

## Steps

1. **Basic arithmetic coder (order 0).** An integer arithmetic coder driven by an adaptive
   frequency table over the 256 byte values. Course link: arithmetic coding (TA 6), sequential
   probability estimates (Laplace / KT). Explore: how close the output gets to the order-0
   entropy, how the count increment and the rescaling limit change the size, and what the
   coder costs per byte in time.
   Expect: about 43K / 27K / 64K / 43K, worse than xz on every file except Samp2-ish.
2. **Fixed-order contexts (order 1, 2, 3).** Condition the table on the previous bytes,
   H(X | context). Explore: why order 2 helps text but order 3 gets worse (too many contexts
   seen once: the cost of learning). Expect on Samp1: order 1 about 31K, order 2 about 27K,
   order 3 about 29K.
3. **PPM: blend the orders with escapes.** Use the longest context seen before, escape to
   shorter ones, exclude symbols already ruled out. Course link: Markov sources, universal
   coding. Expect: Samp1 about 17-18K, ahead of xz.
4. **Models matched to the data.** The encoder writes one mode byte and picks a model:
   - Samp2: one symbol per 16-bit number (expect about 21.7K).
   - Samp4: predict each pixel from its left neighbour, then rows (expect about 35-36K).
   - Samp3: rebuild tile offsets from tile byte counts (all but one are running sums), code the
     rest normally (expect about 57-58K).
   - Anything else falls back to step 3, so every input still round-trips.
5. **MAT header template.** Code the 192-byte header as "standard header + date"
   (about 170 bytes saved per file).
6. **Optional: mixing.** Weighted or logistic mixing of several models (PAQ style), only if it
   fits in the 5-second limit.
7. **Submission.** Build `project.zip` (top-level `encode.py`, `decode.py`, `lengths.txt`) and
   write the explainer for the presentation.
