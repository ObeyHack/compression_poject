# Step 8: The value the neighbours predict, for rows

## Thinking

- For data laid out in rows (an image, a table of bytes), the layout inputs of step 4 look at
  the byte to the left, the byte above, and both without their two lowest bits.
- Conditioning reduces entropy, `H(X | Y) <= H(X)`, and more conditioning reduces it more, but
  a context with many values is seen too rarely to be learned (the same trade-off as the
  context order of a Markov model). Left and above together have 65,536 values; even cut to
  6 bits each they have 4,096.
- Most of what left, above and upper-left say about a pixel fits in one number: the value they
  predict if the brightness changes like a plane, `left + up - upper-left`. On a smooth surface
  this is the pixel itself; at a vertical or horizontal edge it follows the edge. One value
  0..255 is seen often enough to be learned quickly, and the input learns what usually comes
  after a given prediction (so it does not have to be exact).
- This is the prediction step of lossless image coders. We do not code the difference (the
  residual); the prediction is only one more context for the learning predictor, which keeps
  its other inputs.
- It replaces the third row input (left and above without their low bits), so the time is the
  same. The tested alternatives: the median edge predictor (picks left or above at an edge)
  was 94 bytes worse on Samp4; adding the prediction as a fourth input saved another 105 bytes
  for about +35% time; adding the gradient size to the context was worse. For numbers
  (period 2, 4, 8), a linear extrapolation `2 * previous - one before` helped mono sound by 2%
  but cost 9% on interleaved stereo, so numbers keep the step 4 inputs.

## Results

| Sample | Before (v0.7.0) | After | Change |
|---|---:|---:|---:|
| Samp1 | 16,990 | 16,990 | 0 |
| Samp2 | 21,062 | 21,062 | 0 |
| Samp3 | 59,475 | 59,475 | 0 |
| Samp4 | 34,463 | 34,035 | -1.2% |
| Total | 131,990 | 131,562 | -0.3% |

Encode plus decode of Samp4: 1.04 s on the cloud machine (best of three), as before.

Data that is not in the samples (64 KB slices of the scikit-image test photos, and the synthetic
files of the earlier steps):

| Data | Layout | Before | After | Change |
|---|---|---:|---:|---:|
| Photo "brick", grey | rows of 512 | 23,504 | 22,229 | -5.4% |
| Photo "camera", grey | rows of 512 | 32,196 | 31,631 | -1.8% |
| Photo "coins", grey | rows of 384 | 39,355 | 39,024 | -0.8% |
| Photo "grass", grey | rows of 512 | 54,495 | 54,345 | -0.3% |
| Scanned page, grey | rows of 384 | 36,839 | 35,791 | -2.8% |
| Photo "astronaut", RGB | rows of 1,536 | 38,458 | 35,428 | -7.9% |
| Photo "coffee", RGB | rows of 1,800 | 36,956 | 35,212 | -4.7% |
| Synthetic image (sine + uniform noise) | rows of 320 | 30,040 | 30,156 | +0.4% |
| Synthetic RGB (sine + noise) | rows of 720 | 26,966 | 27,047 | +0.3% |
| 16-bit stereo sound | rows of 16 (misread) | 46,292 | 46,846 | +1.2% |
| Mono sound, 32-bit counters | numbers | unchanged | | |

## What it leaves to improve

- In RGB rows, "left" is the previous colour channel of the same pixel, not the same channel
  of the pixel to the left; a pixel-width hint (3 or 4) would let the prediction use the right
  neighbours.
- Stereo 16-bit sound is read as rows of 16 instead of 4-byte frames: the number widths tested
  are 2, 4 and 8 by a fixed rule; testing width 4 there would fit better.
