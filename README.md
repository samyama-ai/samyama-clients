# Samyama Clients

Client libraries and command-line tools for Samyama Graph. This repository
contains the Rust SDK, CLI, snapshot converter, Python SDK, TypeScript SDK, and
shared client fixtures. The database engine and its server-side libraries stay
in [samyama-graph](https://github.com/samyama-ai/samyama-graph).

The package sources are being established here with their Git history. They
remain in `samyama-graph` during the transition; no engine-repository paths are
removed as part of this initial extraction.

## Layout

- `crates/samyama-sdk` — Rust embedded and remote clients
- `crates/samyama-cli` — command-line client
- `crates/samyama-convert` — offline graph-format and snapshot converter
- `python` — Python bindings and MCP client
- `typescript` — TypeScript HTTP client
- `fixtures` — shared client contract fixtures
- `docs/VALUE-TYPES.md` — shared value-type contract
- `docs/KG-CATALOG.md` — v1.17.0 catalog snapshot used by the CLI consistency
  check; the engine repo remains its canonical home during the transition

Package names remain unchanged: `samyama-sdk`, `samyama-cli`, and
`samyama-convert` on crates.io, `samyama` on PyPI, and `samyama-sdk` on npm.

## Development

Rust packages are members of one workspace. Python and TypeScript have their
own toolchains under `python/` and `typescript/`. The Rust workspace pins the
matching engine crates at the same version. Until the matching `samyama` crate
is published to crates.io, a sibling checkout can be used for local builds by adding this
temporary, uncommitted override to `Cargo.toml`:

```toml
[patch.crates-io]
samyama = { path = "../samyama-graph" }
```

Remove the override after the engine crate is published.

```sh
cargo build --workspace
cd python && maturin develop
cd ../typescript && npm install && npm run build
```

Releases will follow the engine version. Publishing that engine version and
configuring trusted publishers are prerequisites for a client release. See
[issue #389](https://git.samyama.ai/Samyama.ai/samyama-cloud/issues/389) for the
migration plan and remaining cutover work.

## License

Apache-2.0. See [LICENSE](LICENSE).
