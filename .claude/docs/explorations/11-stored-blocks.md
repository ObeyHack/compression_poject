# Step 11: Store the blocks that cannot be compressed

## Thinking

- Samp3 is mostly the inside of a JPEG file: 55.7 KB of entropy-coded data, already close to
  8 bits per byte. No model of ours predicts it: the predictor spent 8,212 bytes on every
  8,192 bytes of it (+0.25%), and those bytes took two thirds of the time of the whole file,
  which made Samp3 the slowest sample.
- Lecture 8: for every code there is a source it cannot compress (`Delta >= log |X|`), and
  coding with a wrong model costs `D(P || Q)` extra. For data that is already uniform the
  best code is the trivial one, 8 bits per byte; a learning model can only match it and
  usually loses a little while it learns that it knows nothing.
- So the data is cut into blocks of 4,096 bytes and the encoder decides, block by block, to
  predict it or store it. The decision travels in the coded bits (one binary decision per block,
  with a learned probability, so it costs a few bits per file) and the decoder just follows it.
  This is the two-part idea of lecture 8 again, applied per block: name the model, then code.
- How does the encoder know? A block of compressed data has nearly uniform byte counts. Its
  empirical entropy over 4,096 bytes is about 7.95 bits even for perfectly uniform bytes (the
  counts of a finite sample are never exactly equal); text, numbers and images stay far below
  (typically 4 to 7.5). The limit is 7.9 bits per byte. It is a cheap test (a few
  `bytes.count` calls), and a wrong "store" would only cost what the block could have saved.
- Stored bytes are coded as eight decisions with probability exactly 1/2, through the same
  arithmetic coder: exactly 8 bits per byte, no model work. The inputs do not learn from them,
  but the byte history still includes them.

## Results

| Sample | Before (v0.8.2) | After | Change | Time before | Time after |
|---|---:|---:|---:|---:|---:|
| Samp1 | 16,990 | 16,989 | -1 | 1.40 s | 1.51 s |
| Samp2 | 21,074 | 21,074 | 0 | 0.81 s | 0.85 s |
| Samp3 | 59,304 | 59,070 | -234 | 1.55 s | 0.67 s |
| Samp4 | 34,035 | 34,042 | +7 | 1.14 s | 1.20 s |
| Total | 131,403 | 131,175 | -0.2% | | |

Samp3 stores 13 of its 17 blocks. The times of the other files differ only by the noise of
the machine (one more decision per 4 KB). Samp3 is now the fastest file instead of the slowest.

Data that is not in the samples: random bytes keep their size (65,540, the stored fallback)
and take 0.26 s instead of 1.03 s; every other file in the test set (text, code, ELF, photos,
sound, counters, tables) has no stored block and changes by -4 to +10 bytes (the block
decisions).

## What it leaves to improve

- A block of compressed data that is repeated later in the file is stored twice. The repeat
  input could still find it, but only text uses the repeat input.
