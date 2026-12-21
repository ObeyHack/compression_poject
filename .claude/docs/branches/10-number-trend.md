# Step 10: The trend of the numbers, for number layouts

Step 8 gave rows a predicted value. This step does the same for numbers (layouts of 2-, 4- and
8-byte numbers), now that step 9 finds the right width for interleaved data.

## Thinking

- In a sequence of numbers (sound samples, counters, offsets), the next value is close to the
  straight line through the last two: `2 * previous - the one before`. For each byte of the
  number, that line drawn through the same byte of the last two numbers is a guess for this
  byte. It is the simplest case of predictive coding: what the recent past predicts is the
  context, and the predictor learns how far the truth usually lies from it.
- As in step 8, the guess replaces the input "previous byte and the byte one number back without
  their low bits", so the number of inputs and the time stay the same.
- In step 8 this was tried before step 9 and lost 9% on stereo sound, because stereo was read as
  2-byte numbers and the "previous number" was the other channel. With the right width (4) the
  same byte one frame back is the same channel, and the line works.
- A byte-wise line ignores carries between the bytes of a number. It is still a good context for
  the high byte, where most of the information is, and for the low byte the other inputs keep
  working as before.

## Results

| Sample | Layout | Before (v0.8.1) | After | Change |
|---|---|---:|---:|---:|
| Samp1 | text | 16,990 | 16,990 | 0 |
| Samp2 | 2-byte numbers | 21,062 | 21,074 | +12 |
| Samp3 | 4-byte numbers | 59,475 | 59,304 | -171 |
| Samp4 | rows of 512 | 34,035 | 34,035 | 0 |
| Total | | 131,562 | 131,403 | -0.1% |

Encode plus decode: Samp2 0.76 s, Samp3 1.50 s on the cloud machine (best of three), as before.

Data that is not in the samples:

| Data | Layout | Before | After | Change |
|---|---|---:|---:|---:|
| 16-bit mono sound | 2-byte numbers | 46,980 | 45,954 | -2.2% |
| 16-bit stereo sound | 4-byte numbers | 41,516 | 41,275 | -0.6% |
| 32-bit counters | 4-byte numbers | 14,944 | 14,908 | -0.2% |

Samp2 loses 12 bytes: its numbers jump between clusters near multiples of 48, so the line says
little, and the old coarse input was slightly better there.
