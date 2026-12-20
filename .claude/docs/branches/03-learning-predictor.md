# Step 3: A predictor that learns while it compresses

Follows the design of 3Blue1Brown's "Compression is Intelligence, part 3"
(<https://www.youtube.com/watch?v=qbsb9DpdZ6s>): a model predicts what comes next, an
arithmetic coder turns each prediction into `-log2 p` bits, and the model is trained on the fly
by gradient descent on exactly that cost.

## Thinking

- Step 1 predicted every byte on its own and paid the order-0 entropy. The video's point is
  that the coder is already as good as it gets; the size is the model's cross-entropy, so the
  only way down is a better predictor.
- The video plugs in a language model with its knowledge built in. We cannot (standard library
  only, 5 seconds), but its last section describes the version we can build: start both sides
  from the same empty model and let it learn from each symbol as it is coded. The decoder
  repeats the same updates, so nothing extra is sent.
- A language model predicts a distribution over thousands of tokens with a deep network. Ours
  predicts one bit at a time with one neuron, so a prediction is a single probability and a
  training step is a handful of integer operations.
- What should the neuron look at? Text is predictable from the last few letters, but how many
  letters is best changes from place to place. So we give it four opinions, from contexts of 1,
  2, 3 and 4 previous bytes, and let gradient descent learn how much to trust each.

## How it works

Each byte is coded as eight bits, most significant first. For every bit:

1. **Four inputs.** Each context (the previous 1, 2, 3 or 4 bytes, plus the bits of the current
   byte seen so far) owns a probability that the next bit is 1. Order 1 has its own table;
   orders 2 to 4 share one hashed table of 4 million slots.
2. **Mix.** With `stretch(p) = ln(p / (1 - p))` and `squash` its inverse (the logistic
   function): `p = squash(w1*stretch(p1) + ... + w4*stretch(p4))`. Stretching gives a confident
   input (p near 0 or 1) a large value, so it can outvote three unsure ones.
3. **Code.** The arithmetic coder splits its interval `[low, high]` in proportion to `p` and
   keeps the part of the bit that occurred. When the top bytes of `low` and `high` agree, that
   byte is written and the interval is stretched by 256.
4. **Learn.** The cost of the bit was `-log2 p`. Its gradient with respect to weight i is
   `-(bit - p) * stretch(p_i)`, so each weight moves by `rate * (bit - p) * stretch(p_i)`:
   inputs that pointed the right way gain weight. Each context's own probability also moves
   towards the bit, by `1 / (n + 1.5)` of the error after n visits: fast while the context is
   new, slower once it has evidence. There is one set of four weights per position inside the
   byte.

The decoder runs steps 1, 2 and 4 identically and, in step 3, reads the bit from which part of
the interval holds the coded number. Everything is integer arithmetic (tables for `stretch`,
`squash` and the probability updates), so both sides agree on any machine.

File format: the length as a varint, then the coded bits.

## Results

| Sample | Before (v0.2.4) | After | Change | xz -9e | Time (enc + dec) |
|---|---:|---:|---:|---:|---:|
| Samp1 | 41,553 | 18,728 | -54.9% | 19,364 | 1.40s |
| Samp2 | 27,216 | 22,056 | -19.0% | 23,856 | 1.39s |
| Samp3 | 62,679 | 61,006 | -2.7% | 60,316 | 1.49s |
| Samp4 | 42,377 | 35,233 | -16.9% | 39,728 | 1.57s |
| Total | 173,825 | 137,023 | -21.2% | 143,264 | |

- Samp1 falls from 5.06 to 2.28 bits per character and passes xz. The video's large model
  reaches under 1 bit because it knows English beforehand; ours learns it from 64 KB.
- Three of four files now beat xz, and the total does too.
- Learning rates mattered: lowering the weight rate from the first guess saved 3,500 bytes in
  total. One set of weights per bit position beat a single shared set by about 1,300 bytes.
- Time grew from 0.4 s to about 1.5 s per file on the cloud machine: every bit costs four table
  lookups, one mix and five updates in pure Python. Replacing the probability update by lookup
  tables took it down from 2.3 s.

## What it leaves to improve

- The inputs only look at the bytes just before. Samp2 is made of 16-bit numbers, Samp4 is an
  image whose rows are 512 pixels (the pixel above is a better hint than the pixel four back),
  and Samp3 has tables of 32-bit numbers. Each needs an input that looks at the right place.
- Samp3 is mostly JPEG data (55,678 of its bytes) that no model here can predict. Its gain can
  only come from the 10 KB of tables in front of it.
- The final probability is used as it comes out of the neuron. A second small stage that
  corrects it from experience is the usual next gain.
- The model starts empty. A small built-in prior is the video's main lever and is still unused.
