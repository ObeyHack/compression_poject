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
  downloaded sample data in `data/` (not tracked), helper scripts in `scripts/`.

## Commands

```sh
./scripts/install.sh                             # once: uv env, samples, AEL, skills, hooks
uv run ruff format . && uv run ruff check .      # formatting and lint
uv run pytest                                    # round-trip tests
uv run python scripts/bench.py -v                # lengths, time, change, tree of encoder steps
uv run python scripts/release_pr.py --minor      # open the dev into main PR with the right title
uv run compression encode IN OUT                 # command line interface
uv build                                         # wheel and sdist in dist/
ael check                                        # spec vs code (see .ael/)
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

The version is chosen in the title of the `dev` into `main` pull request:
`compression(release): vX.Y.Z <summary>`. `scripts/release_pr.py` opens (or retitles) that pull
request with the next version and the merged pull request titles as the summary. Bump Z for fixes and small steps, Y for a new
capability, X for the submitted version.

- The `Conventions` check rejects the pull request unless the title has that form and the
  version is higher than the latest tag.
- Merge with a merge commit (the default). Its message contains the title, and the `Tag main`
  workflow reads the version from it and tags the merge commit.
- The `Tag main` workflow then builds the package with that version and publishes a GitHub
  release with the wheel and sdist attached.
- Before publishing, it runs `scripts/bench.py` against the previous release's `bench.json`,
  puts the results table (sizes, change, time) in the release notes and
  attaches the new `bench.json`. The releases are the progress timeline. Every pull request's
  CI summary shows the same table against the latest release.
