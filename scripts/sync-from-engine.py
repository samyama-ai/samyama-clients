#!/usr/bin/env python3
"""Bring client-package changes from samyama-graph into this repository.

While the client packages still live in samyama-graph as well (the transition
in Samyama.ai/samyama-cloud#389), SDK work keeps landing there. This carries it
over at each engine release:

    scripts/sync-from-engine.py --engine ../samyama-graph v1.17.0 v1.18.0 --list
    scripts/sync-from-engine.py --engine ../samyama-graph v1.17.0 v1.18.0

Sync between engine TAGS. This repository pins the engine exactly, so SDK
changes taken from an untagged branch can need engine APIs the pinned version
does not have.

Why a net diff and not a commit-by-commit replay: samyama-graph merges dev into
feature branches and promotes dev to main, so the same change often reaches a
tag through two different commits (a rebased copy, then a later fix on top).
Replaying FROM..TO commit by commit then stops on changes that are already
here. The difference between two tags is exact by construction.

What it does:
  1. Takes `git diff FROM TO` limited to the client paths in samyama-graph.
  2. Rewrites the paths to this repository's layout (sdk/python -> python, ...).
  3. Fetches TO's objects into this repository (no ref is kept) and applies the
     diff with `git apply -3`, so a change to a file this repository has also
     edited (the manifests, mostly) is a real three-way merge.
  4. Commits it. The message lists every samyama-graph commit in the range that
     touched a client path, and credits their authors with Co-authored-by.

On a conflict it stops with the conflicted files in the working tree and the
commit message saved to SYNC_MSG in the git directory; the script prints the
exact `git commit -F ...` to run after resolving and `git add`.

After a sync: run scripts/bump-client-version.py TO_VERSION, and grep the
result for old engine paths (`sdk/python`, `sdk/fixtures`, ...), which the
synced files can carry in comments and strings.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

# engine path prefix -> path prefix in this repository. Longest prefix wins.
PATH_MAP = {
    "crates/samyama-sdk/": "crates/samyama-sdk/",
    "crates/samyama-cli/": "crates/samyama-cli/",
    "crates/samyama-convert/": "crates/samyama-convert/",
    "sdk/python/": "python/",
    "sdk/typescript/": "typescript/",
    "sdk/fixtures/": "fixtures/",
    "sdk/VALUE-TYPES.md": "docs/VALUE-TYPES.md",
    "docs/KG-CATALOG.md": "docs/KG-CATALOG.md",
}

# Engine files under those paths that this repository deliberately does not
# carry. sdk/python had its own lockfile; here the Rust workspace shares one.
EXCLUDE = ["sdk/python/Cargo.lock"]

# Authors never credited as co-authors (bots, automation).
NOT_A_PERSON = re.compile(r"\[bot\]|noreply@github\.com$|^github-actions", re.I)

# Header lines in a diff that name a path. Content lines are never rewritten.
HEADER = re.compile(
    r"^(diff --git a/(?P<a>\S+) b/(?P<b>\S+)"
    r"|--- a/(?P<minus>\S+)"
    r"|\+\+\+ b/(?P<plus>\S+)"
    r"|(?P<kw>rename from|rename to|copy from|copy to) (?P<named>\S+))$"
)


def git(*args: str, cwd: pathlib.Path, check: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True)
    if check and result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{result.stderr}")
    return result.stdout


def remap(path: str) -> str:
    for prefix in sorted(PATH_MAP, key=len, reverse=True):
        if path == prefix or path.startswith(prefix):
            return PATH_MAP[prefix] + path[len(prefix):]
    raise SystemExit(f"no mapping for {path}")  # the diff is limited to PATH_MAP


def rewrite(diff: str) -> str:
    out, in_header = [], False
    for line in diff.splitlines(keepends=True):
        body = line.rstrip("\n")
        if body.startswith("diff --git "):
            in_header = True
        elif body.startswith("@@") or body.startswith("GIT binary patch"):
            in_header = False
        match = HEADER.match(body) if in_header else None
        if match:
            if match["a"]:
                body = f"diff --git a/{remap(match['a'])} b/{remap(match['b'])}"
            elif match["minus"]:
                body = f"--- a/{remap(match['minus'])}"
            elif match["plus"]:
                body = f"+++ b/{remap(match['plus'])}"
            else:
                body = f"{match['kw']} {remap(match['named'])}"
            line = body + "\n"
        out.append(line)
    return "".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("from_ref", help="engine tag this repo already matches, e.g. v1.17.0")
    parser.add_argument("to_ref", help="engine tag to sync up to, e.g. v1.18.0")
    parser.add_argument("--engine", required=True, type=pathlib.Path, help="path to a samyama-graph clone")
    parser.add_argument("--list", action="store_true", help="show what would change, apply nothing")
    args = parser.parse_args()

    engine = args.engine.resolve()
    for ref in (args.from_ref, args.to_ref):
        git("rev-parse", "--verify", f"{ref}^{{commit}}", cwd=engine)
    paths = list(PATH_MAP) + [f":(exclude){p}" for p in EXCLUDE]
    span = f"{args.from_ref}..{args.to_ref}"

    log = git("log", "--reverse", "--topo-order", "--no-merges", "--format=%H%x09%an <%ae>%x09%s",
              span, "--", *paths, cwd=engine)
    commits = [line.split("\t", 2) for line in log.splitlines() if line]
    stat = git("diff", "--stat=120", args.from_ref, args.to_ref, "--", *paths, cwd=engine)

    print(f"{len(commits)} samyama-graph commits touch client paths in {span}")
    for sha, author, subject in commits:
        print(f"  {sha[:10]} {subject}  [{author.split(' <')[0]}]")
    if not stat.strip():
        print("no net change to client paths; nothing to sync")
        return
    print("\nnet change (engine paths):\n" + stat)
    if args.list:
        return

    if git("status", "--porcelain", "--untracked-files=no", cwd=ROOT).strip():
        sys.exit("working tree has uncommitted changes; commit or stash them first")

    diff = git("diff", "--binary", "--full-index", args.from_ref, args.to_ref, "--", *paths, cwd=engine)
    git_dir = pathlib.Path(git("rev-parse", "--absolute-git-dir", cwd=ROOT).strip())
    patch = git_dir / "SYNC_PATCH"
    patch.write_text(rewrite(diff))

    authors = []
    for _, author, _ in commits:
        if author not in authors and not NOT_A_PERSON.search(author):
            authors.append(author)
    to_sha = git("rev-parse", f"{args.to_ref}^{{commit}}", cwd=engine).strip()
    message = [
        f"sync: client packages from samyama-graph {args.from_ref} -> {args.to_ref}",
        "",
        f"Net change to the client paths between samyama-graph {args.from_ref} and",
        f"{args.to_ref} ({to_sha[:10]}), remapped to this repository's layout by",
        "scripts/sync-from-engine.py. Engine commits in the range that touched them:",
        "",
        *[f"- {sha[:10]} {subject}" for sha, _, subject in commits],
        "",
        *[f"Co-authored-by: {a}" for a in authors],
    ]
    msg_file = git_dir / "SYNC_MSG"
    msg_file.write_text("\n".join(message) + "\n")

    print(f"fetching {args.to_ref} objects from {engine} ...")
    git("fetch", "--quiet", "--no-tags", str(engine), args.to_ref, cwd=ROOT)

    result = subprocess.run(["git", "apply", "-3", "--index", str(patch)], cwd=ROOT, text=True, capture_output=True)
    print(result.stdout + result.stderr, end="")
    if result.returncode != 0:
        print("\nconflicts above. Resolve them, `git add` the files, then:\n"
              f"  git commit -F {msg_file}")
        sys.exit(1)

    git("commit", "-q", "-F", str(msg_file), cwd=ROOT)
    patch.unlink()
    print(git("log", "-1", "--stat", "--format=committed %h %s", cwd=ROOT))
    print(f"next: scripts/bump-client-version.py {args.to_ref.lstrip('v')}, then grep for stale "
          "engine paths (sdk/python, sdk/fixtures, ...).")


if __name__ == "__main__":
    main()
