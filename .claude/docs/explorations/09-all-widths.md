# Step 9: Test every number width that stands out

A small fix found while testing step 8 on data that is not in the samples.

## Thinking

- `hints` proposes a number width (2, 4 or 8 bytes) when the match rate at that distance stands
  well above the rates one position either side. It stopped at the first width that passed.
- Interleaved 16-bit stereo sound has 4-byte frames (left, right). Its rate at distance 2 also
  stands out (the two channels are alike), so the search stopped at 2 and never offered 4.
  The trial then preferred "rows of 16" to 2-byte numbers, and neither is the real layout.
- A hint is cheap and the trial decides by size, so every width that stands out is now offered.
  It is the "engineering way" of the universal code for a finite family (lecture 8): try each
  candidate model and name the best one in the header; offering more candidates costs only the
  trials.

## Results

The four samples keep their layouts and sizes (131,562 in total). Samp2 and Samp3 now run one
to three more 4 KB trials, about 0.05 s each: encode plus decode 0.80 s and 1.48 s.

| Data (not in the samples) | Layout before | Layout after | Before | After | Change |
|---|---|---|---:|---:|---:|
| 16-bit stereo sound | rows of 16 | 4-byte numbers | 46,846 | 41,516 | -11.4% |
| Everything else in the test set | unchanged | | | | |

## Tried and left out

- Width 3 (RGB pixels) as a hint, and row layouts that also know the pixel width
  (`(3, row)`): the 4 KB trial chose them, but on the whole file they were 1 to 2% larger than
  plain rows on both RGB photos. A short trial can mislead when the candidates learn at
  different speeds.
