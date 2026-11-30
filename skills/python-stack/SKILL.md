---
name: python-stack
description: The user's usual Python project stack and conventions (uv, pytest, mypy --strict, pydantic, pyyaml, plumbum, pydash, go-task). Use when creating, scaffolding or editing a Python project or tool
---

# Usual Python stack

- **uv** project, `src/` layout, `uv_build` backend, Python ≥ 3.12, `uv.lock` committed.
- **pytest** in `tests/`; `addopts = "-p no:cacheprovider"`. `tmp` fixture returns `local.path(str(tmp_path))`.
- **mypy --strict** on `src` and `tests`; ship `py.typed`.
- **plumbum**: paths are `local.path` / `LocalPath`; run commands with `local["cmd"]`; CLIs with `plumbum.cli`.
- **pydash** imported as `py_` (`merge`, `group_by`, `flatten`, ...).
- **functional style** (gentle suggestion): when appropriate, data can be
      frozen dataclasses or frozen pydantic models, collections can be
      `tuple` / `frozenset` / `Mapping`, with updates via `replace`
      (`dataclasses.replace` / `copy.replace`). For large collections updated
      often, `immutables.Map` (persistent HAMT, typed) beats copying.
- **pydantic** v2 parses payloads; raise a domain error on `ValidationError`; enable the `pydantic.mypy` plugin.
- **config layering**: `config/default.yml` (committed) + gitignored
      `config/local.yml` overlaid per key via `ChainMap(local, default)`; CLI
      flags win over both; the merged result is validated by a frozen pydantic
      model (`extra="forbid"` catches typo'd keys, `~` expanded in paths) that
      raises the domain error; `pyyaml` + `types-PyYAML` (dev).
- **CLI errors**: domain errors (`ConfigError`, `SyncError`) subclass a
      `CLIError` base; the top-level entry point catches `CLIError`, prints to
      stderr, exits 2 — subcommands raise instead of print-and-return.
- **go-task** `Taskfile.yml` only coordinates: each cmd is one command (usually `uv run ...`), no shell code.
- Minimize bash scripts: any non-trivial logic goes in Python using plumbum.
- Verify with `task check` before handing off.
