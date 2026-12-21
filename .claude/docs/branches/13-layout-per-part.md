# Step 13: A layout for each part of the file

Until now the encoder chose one layout (text, numbers of some width, rows of some length) for
the whole file. This step lets each part of the file have its own.

## Thinking

- Real files are often several kinds of data one after another: a header, then a table, then
  text; an archive of unrelated files; a program with code, strings and tables. Samp3 is one
  (tables, then JPEG data). With one layout for everything, the part that does not fit is
  coded with the wrong inputs. A test file of half English text and half 32-bit counters came
  out 25% larger than xz for that reason.
- This is the two-part code of the course once more: describe the model first (now a short
  list of layouts), then the data given the model. The description costs a few bytes; a wrong
  model costs thousands.
- The predictor does not need to start again at a boundary. Its tables are keyed by context,
  so what it learned in one part stays useful if the same kind of data returns. Only the
  inputs it looks at change.
- Testing every layout on every part would double the encoding time. The marks that step 4
  measures are cheap, so they decide where a test is worth it: only where a part shows a
  strong mark that the whole file's layout does not explain, or shows no mark of that layout
  at all, or is written text.
- A part must not get a layout by accident. A short test is noisy, so a part keeps the whole
  file's layout unless another one is at least 10% smaller on the start of that part.

## How it works

- Parts are 16384 bytes (`PART_BITS = 14` in `predictor.py`).
- `structure.py`, `marks(data)`: every candidate layout with its strength (its match rate
  divided by the rate around it). `hints` keeps those above 1.5, as before.
- `structure.py`, `find_parts(data, whole, ...)`: for each part,
  - written text is a candidate for the text inputs; otherwise the two clearest marks above
    2.5 are candidates, and the text inputs too if the part shows no mark of `whole`;
  - a part that shows the mark of `whole` keeps it, and a part that shows the mark of the
    layout its neighbour just got takes it, both without a test;
  - a part that starts with a stored block is not tested;
  - otherwise the first 2048 bytes are compressed with `whole` and with each candidate, and a
    candidate wins only if it is 10% smaller. A layout that lost is not tried again (the text
    inputs get a second chance).
  It returns `[]` when every part keeps `whole`, which is the case for all four samples.
- `predictor.py`: at a part boundary the loop switches `period`, `distance` and the set of
  weights (the text inputs and the layout inputs each have their own). The repeat input is
  dropped when leaving text.
- `encode.py` / `decode.py`: the method byte gets a `PARTS` flag; the list of layouts follows
  the code tree in the header (about 2 bytes per part). Files without parts are byte-for-byte
  what they were.

## Results

The four samples are unchanged: 16,989 / 21,074 / 59,070 / 34,042, total 131,175.

Every single-kind test file (27 files: text, source code, tables, binaries, images, sound,
numbers) is byte-identical to the previous step.

Mixed files, 64 KB each (time is encode plus decode in the cloud):

| Data | Layouts found | Before | After | Change | xz -9e |
|---|---|---:|---:|---:|---:|
| English text, then 32-bit counters | text, text, 4-byte, 4-byte | 22,245 | 16,145 | -27% | 17,860 |
| Image, then source code, then 16-bit sound | rows, rows, text, 2-byte | 42,350 | 36,942 | -13% | 39,912 |
| Sound, then program binary | 2-byte x3, text | 42,560 | 41,541 | -2% | 45,788 |
| Text, then RGB image, then a table | text, rows, rows, text | 31,670 | 28,723 | -9% | 36,032 |
| 16 random mixes of the test files | | 333,856 | 315,689 | -5.4% | |

In the 16 random mixes (2 to 4 pieces of random length each), 6 got smaller by up to 26%
and none got larger.

Time: the search costs 0.03 to 0.07 s on a single-kind file and up to 0.18 s on a mixed one.

## What it leaves to improve

- Boundaries are every 16384 bytes, not where the data really changes. A piece shorter than
  a part can be missed, and the bytes between the true boundary and the next part boundary
  are coded with the old layout.
- The test looks at the first 2048 bytes of a part only.
- A part with two interleaved structures (an RGB image is rows and 3-byte pixels) still gets
  one layout.
