# Workflow

- `main`: released state only. Only `dev` may be merged into `main` (enforced by the
  `Guard main` check). Every merge to `main` gets a `vX.Y.Z` tag.
- `dev`: integration branch. Feature branches open pull requests into `dev`.
- Keep the repository root clean: code in `src/`, tests in `tests/`, documents in `docs/`,
  data in `data/`, helper scripts in `scripts/`.

## Commands

```sh
python -m pip install -e ".[dev]"   # once
pytest                              # round-trip tests
python scripts/measure.py           # sample lengths, lengths.txt format
ael check                           # spec vs code (see .ael/)
```

## AEL

The spec lives in `.ael/` ([ael.sh](https://ael.sh), v0.3.0). Run `ael check` before pushing.
After changing a bound signature or test, run `ael pin`. Commits that edit `.ael/` need
`git -c ael.allowSpecEdit=true commit`. Local hooks: `ael hook install git-pre-commit`.
