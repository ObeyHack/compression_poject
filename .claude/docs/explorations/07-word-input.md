# Step 7: The current word as a text input

Step 6 freed time; this step does not spend it. It swaps one text input for a better one.

## Thinking

- Shannon estimated the entropy of English with letter models of growing order and then with
  word models (Cover and Thomas, "the entropy of English"): a word is a better unit of English
  than a fixed number of letters. Inside a word, the letters typed so far say much more about
  the next letter than the last four bytes do, because the last four bytes also hold the end of
  the previous word and the punctuation in between.
- The text inputs looked at the previous 1, 2, 3 and 4 bytes. The 4-byte context is the
  weakest: it is rarely seen often enough to be trusted, and long repeats are now handled by
  the repeat input (step 5), which needs 6 equal bytes.
- So the fourth input becomes the current word: the letters since the last space or
  punctuation, upper case read as lower case. Outside a word it has no letters to look at, so
  it gives the plain order-0 view (only the node of the code tree), which the other inputs do
  not have.
- Bytes from 128 on count as letters, so UTF-8 words (Hebrew, accented letters) are words too.
- Same number of inputs, so the same time. As an extra (sixth) input, the word gave a further
  -117 bytes on Samp1 at about +25% time on text; not worth it under the laptop budget.

## How it works

- `predictor.py`: `word` is a running hash of the letters of the current word (reset to 0 by
  any other byte); the fourth text input looks up `hash(word)` with the tree node, in the
  shared table, as the other hashed inputs do.
- `structure.py`: a layout is accepted when its test on the first 4 KB is 0.5% smaller than the
  text inputs (was 1.5%). With the better text inputs, Samp4 (an image, rows of 512) lost its
  layout at 1.5%: a layout input needs more data to learn, so a short test undersells it, and on
  the whole file the layout is 1.7% smaller.

## Results

| Sample | Before (v0.6.0) | After | Change | Time before | Time after |
|---|---:|---:|---:|---:|---:|
| Samp1 | 17,478 | 16,990 | -2.8% | 1.32 s | 1.39 s |
| Samp2 | 21,079 | 21,062 | -17 | 0.74 s | 0.75 s |
| Samp3 | 59,475 | 59,475 | 0 | 1.45 s | 1.45 s |
| Samp4 | 34,477 | 34,463 | -14 | 1.16 s | 1.08 s |
| Total | 132,509 | 131,990 | -0.4% | | |

Times: encode plus decode on the cloud machine, best of three; the differences are within the
noise of the machine. Samp2 and Samp4 change only through the shorter code tree description
(coded with the text inputs).

Data that is not in the samples (64 KB each):

| Data | Before | After | Change |
|---|---:|---:|---:|
| Program binary (ELF) | 17,662 | 17,536 | -0.7% |
| Go API list (text) | 6,613 | 6,522 | -1.4% |
| Hebrew text (UTF-8) | 12,083 | 12,010 | -0.6% |
| Python source code | 9,559 | 9,274 | -3.0% |
| Comma-separated table | 11,681 | 11,695 | +0.1% |
| Image, sound, random | unchanged (layout or stored) | | |

## Tried and left out

- A correction stage after the neuron (SSE: a table, per tree node, of what actually followed
  each predicted probability, mixed 3:1 with the prediction). Lecture 8 gives the reason it
  helps: coding with a prediction `q` when the truth is `p` costs `D(p||q)` extra bits per
  decision, and the table measures and removes part of that miscalibration. It saved 330 to
  440 bytes over the four samples, but every decision gets about 8 more Python operations:
  +25 to 40% time, which would put Samp3 near 4.7 s on the laptop.
- Weight sets chosen by side information (the repeat state for text, the position in the
  number for layouts): -34 bytes on Samp1, +317 on Samp3. Left out.
