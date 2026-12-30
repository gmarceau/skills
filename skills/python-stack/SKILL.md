---
name: python-stack
description: The user's usual Python project stack and conventions (uv, pytest, mypy --strict, pydantic, misty-config, plumbum, pydash, triefocals, go-task). Use when creating, scaffolding or editing a Python project or tool
---

# Usual Python stack

- **uv** project, `src/` layout, `uv_build` backend, Python ≥ 3.12, `uv.lock` committed.
- **pytest** in `tests/`; `addopts = "-p no:cacheprovider"`.
  run them with rstest, in parallel where possible
- **mypy --strict** on `src` and `tests`; ship `py.typed`.
- **plumbum**: paths are `local.path` / `LocalPath`; run commands with `local["cmd"]`; CLIs with `plumbum.cli`.
  In tests, wrap pytest's `tmp_path` so they use plumbum paths too: define a `tmp` fixture
  in `tests/conftest.py` that returns `local.path(str(tmp_path))`.
- **pydash** imported as `py_` (`merge`, `group_by`, `flatten`, ...).
- **functional style** (gentle suggestion): when appropriate, data can be frozen
      dataclasses or frozen pydantic models, collections can be `tuple` /
      `frozenset` / `Mapping`, with updates via `replace` (`dataclasses.replace`
      / `copy.replace`). Using `immutables.Map` (persistent HAMT, typed) is a house
      style, which are used via
      [triefocals](https://github.com/gmarceau/triefocals) (typed pydash-style lenses).
- **pydantic** v2 parses payloads; raise a domain error on `ValidationError`; enable the `pydantic.mypy` plugin.
- **config layering**: [misty-config](https://github.com/gmarceau/misty-config-py)
      — its README documents the pattern and usage.
- **CLI errors**: domain errors (`SyncError`, …) subclass a `CLIError` base;
      the top-level entry point catches `CLIError` and also
      `misty_config.ConfigError`, prints to stderr, exits 2 — subcommands
      raise instead of print-and-return.
- **go-task** `Taskfile.yml` only coordinates: each cmd is one command (usually `uv run ...`), no shell code.
- Minimize bash scripts: any non-trivial logic goes in Python using plumbum.
- Verify with `task check` before handing off.
