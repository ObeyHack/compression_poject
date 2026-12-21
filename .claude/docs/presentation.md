# The submitted compressor, explained

This page explains the version we submit from start to finish (released as v1.0.0; its code
is the code of v0.6.0): what it does, why each
part is there, where each part comes from in the course, and what it achieves. It is written
to be presented in eight to nine minutes.

## The result in one table

Bytes after compression. Each sample is 65,728 bytes.

| Sample | What it holds | Order-0 entropy | xz -9e | Ours |
|---|---|---:|---:|---:|
| Samp1 | English text | 43,189 | 19,364 | 17,478 |
| Samp2 | 16-bit numbers | 27,041 | 23,856 | 21,079 |
| Samp3 | Tables, then JPEG data | 64,123 | 60,316 | 59,475 |
| Samp4 | 8-bit image, rows of 512 | 43,312 | 39,728 | 34,477 |
| Total | | 177,665 | 143,264 | 132,509 |

- Pure Python, standard library only, 588 lines.
- Smaller than xz on all four samples, and on 24 of 26 other files we tried (see "Is it
  general?").
- `lengths.txt`: `17478,21079,59475,34477`.

## The one idea behind everything

**Compression is prediction.** If we can say, before seeing the next symbol, that it has
probability `p`, an arithmetic coder writes it in about `log2(1/p)` bits. Good predictions
cost few bits, surprises cost many.

So the size of the output is

    sum over the file of  log2(1 / p(what actually came))

This is the cross-entropy between the data and our model (lectures on entropy and on the
source coding theorem). The coder is solved; all the work is in making `p` good. The decoder
runs the same model on what it has decoded so far, so it computes the same `p` and nothing
about the model has to be sent.

## The pipeline

    input bytes
       |
       |  1. measure: code tree (which bytes are common) and layout (text, numbers, rows)
       v
    for every binary decision of every byte:
       2. a few simple predictors each give a probability, from different contexts
       3. one neuron mixes them into one probability p
       4. the arithmetic coder codes the decision with p
       5. everyone learns from the decision that occurred
       |
       v
    header (length, layout, tree) + coded bits

## The five ideas

### 1. Arithmetic coding

*Course: arithmetic coding; the source coding theorem.*

- The coder keeps an interval `[low, high]` of 32-bit integers. For each binary decision it
  splits the interval in proportion to `p` and keeps the part of the outcome that occurred.
  When the top byte of `low` and `high` agree, that byte is written and the interval is
  stretched.
- A decision with probability `p` shrinks the interval by the factor `p`, so it costs
  `log2(1/p)` bits. Unlike Huffman, this is not rounded up to a whole bit per symbol: a
  decision predicted at 99% costs 0.014 bits.
- We code binary decisions, not whole bytes. A prediction is then one number, and the coder
  is a few lines.

### 2. Prediction from context

*Course: conditional entropy, `H(X | Y) <= H(X)`; Markov sources; sequential probability
estimation (Laplace, Krichevsky-Trofimov).*

- A context is what we look at before predicting: for text, the previous 1, 2, 3 and 4 bytes.
  Knowing more can only lower the entropy.
- Each context owns one probability, stored in a table. After each decision it moves towards
  what occurred, by `1 / (n + 1.5)` of the way after `n` visits. This is the estimator from
  the course in incremental form: fast when the context is new, steady once it is known.
- Why not only the longest context? A long context is sharp but rare: most of them were seen
  once or never, and then the estimate is worthless. A short context is seen often but knows
  little. On Samp1 a single order-2 model gives 26.6 KB and order 3 is worse. This is the
  cost of learning the model, and it is why we need idea 3.

### 3. One neuron that mixes the predictions

*One step beyond the course: this is the design in 3Blue1Brown's "Compression is
Intelligence, part 3", with a small model in place of a language model.*

- The predictions are combined in the logistic domain. With `stretch(p) = ln(p / (1 - p))`
  and `squash` its inverse:

      p = squash(w1 * stretch(p1) + w2 * stretch(p2) + ...)

- After the decision is known, each weight takes one gradient step on the cost of that
  decision, `-log2 p`:

      w_i += rate * (bit - p) * stretch(p_i)

  An input that was confident and right gains weight; one that was confident and wrong loses
  it. The gradient of the coding cost has exactly this simple form.
- The model learns while it compresses, starting from nothing. The decoder makes the same
  steps, so the weights never need to be sent. All arithmetic is in integers, so both sides
  agree on any machine.
- Effect: from 173,825 bytes (one adaptive table, step 1) to 137,023 bytes.

### 4. Looking in the right place: layout and repeats

*Course: Lempel-Ziv; two-part codes (send the model choice, then the data).*

Two additions let the predictors look further than four bytes back, without knowing the
input in advance.

- **Layout.** In a sequence of 16-bit numbers the best hint for a byte is the same byte of
  the previous number; in an image it is the pixel above. The encoder measures how often a
  byte resembles the byte `d` positions earlier. A jump at 2, 4 or 8 hints at numbers, a jump
  at one longer distance hints at rows. A hinted layout is used only if it compresses the
  first 4 KB better than the text inputs, and the choice is written in the header.
- **Repeats.** A dictionary remembers where the last six bytes were seen before. When they
  come up again, the byte that followed them last time becomes a guess for the next byte, and
  the copy is followed while it stays right. This is the Lempel-Ziv idea, used as a
  prediction for the neuron instead of as a pointer. How far to trust the guess is learned,
  separately for each length the copy has held.
- Effect: 137,023 to 132,594 bytes. In Samp1 a copy is followed for 54% of the bytes and is
  right for 83% of them.

### 5. A code tree, to do less work

*Course: prefix codes, Kraft's inequality, Huffman and Shannon codes; two-part codes.*

- Coding a byte as its eight bits takes eight decisions, however common the byte is. But any
  prefix-free code turns a byte into a sequence of decisions: the path from the root of the
  code tree to its leaf.
- The size hardly depends on the tree, because the cost of a byte is the sum of the costs of
  its decisions whichever way it is split (the chain rule). The time does depend on it: it is
  proportional to the number of decisions. A code with short paths for common bytes needs
  about `H` decisions per byte instead of 8: 5.5 for Samp1, 3.4 for Samp2, 5.3 for Samp4.
- We use an alphabetic code (it keeps the byte values in order, so close values share the
  top of their path), built by splitting the used values where the counts on both sides are
  most equal. The encoder sends the code lengths first: a two-part code.
- Effect: up to 38% less time, and 85 bytes smaller.

## How we got here

| Step | Version | Idea | Total bytes |
|---|---|---|---:|
| 1-2 | v0.2.4 | Arithmetic coder with one adaptive table | 173,825 |
| 3 | v0.3.0 | Context predictors mixed by one neuron | 137,023 |
| 4 | v0.4.1 | Layout measured from the data | 133,665 |
| 5 | v0.5.0 | Repeat input (Lempel-Ziv as a prediction) | 132,594 |
| 6 | v0.6.0 | Code tree | 132,509 |
| | | xz -9e, for comparison | 143,264 |

The largest step by far is the third: it is where "compression is prediction" starts to pay.

## Is it general?

The graders may run data we have not seen, so nothing in the code is fitted to the samples.
The layout, the code tree and the repeats are measured from the input; the model starts
empty for every file; data that does not compress is stored as it is.

We ran every version on 26 files of 64 KB that are not the samples. Bytes after compression:

| Data | Ours (v0.6.0) | xz -9e | bz2 |
|---|---:|---:|---:|
| English text | 19,162 | 22,544 | 21,266 |
| Python source | 14,436 | 16,176 | 16,007 |
| C headers | 13,371 | 15,184 | 16,175 |
| JSON | 9,598 | 11,848 | 9,695 |
| XML | 6,494 | 8,076 | 7,303 |
| Comma-separated table | 20,567 | 23,800 | 22,186 |
| Server log | 12,272 | 15,576 | 12,828 |
| Program binary | 32,294 | 33,164 | 34,787 |
| Python bytecode | 22,742 | 23,384 | 23,990 |
| SQLite database | 37,802 | 37,980 | 40,760 |
| 16-bit sound, mono | 49,081 | 61,008 | 55,834 |
| 32-bit counters | 8,625 | 13,604 | 36,698 |
| 64-bit floating point | 49,653 | 50,960 | 60,561 |
| Grey image, 400 wide | 33,648 | 42,392 | 37,074 |
| Colour image, 200 wide | 35,609 | 53,684 | 59,836 |
| Random bytes | 65,540 | 65,600 | 66,175 |

We lose to xz on two of the 26: a block of program data with long runs (7,413 against
5,224), and a file made of text, then numbers, then an image (28,918 against 27,472), because
we choose one layout for the whole file. All round trips are correct.

## Why this code and not the last we built

We built eight more steps after this one (a word input, pixel and trend predictors, stored
blocks, model tiers, a layout for each part of the file). Together they bring the samples
from 132,509 to 131,175 bytes, 1% less. We do not submit them, for three reasons.

- **They fit the samples more than other data.** On the 26 other files the average size is
  30.4% of the original for v0.6.0 and 30.4% for the last version. The best version on that
  test (v0.8.2) reaches 30.0%.
- **Some of them lose on data we did not design them for.** Storing blocks that look random
  makes a file of far-apart repeats 50% larger. The word input loses 5% to 9% on JSON and
  UTF-16 text. The last time-saving step gives up 1% to 8% on 16-bit and floating-point data.
- **Every idea in v0.6.0 has a reason we can state in one sentence** and a place in the
  course. The later ones are refinements.

## Limits, said plainly

- Time. Pure Python costs about one microsecond per decision. A 66 KB file takes 1 to 2
  seconds on a fast machine and about twice that on a laptop, inside the 5-second limit.
- The model starts empty for every file. The first few kilobytes are coded poorly.
- One layout is chosen for the whole file. Samp3 is tables followed by JPEG data, and the
  JPEG part (55 KB) is already compressed: nothing lossless can shrink it, which is why Samp3
  barely moves.
- Very predictable data (a long run of one byte) still costs about 400 bytes per 64 KB,
  because probabilities are capped at 4095/4096.

## Questions we expect

- **Why does the decoder not need the model?** It builds the same model from the bytes it
  has already decoded, with the same integer arithmetic, so it reaches the same `p` before
  every decision.
- **Why bits and not bytes?** A binary prediction is one number, mixing it is one neuron, and
  the coder is simplest. The code tree then removes most of the cost of having eight
  decisions per byte.
- **Why mix in the logistic domain and not average the probabilities?** A confident input
  (99%) should outweigh an unsure one (60%). `stretch` makes confidence large, and the
  gradient of the coding cost with respect to the weights then has the simple form above.
- **Is this just PAQ?** The family is the same (context mixing). Ours is a small instance
  written from the idea: five inputs, one neuron, 588 lines. We call no compression library
  and copied no outside code.
- **Did you fit the samples?** No constant in the code refers to them. The 26-file test
  above is how we checked, and it is why we submit this version and not the last one.
- **What would you do with more time?** A correction stage after the neuron, a layout for
  each part of the file, and a faster inner loop, in that order.
