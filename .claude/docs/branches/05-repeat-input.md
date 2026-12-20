# Step 5: An input that follows repeats

The inputs of steps 3 and 4 see at most four bytes back. Text repeats much longer strings than
that: names, phrases, markup, identifiers in source code. This step adds one input that
notices such a repeat and follows it.

## Thinking

- Step 4 lost to bz2 on source code and to xz on a program binary. Both files repeat long
  strings, and both of those compressors are built around repeats.
- The idea behind zip and xz is Lempel-Ziv: when a string has occurred before, send a pointer
  to the earlier copy instead of the string. We do not call those libraries or copy their
  code. We take the idea and fit it into our own design.
- In our design nothing is "sent instead". Everything is a prediction for the arithmetic
  coder. So the repeat becomes a prediction: "last time these bytes were followed by `x`, so
  the next byte is probably `x`". If the guess is right the byte costs almost nothing. If it is
  wrong, the other inputs still predict and little is lost.
- How much to trust the guess is not fixed by us. A copy that has just started is often wrong,
  one that has held for ten bytes almost never is. The predictor learns one probability for
  each length the copy has held so far, and the neuron learns a weight for the input like for
  any other.
- The key is six bytes. A shorter key finds more copies but they are wrong more often, and the
  inputs of orders 1 to 4 already cover short contexts. Five and six measured best on text and
  source code; six was chosen because it starts fewer wrong copies (in Samp1, 17% of followed
  bytes are wrong with six, 20% with five).
- Nothing here depends on the samples. The dictionary starts empty for every file, and the
  decoder builds the same one from the bytes it has decoded.

## How it works

All in `predictor.py`, for the text inputs only:

- `seen` is a dictionary from the last six bytes (as one integer) to the position right after
  them. It is updated after every byte, so it always points at the most recent copy.
- After a byte, if no copy is being followed and the last six bytes are in `seen`, the copy
  starts: `repeat_at` is the position of the byte that followed them last time.
- While a copy is followed, `guess` holds the byte at `repeat_at`. For each bit, the input's
  probability is looked up by (how many bytes the copy has been right, capped at 15; the bit
  the guess expects). Its stretch is added to the neuron's sum with a fifth weight.
- After the bit, the fifth weight and that probability take their learning step like the
  others. If the bit differs from the guess, the copy is dropped for the rest of the byte and a
  new one is looked for after it.
- If the whole byte matched, `repeat_at` moves on by one and the count goes up.
- With no copy, the input adds nothing to the sum and costs one test per bit.

Layouts (numbers, rows) do not use this input: it gained nothing on the three layout samples,
and it costs time.

## Results

| Sample | Before (v0.4.1) | After | Change | xz -9e |
|---|---:|---:|---:|---:|
| Samp1 | 18,594 | 17,523 | -5.8% | 19,364 |
| Samp2 | 21,099 | 21,099 | 0 | 23,856 |
| Samp3 | 59,479 | 59,479 | 0 | 60,316 |
| Samp4 | 34,493 | 34,493 | 0 | 39,728 |
| Total | 133,665 | 132,594 | -0.8% | 143,264 |

In Samp1 a copy is being followed for 54% of the bytes, and it is right for 83% of those.

Data that is not in the samples (64 KB each):

| Data | Before | After | zlib -9 | bz2 | xz -9e |
|---|---:|---:|---:|---:|---:|
| English text (other Wikipedia articles) | 18,560 | 18,044 | 22,770 | 19,822 | 21,160 |
| Python source code | 13,835 | 12,781 | 15,854 | 13,445 | 14,568 |
| Comma-separated table | 16,841 | 16,718 | 24,944 | 19,452 | 19,152 |
| Program binary (ELF) | 29,376 | 28,790 | 31,519 | 30,864 | 28,796 |
| 16-bit sound, 32-bit counters, image, random | unchanged | unchanged | | | |

The two losses of step 4 are gone: we are now smaller than zlib, bz2 and xz on every file of
this test (on the program binary by only 6 bytes).

Time for encode plus decode on the cloud machine: text goes from about 1.2 s to about 1.45 s
per file, because more than half of its bits now have a fifth input. Files with a layout are
unchanged (1.1 to 1.35 s). A laptop measured about 2.4 times the cloud times on step 4, so
text should land near 3.2 s there, under the 5-second limit.

A 1 MB text input round-trips with a peak of about 140 MB of memory (the dictionary holds one
entry for each position).

## What it leaves to improve

- Only the most recent copy is followed. An older copy, or a vote between several, is
  sometimes the better guess.
- A final correction stage after the neuron (it learns where the mixed probability is
  systematically off) measured about 600 bytes over the four samples.
- Very predictable data (long runs of one byte) still costs about 400 bytes per 64 KB, because
  probabilities are capped at 4095/4096.
- The model still starts empty.
