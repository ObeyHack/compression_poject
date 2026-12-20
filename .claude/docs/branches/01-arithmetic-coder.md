# 01 feature/arithmetic-coder: basic order-0 arithmetic coder

Step 1 of `plan.md`. Goal: the simplest real compressor, to get a feel for arithmetic coding
before adding context models. Clarity over speed.

## Thinking

- Shannon: a symbol of probability p is worth `-log2 p` bits. Huffman rounds that to whole
  bits per symbol; arithmetic coding does not, so its total length is within about 2 bits of
  `-log2 P(file)` (TA 6). Every later step only has to improve the probabilities; the coder
  stays the same.
- We do not know the byte distribution in advance, and sending a table costs bytes. So the model
  is adaptive: encoder and decoder both start from the same counts and update them after every
  byte, so they always agree without a table being sent.
- Order 0 means each byte is predicted on its own, ignoring its neighbours. Its cost is about
  the order-0 entropy, which is the baseline the next steps must beat.

## How it works

- `arithmetic.py`: the interval `[low, high]` is kept in 32-bit integers. Each symbol narrows it
  to its share `[cum_low, cum_high) / total`. Once the top bit of `low` and `high` agree it is
  sent and the interval is doubled. If the interval straddles the middle while staying inside
  [1/4, 3/4), the next bit is not known yet; it is counted as "pending" and sent, inverted,
  after the next known bit. This keeps the interval wide enough to never collapse.
- `model.py`: 256 counts, all starting at 1 (Laplace: nothing has probability 0). A coded byte
  adds 32 to its count, so the model trusts what it has seen quickly. When the total passes 2^16
  all counts are halved: this keeps the arithmetic in range and lets old statistics fade.
- File format: the input length as a varint, then the coded bits. The decoder stops after that
  many bytes, so no end-of-file symbol is needed.

## Results

| Sample | Encoded | Order-0 entropy | xz -9e | Time (enc + dec) |
|---|---:|---:|---:|---:|
| Samp1 | 41,553 | 43,189 | 19,364 | 0.59s |
| Samp2 | 27,216 | 27,041 | 23,856 | 0.51s |
| Samp3 | 62,679 | 64,123 | 60,316 | 0.71s |
| Samp4 | 42,377 | 43,312 | 39,728 | 0.58s |
| Total | 173,825 | | 143,264 | |

- Three files beat their static order-0 entropy: halving the counts lets the model follow
  local changes in the data, which a single fixed table cannot.
- Samp1 (text) is more than twice xz: text is predictable from the previous letters, which
  order 0 ignores. That is the next big gain (contexts, then PPM).
- Times are on the cloud machine; a laptop measured 1.3 to 4.7 s, so speed matters.

## Why it is slow

Decoding is about three times slower than encoding. To find which byte the code points to,
the decoder rebuilds the running totals of all 256 counts for every byte (85% of decode time).
The next branch fixes this without changing the output.
