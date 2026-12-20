# Exploration: PPM (prediction by partial matching)

Question: would PPM compress better than the learning predictor, either in its place or as
extra inputs to it? Measured on Dec 20-21 against v0.4.1 and against the open steps 5 and 6
(PR 36, repeat input; PR 38, code tree). Short answer: **no. PPM alone is 2 to 6% larger on
text and much larger on everything else, and its ideas added to our predictor gain under 1%
or cost too much time.** Nothing here changes the codec.

## What PPM is

PPM predicts the next byte from the longest context (the previous `k` bytes) that has been
seen before. Each context keeps counts of the bytes that followed it. If the next byte was
never seen after the current context, the coder sends an *escape* and falls back to the
context one byte shorter, down to "any byte". Bytes already ruled out by a longer context
are left out of the shorter ones (*exclusion*). The escape probability is the design choice:
method C gives it `distinct / (total + distinct)`, method D counts each byte as `2c - 1`
out of `2 * total`.

Both PPM and our predictor are the same course idea: a conditional model `p(next | context)`
fed to an arithmetic coder, so the size is the cross-entropy of the model. They differ in how
contexts of different lengths are combined. PPM picks one context and falls back by a fixed
rule. Our predictor asks all contexts at once and *learns* how much to trust each (the neuron).

## Test 1: PPM in place of the predictor

A byte-level PPM with exclusion was written from the description above (about 35 lines) and
its ideal size (the sum of `-log2 p`, no coder losses, so slightly in PPM's favour) measured
for orders 2 to 5 and methods C and D. Best PPM setting per file against v0.4.1:

| Data | Best PPM | PPM | v0.4.1 | PPM is |
|---|---|---:|---:|---:|
| Samp1 (text) | order 5, C | 19,776 | 18,594 | +6.4% |
| Samp2 (16-bit numbers) | order 2, D | 22,733 | 21,099 | +7.7% |
| Samp3 (tables, JPEG) | order 3, C | 65,899 | 59,479 | +10.8% |
| Samp4 (image rows) | order 2, C | 38,373 | 34,493 | +11.2% |
| English text | order 5, C | 17,005 | 16,171 | +5.2% |
| Python source | order 5, C | 14,249 | 13,594 | +4.8% |
| Comma-separated table | order 4, C | 14,700 | 11,437 | +28.5% |
| JSON | order 5, D | 4,641 | 4,542 | +2.2% |
| Program binary (ELF) | order 5, C | 33,964 | 32,817 | +3.5% |

(The non-sample files are 64 KB each, made for this test; they are not in the repository.)

Why it loses:

- **One context at a time.** PPM trusts the longest context even when it has been seen once.
  The neuron weighs a context seen once against a shorter one seen a hundred times, bit by bit.
- **Bytes, not bits.** A byte seen for the first time costs PPM an escape at every order. The
  bitwise predictor shares what it learned about the high bits between similar bytes, which
  is why the gap is largest on numbers and pixels.
- **No layout.** PPM contexts are the bytes just before. Our layout inputs look one number or
  one row back; PPM has no place for that.

PPM was fast (0.1 to 0.2 s per file for the model), so speed is not the reason to reject it.

## Test 2: PPM's longest context as one more input

PPM's best idea is that a long context seen before is a strong witness. As an input: a table
remembers, for the previous 7 bytes, the byte that followed them last time and how many times
in a row that guess was right; while the bits of the current byte agree with the guess, the
input says "the next bit is the guessed one" with a learned probability, and it is dropped at
the first wrong bit (PPM's escape).

| Variant (on v0.4.1) | Samp1 | English | Python | JSON | ELF | Time on text |
|---|---:|---:|---:|---:|---:|---:|
| v0.4.1 | 18,594 | 16,171 | 13,594 | 4,542 | 32,817 | 1.0 |
| guess as a fifth input | 17,949 | 15,471 | 12,974 | 2,903 | 32,121 | 1.25 |
| guess replaces the 3-byte input | 18,214 | 15,733 | 13,186 | 2,957 | 32,232 | 1.0 |

It works, but it is the same idea as the repeat input of step 5 (PR 36), found independently,
and step 5 does it better (Samp1 17,523) because it follows the copy byte by byte instead of
looking it up again. So it is not proposed. One thing worth keeping from it: replacing the
3-byte input by the guess gave 2% on text at no extra time, an option if time gets tight.

## Test 3: PPM ideas on top of steps 5 and 6

Measured on the code-tree branch (samples total 132,509; "text" is Samp1 plus the five
text-like test files, 90,792 bytes).

| Idea | Text | Other effect | Time |
|---|---:|---|---:|
| Choose the neuron's weights by how often the longest context was seen (PPM's "which order do we start from") | -0.7% | layouts worse (Samp4 +2.2%) | +5% |
| A second estimate after the neuron, indexed by the previous byte (PPM's secondary escape estimation) | -1.0 to -1.8% | Samp4 +1.6% | +40% |
| A 5 or 6-byte context in place of the 3 or 4-byte one | +0.5 to +2.7% | none | same |
| Drop the 3-byte input (the repeat input covers long contexts) | +1.4% | none | slightly faster |

None is worth its cost against the 5-second limit.

## Conclusion

- Keep the learning predictor. It already contains what makes PPM good (several context
  lengths, the longest match), and it combines them by learning instead of by a fixed rule.
- For the presentation: PPM is the natural course-level baseline, and the table in Test 1 is
  the evidence that mixing beats falling back.
