# Project guidelines

Source: [compression_project_guidelines.pdf](../../docs/guidelines/compression_project_guidelines.pdf)
(Elements of Information Theory 26-27, HUJI).

## Task

Build a lossless variable-length encoder and decoder in Python.

- `encode(data: bytes) -> bytes` in `encode.py`; `decode(encoded: bytes) -> bytes` in `decode.py`.
- `decode(encode(data)) == data` for every input of 0 to 2^20 bytes. The decoder runs in a
  fresh process and sees only the encoded bytes (headers, metadata, padding all live there).
- Score is `len(encode(data))` in bytes on each of the four samples; smaller is better.
- Encoding plus decoding a 66 KB file must finish within 5 seconds on a modern laptop.

## Submission

`project.zip` with, at the top level:

- `encode.py`, `decode.py` (must import any helper modules from inside the zip)
- `lengths.txt`: one line, four integers for Samp1..Samp4, comma separated, no spaces
  (for example `1200,3050,987,4201`)

Deadline: **December 21, 2026, 23:59**. No extensions. Groups of up to three.

## Rules and grading

- AI use is allowed, but every team member must be able to explain the algorithm and its rationale.
- Working code with modest gains: 2 bonus points.
- Best teams present (8-9 minutes): 2 to 10 bonus points, weighted on understanding.

## Samples

`data/samples/Samp1.bin` .. `Samp4.bin`, each 65,728 bytes, all MATLAB 5.0 MAT-files.

| File  | Order-0 entropy | zlib -9 | bz2    | xz -9e |
|-------|-----------------|---------|--------|--------|
| Samp1 | 43,189          | 21,202  | 19,331 | 19,364 |
| Samp2 | 27,041          | 28,999  | 24,999 | 23,856 |
| Samp3 | 64,123          | 60,847  | 62,227 | 60,316 |
| Samp4 | 43,312          | 42,852  | 37,950 | 39,728 |
