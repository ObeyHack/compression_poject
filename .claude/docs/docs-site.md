# Progress site on GitHub Pages

Tooling, not a compression step, so it is not on the site: it publishes the steps so the progression can be read and shown.

## Thinking

- Each branch already writes a step note (`NN-<topic>.md`) and each release attaches its
  `bench.json`. Together they are the story of the project; they only needed one place to read.
- The site is rebuilt from those files after every release, so nobody maintains it by hand and it
  can never disagree with the repository.

## How it works

- `scripts/build_site.py` writes MkDocs sources: the plan, one page per step note, and a results table at the top of the home
  page, built from the `bench.json` of every GitHub release (sizes per sample, total, and the
  slowest encode plus decode time), with xz -9e as the reference.
- The `Docs site` workflow runs after `Tag main`, builds the site with Material for MkDocs (dark
  theme) and deploys it to GitHub Pages. MkDocs runs only in CI, so the package keeps no
  dependencies.

## Results

The Results page shows the timeline so far: 262,912 bytes (identity) down to 173,825 bytes
(order-0 arithmetic coding), and the slowest file from 0.98 s to 0.56 s after the Fenwick tree.
