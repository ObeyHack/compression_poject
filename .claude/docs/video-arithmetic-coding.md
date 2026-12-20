# Notes on the 3Blue1Brown arithmetic coding video

Video: "This algorithm changed how I think about compression" (Compression is Intelligence,
part 3, Grant Sanderson, November 2026, 37 minutes),
<https://www.youtube.com/watch?v=qbsb9DpdZ6s>. Read from its full transcript on December 20.
Code that reproduces it: <https://github.com/RobvanGastel/arithmetic-coding>.

This note says what the video shows, how it maps to our code, and what we take from it.
The step-by-step work is in [plan.md](plan.md).

## What the video shows

1. **Shannon's limit looks absurd.** An optimal code spends `-log2 p` bits on a message of
   probability p. A predictable paragraph can have a probability near 1/2, so it should cost
   about one bit. Huffman cannot do that: it gives every character a fixed bit string of at
   least one bit and ignores the context.
2. **Text as a point in [0, 1).** Split the interval into one slice per possible first
   character, as wide as its probability. Split the slice of the real first character the same
   way for the second character, and so on. The width of the final slice is the product of the
   conditional probabilities, which is the probability of the whole text (chain rule). The
   sender sends any number inside that slice, plus the length of the text.
3. **Decoding.** The receiver holds the same predictor. It finds which slice holds the number,
   which gives the first character, runs the predictor on it, finds the next slice, and
   repeats for the given number of characters. An end-of-message symbol can replace the length.
4. **Why it meets the limit.** The numbers with k bits are spaced `2^-k` apart, so a slice of
   width p always holds one with `ceil(-log2 p)` bits, sometimes fewer by luck.
5. **The limit is the model's, not Shannon's.** p is the probability the model gives the text,
   so the size is the cross-entropy between the model and the data. Training a language model
   to minimise cross-entropy is the same as training it to compress.
6. **Numbers.** One sentence about Euclid: about 2 bits per character with a 3.7 million
   parameter model, under 1 with a half-billion parameter model. The US Constitution preamble
   costs about 35 bits for its first phrase and 10 bits for all the rest.
7. **Making it practical.** Exact real numbers need unbounded precision. The fix (Rissanen and
   Pasco, 1976) is to rescale the interval after each step, which is arithmetic coding.
   Asymmetric numeral systems (Duda) reach the same sizes with a growing integer and are faster.
8. **Compression and intelligence.** Three points:
   - A predictor gives a compressor, and a compressor gives a predictor (how many bits does
     the output grow by if this string follows).
   - The decoder's size has to count, otherwise the decoder could hold the data itself. This is
     how the Hutter Prize scores. A small model that predicts as well as a large one is better.
   - A model that keeps learning while it compresses adapts to new data. The decoder repeats
     the same updates, so nothing extra is sent, and it can even start from an empty model.
     Then the size depends on how fast the model learns.

## How it maps to our code

| Video | Our code (from step 3, `predictor.py`) |
|---|---|
| Slices of [0, 1) per symbol | Two slices per bit: `[low, high]` is split in proportion to the predicted probability |
| Rescaling the interval | When the top bytes of `low` and `high` agree, that byte is written and the interval is stretched by 256 |
| Sending the length | The varint written by `encode.py` |
| The shared predictor | Context probabilities and mixing weights that both sides update identically |
| Learning while compressing, from an empty model | Each bit triggers one gradient step on its coding cost |
| A pretrained language model as predictor | Not possible here: standard library only, 5 seconds |

Steps 1 and 2 used the same idea with the simplest predictor, a table of byte counts.

## What we take from it

Already in the plan:

- The coder is as good as it gets. Every remaining step changes the predictor only.
- Size is the sum of `-log2 p`, so a model can be scored without running the coder. The
  encoder can try several models and keep the best.
- On a 64 KB file the model learns while it compresses, so most of the cost is the cost of
  learning. Models that learn fast (coarse contexts, well-chosen learning rates) win.
- Prior knowledge is why the language model reaches 1 bit per character. A small built-in
  English sample is the same idea at our scale (optional step 8).

Added after reading the full transcript:

- **Encoder and decoder must compute identical predictions.** The video stresses that every
  update must be deterministic. For us: the models use integers only (counts, shifts,
  integer division). No floating point in anything that decides a probability, because a
  rounding difference between two machines would break decoding.
- **Decoder size and honesty.** The course scores the output size only, so a decoder that
  contained the samples would score zero and prove nothing. Our rule: the code may know file
  formats (MAT header layout, TIFF tables) and general English, never the content of a
  sample. This is the line to state in the presentation, and it is the question to settle
  before the English prior step.
- **A faster coder exists if time gets tight.** Our coder loops once per output bit. A range
  coder that rescales a byte at a time, or an asymmetric numeral system, gives the same size
  with less Python work per symbol. Not needed now (about 0.4 s per file), kept as a fallback.

Not useful for us: turning a compressor back into a predictor, and the language models
themselves.
