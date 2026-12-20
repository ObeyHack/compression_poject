# Plan

The compressor is built step by step. Each step is small enough to run, measure with
`uv run python scripts/bench.py` and understand before the next one.

Steps 1 and 2 are released (v0.2.x): an adaptive order-0 arithmetic coder, 173,825 bytes on the
four samples. This plan covers the rest, ordered by bytes gained per hour of work, because the
deadline is December 21, 23:59. Step 3 is written and waits in its own pull request.

Reference points (bytes, Samp1..Samp4):

| | Samp1 | Samp2 | Samp3 | Samp4 | Total |
|---|---:|---:|---:|---:|---:|
| Now (v0.2.3) | 41,553 | 27,216 | 62,679 | 42,377 | 173,825 |
| xz -9e | 19,364 | 23,856 | 60,316 | 39,728 | 143,264 |
| After step 3 (learned predictor) | 18,728 | 22,056 | 61,006 | 35,233 | 137,023 |
| Target of this plan | about 18,200 | about 21,400 | about 56,700 | about 34,700 | about 131,000 |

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
  best, and it is how most numbers in this plan were measured.
- **Prior knowledge is the big lever on text.** The language model reaches about 1 bit per
  character because it knows English before it sees the file. Our model starts empty and pays
  about 2.3 bits per character on Samp1. A language model cannot run here (standard library
  only, 5 seconds), but the same idea in small is a built-in sample of English that warms up
  the model (step 8).
- **Learning speed matters on short files.** With 64 KB, most of the cost is the price of
  learning the statistics. This is why each context learns fast at first and slows down as it
  gathers evidence, and why the learning rate of the mixing weights was tuned (step 3).
- **Identical predictions on both sides.** Models use integers only, so the decoder repeats
  the encoder's updates exactly on any machine.
- **The code knows formats and general English, never the content of a sample.** Otherwise
  the decoder would hold the data and the sizes would mean nothing.

## Steps

The design follows the video: one predictor that learns while it compresses, feeding the
arithmetic coder. Each step gives the predictor a better input or a better way to learn.
Every step is one branch, one pull request, and one note in `branches/`.

Sizes in "Expect" lines were measured on December 20 with throwaway scripts, most of them with
other model types, so they show what each idea is worth rather than exact results.

3. **A predictor that learns while it compresses.** Code one bit at a time. Four context
   predictors (the previous 1, 2, 3 and 4 bytes) are mixed by one neuron; after each bit the
   weights and the context probabilities take a gradient step on the coding cost.
   Measured: 18,728 / 22,056 / 61,006 / 35,233, total 137,023 (gain 36,800; passes xz).
   Time: about 1.5 s per file for encode plus decode.

4. **Submission build, early.** `scripts/build_submission.py` writes `project.zip` (top-level
   `encode.py`, `decode.py`, `lengths.txt`) from the package and checks it in a fresh process.
   No size gain. From here on a valid submission exists after every merge.

5. **Inputs that look at the right place.** The encoder measures the data's structure (width
   of a number, length of a row) and writes it in a small header; the predictor gets inputs
   built from it:
   - 16-bit numbers: the other byte of the same number, and the previous number
     (Samp2: 22,056 to about 21,400).
   - Image rows: the pixel above, and the left and upper pixels without their lowest bits
     (Samp4: 35,233 to about 34,800).
   - 32-bit tables: the byte four positions back (Samp3 tables: about 2,000 less).
   Expect: total about 134,000 (gain about 3,000). Each input adds time, so they replace the
   order 3 and 4 inputs when the data is not text.

6. **TIFF tile tables.** In Samp3 all tile offsets but one are the running sum of the tile
   sizes, so the 4,624-byte offset table is rebuilt by the decoder instead of being sent.
   Expect: Samp3 about 2,300 less.

7. **MAT header template and a correction stage.** Code the 192-byte header as "standard
   header + date" (about 90 bytes per file). Add a second small stage that corrects the
   neuron's probability from experience (about 400 bytes on Samp1 in a first test).
   Expect: gain about 900.

8. **Optional: built-in English prior.** Warm up the text contexts with a fixed English sample
   stored in the code (zlib-compressed, standard library). This is the video's main lever.
   Measured with another model and other Wikipedia text: 30 KB of prior saves about 800 bytes
   on Samp1, 100 KB about 1,100. To decide first: whether the course accepts a built-in
   dictionary, and which text to ship (not the sample itself).

9. **Optional, only with time left.** Decode the JPEG Huffman codes in Samp3 and re-code the
   coefficients with the predictor: possibly 5,000 to 8,000 bytes, but it is the hardest step
   to write and to explain.

10. **Final submission.** Rebuild `project.zip`, update `lengths.txt`, write the explainer.

The 5-second limit is the main constraint: every input costs about 0.15 s per file per pass in
pure Python, so inputs are chosen per kind of data rather than all used at once.

## Ruled out by measurement

- Fixed single-order contexts: Samp1 at order 2 is 26,600, worse than xz. Mixing several
  orders gets the gain of each.
- PPM (escape to shorter contexts, no mixing): about 141,400 in total and faster,
  but set aside in favour of the video's learning predictor, which is smaller on every file
  but Samp1 (level) and extends by adding inputs.
- A fast learning rate for the mixing weights: six times the chosen rate costs 3,500 bytes.
- Splitting Samp2 numbers into count and remainder as independent symbols: 24,050, worse than
  one 16-bit symbol (21,511), because the noise width depends on the count.
- Exact left and upper pixel as the image context: 38,000, worse than order 1 (37,200); too
  many contexts seen once.
