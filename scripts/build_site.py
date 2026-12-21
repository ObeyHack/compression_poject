"""Build the progress site: the plan, one page per branch step, and a results timeline.

The pages come from ``.claude/docs`` (the plan and ``branches/NN-<topic>.md``); the timeline is
built from the ``bench.json`` attached to every GitHub release that changed the codec. The site is written as MkDocs
sources into ``--out``; the ``Docs site`` workflow builds and publishes it on GitHub Pages.

    uv run python scripts/build_site.py --out /tmp/site     # needs `gh` signed in for the timeline
    uvx --with mkdocs-material mkdocs serve -f /tmp/site/mkdocs.yml
"""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / ".claude" / "docs"
REPO = "ObeyHack/compression_poject"
SAMPLES = ["Samp1.bin", "Samp2.bin", "Samp3.bin", "Samp4.bin"]
BASELINE = {"xz -9e": [19364, 23856, 60316, 39728]}


def changed_codec(tag: str) -> bool:
    """True when ``tag`` changed the codec since the previous tag (tooling releases are left out)."""
    git = ["git", "-C", str(ROOT)]
    prev = subprocess.run(
        [*git, "describe", "--tags", "--abbrev=0", f"{tag}^"],
        capture_output=True,
        text=True,
        check=False,
    )
    if prev.returncode != 0:
        return True
    diff = [*git, "diff", "--quiet", prev.stdout.strip(), tag, "--", "src/compression_project"]
    return subprocess.run(diff, check=False).returncode != 0


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def releases() -> list[dict]:
    """Releases with a bench.json, oldest first, each with its results attached."""
    found = []
    for rel in json.loads(gh("api", f"repos/{REPO}/releases?per_page=100")):
        asset = next((a for a in rel["assets"] if a["name"] == "bench.json"), None)
        if asset is None or not changed_codec(rel["tag_name"]):
            continue
        path = f"repos/{REPO}/releases/assets/{asset['id']}"
        bench = gh("api", path, "-H", "Accept: application/octet-stream")
        found.append(
            {
                "tag": rel["tag_name"],
                "date": rel["published_at"][:10],
                "url": rel["html_url"],
                "name": rel["name"] or rel["tag_name"],
                "bench": json.loads(bench),
            }
        )
    return sorted(found, key=lambda r: [int(x) for x in re.findall(r"\d+", r["tag"])])


def results_page(rels: list[dict]) -> str:
    head = (
        "| Version | " + " | ".join(s.removesuffix(".bin") for s in SAMPLES) + " | Total | Time |"
    )
    lines = [
        "# Results",
        "",
        "Encoded size in bytes of each sample, per release that changed the compressor (smaller is",
        "better), and the encode plus decode time of the slowest sample on the CI machine.",
        "",
        head,
        "|---|" + "---:|" * (len(SAMPLES) + 2),
    ]
    for r in rels:
        results = r["bench"]["results"]
        sizes = {x["sample"]: x["encoded"] for x in results}
        slowest = max(x["encode_seconds"] + x["decode_seconds"] for x in results)
        row = [f"{sizes.get(s, 0):,}" for s in SAMPLES]
        lines.append(
            f"| [{r['tag']}]({r['url']}) | "
            + " | ".join(row)
            + f" | **{sum(sizes.get(s, 0) for s in SAMPLES):,}** | {slowest:.2f}s |"
        )
    for name, sizes in BASELINE.items():
        lines.append(
            f"| {name} | " + " | ".join(f"{n:,}" for n in sizes) + f" | {sum(sizes):,} | |"
        )
    return "\n".join(lines) + "\n"


def title_of(path: Path) -> str:
    first = path.read_text().splitlines()[0]
    return first.lstrip("# ").strip()


def build(out: Path, with_results: bool) -> None:
    if out.exists():
        shutil.rmtree(out)
    pages = out / "docs"
    (pages / "steps").mkdir(parents=True)
    shutil.copy(DOCS / "plan.md", pages / "plan.md")
    shutil.copy(DOCS / "presentation.md", pages / "presentation.md")
    steps = sorted((DOCS / "branches").glob("*.md"))
    for step in steps:
        shutil.copy(step, pages / "steps" / step.name)
    # The home page opens with the results table, then links to the plan and the steps.
    intro = (
        "Elements of Information Theory 26-27, HUJI. The compressor is built one step per branch;\n"
        "each step page explains the idea, how it works, its results and what it leaves to improve.\n\n"
        "- [The submitted compressor, explained](presentation.md)\n"
        "- [Plan](plan.md): what is submitted, what was explored and what remains\n"
        + "".join(f"- [{title_of(s)}](steps/{s.name})\n" for s in steps)
    )
    table = results_page(releases()).replace("# Results\n", "## Results\n") if with_results else ""
    (pages / "index.md").write_text(
        "# Lossless compression project\n\n" + table + "\n## Steps\n\n" + intro
    )
    nav = [
        "  - Results: index.md",
        "  - Explained: presentation.md",
        "  - Plan: plan.md",
        "  - Steps:",
    ]
    nav += [f'      - "{title_of(s)}": steps/{s.name}' for s in steps]
    (out / "mkdocs.yml").write_text(
        "site_name: Compression project progress\n"
        f"repo_url: https://github.com/{REPO}\n"
        "theme:\n  name: material\n  features: [navigation.sections]\n"
        "  palette:\n    scheme: slate\n    primary: indigo\n    accent: indigo\n"
        "markdown_extensions: [tables, admonition]\n"
        "nav:\n" + "\n".join(nav) + "\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="directory for the MkDocs sources")
    parser.add_argument("--no-results", action="store_true", help="skip the release timeline")
    args = parser.parse_args()
    build(args.out, not args.no_results)
    print(f"Wrote {args.out}/mkdocs.yml")


if __name__ == "__main__":
    main()
