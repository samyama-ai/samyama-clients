#!/usr/bin/env python3
"""Check that client releases and engine dependency pins share one version."""

from __future__ import annotations

import json
import pathlib
import tomllib


ROOT = pathlib.Path(__file__).resolve().parents[1]


def toml(path: str) -> dict:
    with (ROOT / path).open("rb") as file:
        return tomllib.load(file)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"version check failed: {message}")


workspace = toml("Cargo.toml")["workspace"]["package"]["version"]
python_cargo = toml("python/Cargo.toml")["package"]["version"]
python_project = toml("python/pyproject.toml")["project"]["version"]
typescript = json.loads((ROOT / "typescript/package.json").read_text())["version"]

require(python_cargo == {"workspace": True}, "python Cargo package must inherit workspace.version")
require(python_project == workspace, f"PyPI version {python_project} != workspace {workspace}")
require(typescript == workspace, f"npm version {typescript} != workspace {workspace}")

for manifest in (
    "crates/samyama-sdk/Cargo.toml",
    "crates/samyama-cli/Cargo.toml",
    "crates/samyama-convert/Cargo.toml",
):
    require(
        toml(manifest)["package"]["version"] == {"workspace": True},
        f"{manifest} package must inherit workspace.version",
    )

pins = {
    "crates/samyama-sdk/Cargo.toml": ("samyama", "samyama-graph-algorithms", "samyama-optimization"),
    "crates/samyama-convert/Cargo.toml": ("samyama",),
    "crates/samyama-cli/Cargo.toml": ("samyama", "samyama-sdk"),
    "python/Cargo.toml": ("samyama-sdk",),
}
for manifest, dependencies in pins.items():
    document = toml(manifest)
    declared = {**document.get("dependencies", {}), **document.get("dev-dependencies", {})}
    for dependency in dependencies:
        spec = declared.get(dependency)
        require(isinstance(spec, dict), f"{manifest} is missing dependency {dependency}")
        expected = f"={workspace}"
        require(
            spec.get("version") == expected,
            f"{manifest} {dependency} pin {spec.get('version')} != {expected}",
        )

print(f"client package versions and engine pins agree at {workspace}")
