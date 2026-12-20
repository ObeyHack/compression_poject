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
uv run compression encode IN OUT                 # command line interface
uv run python scripts/build_site.py --out /tmp/site  # progress site sources (MkDocs)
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

Every pull request into `dev` names the version it will be released as, in its title:
`compression(<component>): vX.Y.Z <Summary>`. Bump Z for fixes and small steps, Y for a new
capability, X for the submitted version.

- The `Conventions` check rejects a pull request into `dev` unless its title has that form and
  the version is higher than both the latest tag and the version in an open release pull request.
- It also rejects a branch that is not rebased on the current tip of `dev` or that contains
  merge commits. When `dev` moves, rebase (`git rebase origin/dev`, or GitHub's "Update with
  rebase"), never merge `dev` into the branch.
- When a pull request merges into `dev`, the `Release PR` workflow opens the `dev` into `main`
  pull request titled `compression(release): vX.Y.Z <Summary>` with that pull request's version
  and summary, or updates the title of the one already open and adds the pull request to its list.
  It uses the `RELEASE_TOKEN` secret when present, so the new pull request starts its checks.
- The `Conventions` check rejects a pull request into `main` unless its title has the release
  form and the version is higher than the latest tag.
- Merge with a merge commit (the default). Its message contains the title, and the `Tag main`
  workflow reads the version from it and tags the merge commit.
- The `Tag main` workflow then builds the package with that version and publishes a GitHub
  release with the wheel and sdist attached.
- Before publishing, it runs `scripts/bench.py` against the previous release's `bench.json`,
  puts the results table (sizes, change, time) in the release notes and
  attaches the new `bench.json`. The releases are the progress timeline. Every pull request's
  CI summary shows the same table against the latest release.

## Progress site

After every release the `Docs site` workflow publishes the plan, the step notes in
`.claude/docs/branches/` and a results table built from each release's `bench.json` on GitHub
Pages (`scripts/build_site.py` writes the MkDocs sources). The site is about compression only:
every compression branch adds its `NN-<topic>.md` step note (titled `# Step N: <idea>`), served
as is, one page per step. Tooling notes stay out of `branches/`, and the results table only lists
releases that changed `src/compression_project/`.
