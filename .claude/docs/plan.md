# Plan

The compressor was built one step per branch. Each step was small enough to run, measure with
`uv run python scripts/bench.py` and understand before the next one. This page says what is
in the submitted code, what was explored and left out, and what remains to do.

Reference points (bytes, Samp1..Samp4): xz -9e = 19,364 / 23,856 / 60,316 / 39,728
(total 143,264); order-0 entropy = 43,189 / 27,041 / 64,123 / 43,312.

## What we submit

The code of v0.6.0 (steps 1 to 6): **132,509 bytes** in total,
`17478,21079,59475,34477`. [The submitted compressor, explained](presentation.md) describes
it from start to finish.

| Step | Idea | Course link | Total bytes |
|---|---|---|---:|
| 1 | Arithmetic coder with one adaptive table | Arithmetic coding, sequential estimates | 173,825 |
| 2 | Faster decoding (Fenwick tree) | | 173,825 |
| 3 | Context predictors mixed by one neuron that learns while it compresses | Conditional entropy, Markov sources | 137,023 |
| 4 | Layout (numbers, rows) measured from the data | Two-part codes | 133,665 |
| 5 | Repeat input | Lempel-Ziv | 132,594 |
| 6 | Code tree measured from the data | Prefix codes, Kraft, two-part codes | 132,509 |

## How the version was chosen

The graders may run data we have not seen, so the choice was made on 26 files of 64 KB that
are not the samples (text, source code, tables, binaries, numbers, images, sound, mixed
files), not on the samples alone. Average size as a share of the original:

| Version | Adds | Other data | Samples total |
|---|---|---:|---:|
| v0.4.1 | Layout | 31.4% | 133,665 |
| v0.5.0 | Repeat input | 30.6% | 132,594 |
| **v0.6.0** | **Code tree** | **30.4%** | **132,509** |
| v0.7.0 | Word input | 30.4% | 131,990 |
| v0.8.2 | Pixel and trend predictors | 30.0% | 131,403 |
| v0.9.0 | Stored blocks | 30.5% | 131,175 |
| v0.9.3 | Model tiers, layout per part | 30.4% | 131,175 |

From v0.5.0 on, every version is within 2% of the others on other data. The later steps help
the samples more than they help other data, some of them lose clearly on particular kinds of
data, and each adds a mechanism to explain. v0.6.0 is also the fastest on hard files.

## Explored and not submitted

Their notes are in `.claude/docs/explorations/`; the code is in the tags v0.7.0 to v0.9.3.

- **Word input (v0.7.0).** The current word in place of the order-4 input. Text -2% to -3%, but JSON
  and UTF-16 text +5% to +9%.
- **Predicted pixel, every number width, number trend (v0.8.0 to v0.8.2).** Better third
  inputs for rows and numbers. The best version on other data (30.0%), and the slowest on
  hard files.
- **Stored blocks (v0.9.0).** Blocks that look random are stored. Samp3 -234 bytes and much
  faster, but random-looking blocks that repeat far apart become 50% larger.
- **Work budget, layout per part, thin layouts (v0.9.1 to v0.9.3).** Time safeguards and a
  layout for each 16 KB part. Mixed files gain; 16-bit and floating-point data lose 1% to 8%.
- **PPM.** Pure PPM loses to the mixing predictor on every sample
  (`explorations/ppm.md`).
- **Correction stage after the neuron.** About -330 to -440 bytes for 25% to 40% more time.

## Still to do

1. Time the submitted code on a laptop: `uv run python scripts/bench.py`, every sample under
   5 seconds.
2. Build the submission: `uv run python scripts/build_submission.py` writes `project.zip`
   (only `encode.py`, `decode.py`, `lengths.txt` and `names.txt`; each Python file holds all the code it
   needs) after round-tripping the samples through it in fresh Python processes.
3. Upload `project.zip` before December 21, 23:59.
4. Prepare the talk from [the explanation](presentation.md).
