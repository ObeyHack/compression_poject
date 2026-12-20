"""Open (or retitle) the dev into main release pull request with a correctly named title.

The title must be ``compression(release): vX.Y.Z <summary>`` with a version above the latest
tag (the Conventions check enforces it). This script works both out:

- version: the latest ``vX.Y.Z`` tag, bumped by ``--patch`` (default), ``--minor`` or ``--major``;
- summary: the titles of the pull requests merged into dev since main, unless given.

If a dev into main pull request is already open, its title and body are updated instead.
It uses the GitHub CLI (``gh``), so run ``gh auth login`` once first.

    uv run python scripts/release_pr.py                    # next patch version
    uv run python scripts/release_pr.py --minor            # new capability
    uv run python scripts/release_pr.py --minor "Order-1 contexts"
    uv run python scripts/release_pr.py --dry-run          # show the title, open nothing

A pull request opened from a GitHub workflow with its built-in token would not start the
required checks, which is why this runs from your machine instead.
"""

import argparse
import json
import re
import subprocess
import sys

REPO = "ObeyHack/compression_poject"
TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
MERGE = re.compile(r"^Merge pull request #(\d+) ")


def run(*args: str) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()


def gh_api(path: str, *fields: str, method: str = "GET"):
    args = ["gh", "api", "-X", method, f"repos/{REPO}/{path}"]
    for field in fields:
        args += ["-f", field]
    return json.loads(run(*args) or "null")


def next_version(bump: str) -> str:
    tags = [TAG.match(t) for t in run("git", "tag", "--list", "v*").split()]
    versions = sorted(tuple(int(x) for x in m.groups()) for m in tags if m)
    major, minor, patch = versions[-1] if versions else (0, 0, 0)
    if bump == "major":
        return f"v{major + 1}.0.0"
    if bump == "minor":
        return f"v{major}.{minor + 1}.0"
    return f"v{major}.{minor}.{patch + 1}"


def merged_prs() -> list[tuple[int, str]]:
    """Pull requests merged into dev that main does not have yet, oldest first."""
    log = run("git", "log", "--merges", "--reverse", "--format=%s", "origin/main..origin/dev")
    numbers = [int(m.group(1)) for line in log.splitlines() if (m := MERGE.match(line))]
    return [(n, gh_api(f"pulls/{n}")["title"]) for n in numbers]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    bump = parser.add_mutually_exclusive_group()
    bump.add_argument("--patch", dest="bump", action="store_const", const="patch")
    bump.add_argument("--minor", dest="bump", action="store_const", const="minor")
    bump.add_argument("--major", dest="bump", action="store_const", const="major")
    parser.add_argument("summary", nargs="?", help="release summary (default: merged PR titles)")
    parser.add_argument("--dry-run", action="store_true", help="print the title and body only")
    args = parser.parse_args(argv)

    run("git", "fetch", "--quiet", "--tags", "origin", "main", "dev")
    prs = merged_prs()
    if not prs:
        print("dev has no merged pull requests that main lacks; nothing to release.")
        return 1

    # "compression(codec): Basic coder" -> "Basic coder"
    summary = args.summary or "; ".join(title.split(": ", 1)[-1] for _, title in prs)
    title = f"compression(release): {next_version(args.bump or 'patch')} {summary}"
    body = "## Included\n" + "".join(f"- #{n} {t}\n" for n, t in prs)
    print(title, body, sep="\n\n")
    if args.dry_run:
        return 0

    owner = REPO.split("/")[0]
    open_prs = gh_api(f"pulls?state=open&base=main&head={owner}:dev")
    if open_prs:
        number = open_prs[0]["number"]
        gh_api(f"pulls/{number}", f"title={title}", f"body={body}", method="PATCH")
        print(f"Updated https://github.com/{REPO}/pull/{number}")
    else:
        pr = gh_api(
            "pulls", f"title={title}", f"body={body}", "head=dev", "base=main", method="POST"
        )
        print(f"Opened {pr['html_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
