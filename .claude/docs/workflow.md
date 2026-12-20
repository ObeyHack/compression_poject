# Workflow

- `main`: released state only. Only `dev` may be merged into `main` (enforced by the
  `Guard main` check). Every merge to `main` gets a `vX.Y.Z` tag.
- `dev`: integration branch. Working branches are named `feature/<topic>` or `bugfix/<topic>`
  and open pull requests into `dev`.
- Nothing is merged into `dev` or `main` without the owner explicitly accepting that pull request.
  Agents open pull requests and stop there.
- Commits are small (usually one file or less) and each one leaves the code compiling and the
  tests passing. Message format: `compression(<component>): <Capitalized message>`.
- CI on every pull request: format and lint (ruff), tests (pytest), `ael check --strict`.
- Keep the repository root clean: code in `src/`, tests in `tests/`, course documents in `docs/`,
  data in `data/`, helper scripts in `scripts/`.

## Commands

```sh
python -m pip install -e ".[dev]"   # once
ruff format . && ruff check .       # formatting and lint
pytest                              # round-trip tests
python scripts/measure.py           # sample lengths, lengths.txt format
ael check                           # spec vs code (see .ael/)
```

## AEL

The spec lives in `.ael/` ([ael.sh](https://ael.sh), v0.3.0). Run `ael check` before pushing.
After changing a bound signature or test, run `ael pin`. Commits that edit `.ael/` need
`git -c ael.allowSpecEdit=true commit`. Local hooks: `ael hook install git-pre-commit`.

## Enforced rules

- Rulesets protect `main` and `dev`: pull request required, no force pushes, no deletion, and the
  `Format and lint`, `Tests` and `AEL check` checks must pass.
- The `Conventions` check enforces branch names (`feature/<topic>` or `bugfix/<topic>` into `dev`,
  only `dev` into `main`) and the commit message format on every non-merge commit.
- Squash merging is disabled so the small commits are preserved; merged branches are deleted
  automatically.

## Versions

Every merge into `main` is tagged automatically by the `Tag main` workflow with the next patch
version (`v0.0.0` is the base commit, `v0.0.1` the baseline). To start a new minor or major
series, push that tag by hand (for example `v0.1.0`) and the workflow continues from it.
No GitHub Releases are published; the deliverable is `project.zip` built for submission.
