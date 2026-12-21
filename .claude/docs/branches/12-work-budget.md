# Step 12: A work budget for hard files

The samples run well inside the 5-second limit, but the grader may use other data. This step
looks for the slowest kind of input and makes it cheaper.

## Thinking

- The time of the codec is the number of binary decisions times the number of inputs asked
  at each one. Everything else (layout search, code tree, stored-block test) is a few percent.
- The number of decisions is known before coding starts. It is the sum over the bytes of
  their code length in the tree, which is the course's average code length `L = sum p(x) l(x)`
  times the file size. So the encoder can tell in advance how much work a file is.
- Text has a skewed alphabet, so its tree is short: 5.0 to 5.5 decisions per byte. Layout
  files use three inputs. The expensive case is in between: **data with no layout and a flat
  alphabet**, such as a program file or a database. It needs 6.5 to 7 decisions per byte and
  asks all five text inputs at each one. Measured on the previous step: 1.9 to 2.0 s in the
  cloud for 64 KB, against 1.5 to 1.6 s for Samp1. A laptop measured 2.4 times the cloud, so
  that is 4.6 to 4.8 s there, too close to 5.
- Which input can such data do without? The word input: it follows letters between spaces,
  and binary data has no words. Leaving it out cost 0.3% on the files that qualify and saved
  about a fifth of their time. Leaving out the 3-byte input instead cost 1%.
- The decision must not depend on the kind of file by name or guess. It depends only on the
  measured decisions per byte, and one byte in the header tells the decoder.

## How it works

- `encode.py`, `choose_tree` also returns whether the data needs more than `WORK_LIMIT = 6`
  decisions per byte (always true for the plain eight-bit tree).
- Such data is coded with method byte `LIGHT` instead of `PREDICTED`. The format is otherwise
  the same.
- `predictor.py`, `light` switches the word input off: no table lookup, no weight and no word
  hash for it. The other text inputs (previous 1, 2 and 3 bytes, the repeat input) stay.
- Layouts do not use the word input, so the flag changes nothing for them.
- `structure.py`, the layout test compresses the start of the data with the same setting.

## Results

The four samples are unchanged in size (16,989 / 21,074 / 59,070 / 34,042, total 131,175):
Samp1 needs 5.5 decisions per byte and keeps the word input, the others have a layout.

Files that are not in the samples (64 KB each; time is encode plus decode in the cloud, best
of six runs):

| Data | Decisions per byte | Before | After | Change | Time before | Time after |
|---|---:|---:|---:|---:|---:|---:|
| Program binary (ELF), code | 6.5 | 31,335 | 31,423 | +0.3% | 1.89 s | 1.56 s |
| Program binary (ELF), other part | 6.6 | 31,507 | 31,589 | +0.3% | 1.94 s | 1.64 s |
| SQLite database | 6.9 | 32,755 | 32,886 | +0.4% | 1.75 s | 1.33 s |
| Compiled Python (.pyc) | 5.6 | 23,073 | 23,073 | 0 | 1.8 s | 1.6 s (not light) |
| English text, Python source, CSV, JSON | 4 to 5.5 | | unchanged | 0 | | |

The slowest files found drop from about 1.9 s to about 1.6 s, the same as Samp1.

## What it leaves to improve

- The limit of 6 decisions per byte is a choice. At 5.5 the compiled Python file would be
  light too, but it holds many names and loses 3%.
- The timings on this machine vary by about 10% from run to run, so the table shows the best
  of six.
- A file between text and binary (5.5 to 6 decisions per byte, five inputs) is now the
  slowest case, at about 1.6 to 1.8 s in the cloud.
