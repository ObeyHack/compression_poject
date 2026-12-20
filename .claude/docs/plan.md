# Plan

The compressor is built step by step. Each step is small enough to run, measure with
`uv run python scripts/bench.py` and understand before the next one.

Steps 1 and 2 are released (v0.2.x): an adaptive order-0 arithmetic coder, 173,825 bytes on the
four samples. This plan covers the rest, ordered by bytes gained per hour of work, because the
deadline is December 21, 23:59.

Reference points (bytes, Samp1..Samp4):

| | Samp1 | Samp2 | Samp3 | Samp4 | Total |
|---|---:|---:|---:|---:|---:|
| Now (v0.2.3) | 41,553 | 27,216 | 62,679 | 42,377 | 173,825 |
| xz -9e | 19,364 | 23,856 | 60,316 | 39,728 | 143,264 |
| Target of this plan | about 17,900 | about 21,300 | about 57,000 | about 35,400 | about 131,600 |

## What the samples are

Each sample is a 192-byte MATLAB 5.0 header (only the creation date differs) followed by one
`uint8` 1x65536 variable named `Delta`. The 64 KB payload is itself another file:

| Sample | Payload | What limits it |
|---|---|---|
| Samp1 | English Wikipedia wikitext (an excerpt of the enwik dump) | 64 KB is too short to learn English from scratch |
| Samp2 | Big-endian 16-bit integers: a small count q times 48, plus noise that widens with q | Memoryless: entropy of one number is 21,511 bytes for the file |
| Samp3 | Start of a GeoTIFF: 9.9 KB of tags and two tables of 1,156 tile sizes and tile offsets, then 55,678 bytes of JPEG data | The JPEG part is already Huffman coded and costs 8 bits per byte |
| Samp4 | Start of an uncompressed 8-bit TIFF: pixels from byte 8, rows of 512 pixels | Noisy texture around value 28 with 13% zeros, weak correlation with the left and upper pixel |

## What the 3Blue1Brown video adds

"This algorithm changed how I think about compression" (Compression is Intelligence, part 3)
shows arithmetic coding as the way to turn any predictor into a compressor. The full notes are
in [video-arithmetic-coding.md](video-arithmetic-coding.md). What applies here:

- **The coder is finished; only the predictor matters.** A byte predicted with probability p
  costs `-log2 p` bits whatever the model is. Every step below changes the model only.
- **File size = cross-entropy.** The size is the sum of `-log2 p`, so a model can be scored
  without running the coder. The encoder uses this to try several models quickly and keep the
  best (step 5), and it is how the numbers in this plan were measured.
- **Prior knowledge is the big lever on text.** The language model reaches about 1 bit per
  character because it knows English before it sees the file. Our model starts empty and pays
  about 2.3 bits per character on Samp1. A language model cannot run here (standard library
  only, 5 seconds), but the same idea in small is a built-in sample of English that warms up
  the model (step 8).
- **Learning speed matters on short files.** With 64 KB, most of the cost is the price of
  learning the statistics. This is why coarse contexts beat exact ones on the image (step 5)
  and why the escape estimate is worth tuning (step 7).
- **Identical predictions on both sides.** Models use integers only, so the decoder repeats
  the encoder's updates exactly on any machine.
- **The code knows formats and general English, never the content of a sample.** Otherwise
  the decoder would hold the data and the sizes would mean nothing.

## Steps

Sizes in "Expect" lines were measured on December 20 with throwaway scripts that sum
`-log2 p` (no coder), so real results will differ by a few dozen bytes.

Every step is one branch, one pull request, and one note in `branches/`.

3. **PPM: contexts of several orders with escapes** (replaces the planned fixed-order step,
   whose numbers come from the same code and go in the note). Predict from the longest context
   seen before; if the byte is new there, code an escape and fall back to a shorter context,
   excluding bytes already ruled out (escape method D, update exclusion). The encoder scores
   orders 0 to 5 and writes the best one in a header byte.
   Course link: Markov sources, H(X | context), the cost of learning.
   Expect: 18,700 / 22,800 / 62,700 / 37,200, total about 141,400 (gain about 32,400; passes xz).
   Time: the model alone takes about 0.15 s per file per pass.

4. **Submission build, early.** `scripts/build_submission.py` writes `project.zip` (top-level
   `encode.py`, `decode.py`, `lengths.txt`) from the package and checks it in a fresh process.
   No size gain. From here on a valid submission exists after every merge.

5. **Segments and context recipes.** The encoder splits the input into segments and picks a
   model for each, written in a small header: stored as is (for data that does not compress),
   PPM over the previous bytes, or PPM over a "recipe" of other contexts:
   - 16-bit numbers: the low byte is predicted from its high byte, the high byte from the
     previous number (Samp2: 22,800 to 21,400).
   - Image rows: context is the left and upper pixel, each without its two lowest bits, falling
     back to their average (Samp4: 37,200 to 35,700). The row width is found by the encoder.
   - 32-bit tables: context is the byte four positions back and the position within the number
     (Samp3 header: 7,000 to 3,750; the JPEG part is stored: Samp3 62,700 to 59,400).
   Anything else falls back to step 3, so every input still round-trips.
   Expect: total about 135,200 (gain about 6,200).

6. **TIFF tile tables.** In Samp3 all tile offsets but one are the running sum of the tile
   sizes, so the 4,624-byte offset table is rebuilt by the decoder instead of being sent.
   Expect: Samp3 59,400 to about 57,050 (gain about 2,350).

7. **MAT header template and escape tuning.** Code the 192-byte header as "standard header +
   date" (about 90 bytes per file). Replace the fixed escape rule with an adaptive estimate
   (how often did an escape really happen in contexts like this one): Samp1 18,700 to 18,300,
   Samp4 about 150 less.
   Expect: total about 131,900 (gain about 900).

8. **Optional: built-in English prior.** Warm up the text model with a fixed English sample
   stored in the code (zlib-compressed, standard library). Measured with other Wikipedia text:
   30 KB of prior saves about 800 bytes on Samp1, 100 KB about 1,100, at about 0.25 s per
   pass. The encoder only uses it when it helps. To decide first: whether the course accepts a
   built-in dictionary, and which text to ship (not the sample itself).

9. **Optional, only with time left.**
   - Logistic mixing of several models for the image (PAQ style): Samp4 35,700 to about
     34,800. Bit-by-bit mixing took 3 to 5 s per pass in a first test, so it needs a faster
     design before it fits the limit. It did not beat PPM on Samp1 (19,000 against 18,700).
   - Decode the JPEG Huffman codes and re-code the coefficients with the arithmetic coder:
     possibly 5,000 to 8,000 bytes on Samp3, but it is the hardest step to write and to explain.

10. **Final submission.** Rebuild `project.zip`, update `lengths.txt`, write the explainer.

## Ruled out by measurement

- Fixed single-order contexts: Samp1 at order 2 is 26,600, worse than xz. PPM gets the gain of
  every order at once.
- Higher orders on non-text: PPM order 2 and up is worse than order 1 on Samp3 and Samp4.
- Splitting Samp2 numbers into count and remainder as independent symbols: 24,050, worse than
  one 16-bit symbol (21,511), because the noise width depends on the count.
- Exact left and upper pixel as the image context: 38,000, worse than order 1 (37,200); too
  many contexts seen once.
