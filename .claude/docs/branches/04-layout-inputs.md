# Step 4: Inputs that look at the right place

Step 3 gave the predictor four inputs that all look at the bytes just before. This step lets
it look further back when the data is laid out in numbers or rows, without knowing the input
in advance.

## Thinking

- The graders may run the codec on data we have never seen, so nothing may be tuned to the four
  samples. Whatever the encoder uses has to be measured from the input itself and written in
  the header for the decoder.
- Much binary data is a sequence of fixed-width numbers or a grid of rows. There the most
  useful hint for a byte is not the byte before it but the byte one number back, or one row
  up. The step 3 inputs never look there.
- A cheap measurement can find such a layout: how often does a byte resemble the byte `d`
  positions earlier? For numbers the rate jumps at the width of a number; for rows it jumps at
  the row length.
- A measurement can be fooled (lines of text of equal length look like rows). So a hinted
  layout is only used after it compresses the start of the data clearly better than the text
  inputs. Size decides, not the hint.
- What about zip? Its idea (LZ77) is to replace a repeated string by a pointer to its earlier
  copy. We do not call zlib or copy it; the same idea in our design would be one more input
  that predicts the byte that followed the last occurrence of the current context. It is not
  in this step.

## How it works

- `structure.py`, `match_rate(data, d)`: the fraction of bytes whose top five bits equal those
  of the byte `d` earlier. It is computed by XOR-ing the data with a shifted copy of itself as
  two big integers and counting zero bytes, which takes a fraction of a millisecond.
- `hints(data)`: a number width of 2, 4 or 8 is hinted when its rate is 1.5 times the rate one
  position either side. A row length (16 to 2048) is hinted when its rate is 1.5 times the
  typical rate over all lengths.
- `find_layout(data)`: written text (90% printable characters) always uses the text inputs.
  Otherwise the first 4 KB are compressed with the text inputs and with each hinted layout, and
  a layout is used only if it is at least 1.5% smaller.
- `predictor.py`, with a layout `(period, distance)` the three inputs are: the previous byte;
  the byte `distance` back; and both without their two lowest bits. Each also knows the
  position inside the number (`pos % period`). Dropping the low bits makes the two-byte context
  coarse enough to learn from few examples.
- Encoding and decoding now share one loop, so the model steps cannot drift apart.
- `encode.py`: the header holds the length, a method byte and the layout. If the result is not
  smaller than the input, the input is stored as it is.

## Results

| Sample | Layout found | Before (v0.3.0) | After | Change | xz -9e |
|---|---|---:|---:|---:|---:|
| Samp1 | text | 18,728 | 18,594 | -0.7% | 19,364 |
| Samp2 | 2-byte numbers | 22,056 | 21,099 | -4.3% | 23,856 |
| Samp3 | 4-byte numbers | 61,006 | 59,479 | -2.5% | 60,316 |
| Samp4 | rows of 512 | 35,233 | 34,493 | -2.1% | 39,728 |
| Total | | 137,023 | 133,665 | -2.5% | 143,264 |

All four samples now beat xz. Time for encode plus decode is 1.0 to 1.3 s per file on the cloud
machine, down from 1.4 to 1.6 s (see "Speed" below).

Data that is not in the samples (64 KB each, made or taken for this test):

| Data | Layout found | Ours | zlib -9 | bz2 | xz -9e |
|---|---|---:|---:|---:|---:|
| English text (other Wikipedia articles) | text | 18,560 | 22,770 | 19,822 | 21,160 |
| Python source code | text | 13,835 | 15,854 | 13,445 | 14,568 |
| Comma-separated table | text | 16,841 | 24,944 | 19,452 | 19,152 |
| Program binary (ELF) | text | 29,376 | 31,519 | 30,864 | 28,796 |
| 16-bit sound wave, little-endian | 2-byte numbers | 51,401 | 63,055 | 58,208 | 61,236 |
| 32-bit counters, big-endian | 4-byte numbers | 6,574 | 42,122 | 31,584 | 12,072 |
| Smooth image, 320 wide | rows of 320 | 36,415 | 58,780 | 39,821 | 43,324 |
| Random bytes | stored | 65,540 | 65,562 | 66,186 | 65,600 |

- Two losses: bz2 on source code and xz on the program binary. Both files repeat long strings,
  which is what the missing "last occurrence" input would catch.

## Speed

A laptop ran the first version of this step at 3.0 to 4.2 s per file, too close to the limit.
Three changes brought the cloud time from 1.3-1.7 s to 1.0-1.3 s:

- **Skip learning from bits that were predicted.** When the error is under 16/4096 the weights
  and context probabilities are left alone. There is nothing to learn from such a bit, about
  10% of the loop's time is saved, and the output got 147 bytes smaller.
- **Layouts use three inputs** instead of the four text inputs.
- **A cheaper layout test.** All distances are measured from one big integer made once, and
  the trial compresses 4 KB instead of 8 KB.

Smaller rewrites of the loop (unpacking the weights, cheaper comparisons) gained nothing
measurable and were dropped.

## What it leaves to improve

- Long repeats: the input borrowed from LZ77, described above.
- Time: a laptop measured about 2.4 times the cloud times, so the 5-second limit still needs
  watching. The loop is pure Python and costs about 1 microsecond per bit.
- A file can change layout part way (Samp3 is tables, then JPEG data); one layout is chosen
  for the whole file.
- The model still starts empty.
