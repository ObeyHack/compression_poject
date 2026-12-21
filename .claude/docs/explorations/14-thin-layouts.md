# Step 14: Fewer inputs for the hardest files

Step 12 gave binary data a lighter model. This step finishes the work budget: every kind of
input now has a cheaper tier, chosen from the number of decisions it needs.

## Thinking

- Where does the time go? Measured per decision, on one pass: the coder and the walk down the
  tree 0.4 microseconds, asking the inputs and mixing 0.4 to 0.6, learning 0.7 to 0.8. So the
  only large levers are the number of decisions and the number of inputs.
- Skipping more learning steps (a larger "settled" margin, or updating the weights less often
  than the contexts) saved under 6% and cost bytes on every file. Dropped.
- After steps 12 and 13 the slowest files were of two kinds:
  - layouts with a flat alphabet: noisy 16-bit sound, photographs, floating point numbers.
    They need 7.4 to 8 decisions per byte, 1.6 to 1.9 s in the cloud;
  - data that is neither written text nor laid out, with 5.5 to 6 decisions per byte (a
    compiled Python file), 1.7 to 1.8 s.
- For a layout with that many decisions the data is mostly noise, and the third input earns
  little: two inputs cost 0.2 to 1.3% more bytes on sound and images and were even smaller
  on floating point numbers. Which two matters: rows keep the byte before and the byte
  above; numbers keep the byte before and the trend (keeping the last number instead cost
  5% on sound).
- Stored blocks cost almost no time, so they must not count as work. Samp3 is mostly stored
  JPEG data; counting it would have made its tables thin for nothing.
- The samples must not pay. All four stay on the full model: Samp1 is written text with 5.5
  decisions per byte, Samp2 and Samp4 need 3.4 and 5.3, and Samp3 has 1.3 once stored blocks
  are left out.

## How it works

- `encode.py`, `work(data, lengths, raw)`: decisions per byte, the code length of every byte
  outside the stored blocks divided by the file size.
- Three limits on it:
  - `WORK_LIMIT = 6`: written text goes without the word input (`LIGHT`, step 12);
  - `BINARY_LIMIT = 5.5`: other data on the text inputs goes without the word input;
  - `THIN_LIMIT = 7`: layouts use two inputs instead of three (`THIN`, a new flag on the
    method byte).
- `TREE_LIMIT` goes from 7 to 7.8, so a code tree is used whenever it removes one decision in
  forty. Files that had the plain tree at 7.2 to 7.7 decisions per byte save 4 to 10% of them.
- `predictor.py`: the full text inputs keep their path through the loop unchanged; the other
  cases (light text, full layout, thin layout) share a second branch.
- The layout tests in `structure.py` use the same tier the file will be coded with.

## Results

Samples: sizes unchanged, 16,989 / 21,074 / 59,070 / 34,042, total 131,175.

Other data, 64 KB each. Time is encode plus decode in the cloud, best of four or five runs
taken in turns with the previous step; this machine still varies by about 10%.

| Data | Tier now | Size before | Size after | Time before | Time after |
|---|---|---:|---:|---:|---:|
| 16-bit sound, noisy | thin | 46,945 | 47,532 (+1.3%) | 1.65 s | 1.40 s |
| Smooth image | thin | 37,504 | 37,566 (+0.2%) | 1.5 s | 1.2 s |
| RGB image | thin | 34,926 | 34,989 (+0.2%) | 1.43 s | 1.12 s |
| 8-byte floating point | thin | 23,813 | 23,605 (-0.9%) | 1.55 s | 1.22 s |
| Image, source code, sound | thin | 36,942 | 37,091 (+0.4%) | 1.61 s | 1.37 s |
| Sound, program binary | thin | 41,541 | 42,456 (+2.2%) | 1.88 s | 1.44 s |
| Compiled Python (.pyc) | light | 23,073 | 23,757 (+3.0%) | 1.7 s | 1.4 s |
| Program binary, SQLite, text, tables | as before | | unchanged | | unchanged |

Slowest file in the test set: 2.15 s on step 11, 1.88 s on step 13, about 1.55 s now (a
program binary on the light text inputs). Samp1 itself takes 1.4 to 1.55 s.

## What it leaves to improve

- The goal was 1.4 s for every input. Text-like data stays at 1.4 to 1.55 s, because going
  lower means taking an input away from Samp1 (about 3% of its size).
- Binary data on the light text inputs (6 to 7 decisions per byte, four inputs) is now the
  slowest case. A third tier for it (without the 3-byte input) costs about 1%.
- The limits are in decisions per byte, so a file larger than 66 KB takes proportionally
  longer; the guidelines only time 66 KB.
