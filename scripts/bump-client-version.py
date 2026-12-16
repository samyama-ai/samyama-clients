#!/usr/bin/env python3
"""Bump the lockstep client version and exact engine/crate pins."""

from __future__ import annotations

import argparse
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


def replace_one(path: str, pattern: re.Pattern[str], replacement: str) -> None:
    file = ROOT / path
    original = file.read_text()
    updated, count = pattern.subn(replacement, original, count=1)
    if count != 1:
        raise SystemExit(f"expected one version field in {path}, found {count}")
    file.write_text(updated)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="new bare semantic version, e.g. 1.18.0")
    version = parser.parse_args().version
    if not SEMVER.fullmatch(version):
        raise SystemExit("version must be a bare semantic version such as 1.18.0")

    replace_one(
        "Cargo.toml",
        re.compile(r'(?m)^(version\s*=\s*")[^"]+("\s*)$'),
        rf"\g<1>{version}\2",
    )
    replace_one(
        "python/pyproject.toml",
        re.compile(r'(?m)^(version\s*=\s*")[^"]+("\s*)$'),
        rf"\g<1>{version}\2",
    )

    exact_pin = re.compile(r'(version\s*=\s*")=([0-9]+\.[0-9]+\.[0-9]+)(")')
    expected_counts = {
        "crates/samyama-sdk/Cargo.toml": 3,
        "crates/samyama-cli/Cargo.toml": 2,
        "crates/samyama-convert/Cargo.toml": 1,
        "python/Cargo.toml": 1,
    }
    for path, expected in expected_counts.items():
        file = ROOT / path
        original = file.read_text()
        updated, count = exact_pin.subn(rf"\g<1>={version}\3", original)
        if count != expected:
            raise SystemExit(f"expected {expected} exact pins in {path}, found {count}")
        file.write_text(updated)

    # The MCP Registry manifest for the PyPI package names the version twice:
    # the server's and the package's. Neither is a manifest the tools above read.
    server = ROOT / "server.json"
    original = server.read_text()
    updated, count = re.subn(
        r'(?m)^(\s*"version":\s*")[^"]+(")', rf"\g<1>{version}\2", original
    )
    if count != 2:
        raise SystemExit(f"expected 2 version fields in server.json, found {count}")
    server.write_text(updated)

    print(f"bumped Rust/Python manifests and exact dependency pins to {version}")


if __name__ == "__main__":
    main()
