# Agent instructions

Lossless compression project (HUJI Elements of Information Theory 26-27).
Read `.claude/docs/guidelines-summary.md` for the task and `.claude/docs/workflow.md` for branching.

## Rules

- Never merge or push into `dev` or `main`. Open a pull request, report it, and wait for sean to
  accept that specific change. Passing CI is not approval.
- Keep the repository small. Not tracked: sample data (`data/`), `uv.lock`, and generated agent
  files (`.claude/skills/`, `.claude/settings.json`). `./scripts/install.sh` recreates all of them:
  it runs `uv sync`, downloads the samples, installs AEL and its skills and hooks.
- Agent files live in `.claude/` only. Tracked there: this file and `.claude/docs/`.
- Notes and documents written by agents (plans, workflow notes, summaries) go in `.claude/docs/`,
  never in `docs/`. `docs/` holds the course material and documents the team writes or asks for.
- Keep the repository root clean. Code in `src/`, tests in `tests/`, docs in `docs/`, data in
  `data/`, scripts in `scripts/`. Do not add new top-level files without a reason.
- The code is the `compression_project` package in `src/compression_project/`. `encode(data: bytes)
  -> bytes` and `decode(encoded: bytes) -> bytes` are its public interface; their signatures are
  fixed by the guidelines. Standard library only, since the grader runs them in a plain Python
  process. The grader's Python version is not known, so the codec modules keep to Python 3.6:
  type hints from `typing` (`List[int]`, `Optional[...]`), no newer syntax. Do not name a module `compression`: Python 3.14 has a standard library package by that name.
- The course submission needs `encode.py`, `decode.py`, `lengths.txt` and `names.txt` (the team
  members) at the top level of `project.zip`, and nothing else: each of the two files holds all the code it needs. Build it
  with `uv run python scripts/build_submission.py`, which joins the package's modules into the
  two files and round-trips the samples through the zip.
- Use uv: `uv sync`, `uv run pytest`, `uv run ruff format --check .`, `uv run ruff check .`.
  Each release publishes the wheel and sdist on the GitHub release.
- `README.md` only explains how to install and use the package. Keep everything else out of it.
- Every change must keep `pytest` green (`decode(encode(x)) == x`) and stay under 5 seconds
  for a 66 KB file. Report sample lengths with `uv run python scripts/bench.py`.
- The team must be able to explain the algorithm: prefer clear code and document the rationale
  in `.claude/docs/` unless sean asks for a document in `docs/`.
- Branches: name working branches `feature/<topic>` or `bugfix/<topic>`, pull request into `dev`;
  only `dev` merges into `main`.
- Versions: title every pull request into `dev` `compression(<component>): vX.Y.Z <Summary>` with a
  version above the latest tag and any open release PR. Keep the branch rebased on `dev` (no
  merge commits). After the merge, the `Release PR` workflow opens the `dev` into `main` pull
  request `compression(release): vX.Y.Z <Summary>`; its merge commit is tagged automatically.
- Commits: small, usually one file or less. Every commit must leave the code compiling and the
  tests passing, so an interface change and the tests it breaks go in the same commit.
- Commit messages: `compression(<component>): <Message starting with a capital letter>`, where
  the component is the area touched (`codec`, `tests`, `docs`, `ci`, `ael`, `agent`, `vscode`, ...).
- CI runs formatting (`ruff format --check`, `ruff check`), tests (`pytest`) and `ael check --strict`.
  Run all three before pushing.
- AEL: run `ael check` before pushing. Use the `ael-*` skills (installed into `.claude/skills/` by
  `./scripts/install.sh`) when reading or changing the spec in `.ael/`.
