---
name: inco-sync-ops
description: Keep ECA's Inco provider model list in sync with Inco's live catalog using gmarceau/inco-sync — diagnose 404 model_not_found chat failures, check/fix the ECA config.json providers.inco.models map, ping models, inspect prices. Use when an ECA chat or subagent suddenly fails with a model error, or when preparing for Inco catalog changes.
---

# inco-sync — ECA Inco model ops (runbook)

Repo: <https://github.com/gmarceau/inco-sync> (GPL-3.0; uv, go-task,
pytest + mypy --strict). Uses the local clone under `~/code/inco-sync` for
development; `uv run inco-sync …` from a `uv sync`ed checkout, or point
`--config` at its config files.

## When a chat/subagent dies with a model error

1. Symptom: `The model 'X' does not exist or your key has no access to it`
   (HTTP 404 `model_not_found`) in an ECA chat or subagent chat. Inco
   restructures its catalog periodically — models renamed/removed (the
   2026-11 change added explicit `:fast` / `:batch` / `:standard` suffixes and
   killed `glm-5.3:fast`), and ECA's pinned list then points at dead ids.
2. ``uv run inco-sync check`` — diffs configured models against the live
   `GET /v1/models`: names the dead entries, catalog additions/removals and
   price changes since the previous run (state in
   `~/.cache/inco-sync/catalog.json`). Exits `1` when configured models are
   dead. Works without a key (public catalog).
3. ``uv run inco-sync fix`` — reconciles: removes dead entries, adds
   unconfigured catalog models (plain `{"modelName": …}`), keeps surviving
   entries' position and hand-tuned settings (`variants` etc.). Writes a
   timestamped `config.json.bak-*` next to the config first; `--dry-run`
   shows the plan. (Unlike agent-skills-cli, this tool's `fix --dry-run` is a
   genuine dry run.)
4. Sanity: ``uv run inco-sync ping`` — one minimal completion per configured
   model; distinguishes *model gone* (404) from *key has no access*.
   ``uv run inco-sync catalog`` — live ids, mode, context, prices.
5. ECA **hot-reloads** model entries — no restart; new chats use them
   immediately.

## Judgement calls

- When a `:fast` tier disappears, prefer a `reasoning_effort` **variant** on
  the standard model (see the `glm-5.3` `variants` in ECA's config) over
  dropping speed entirely.
- API key resolution: ECA config provider `key` (`${file:…}`, `${env:…}`, or
  plain) — never printed. `pip install uv add git+…` for library use.
- Config layering: `config/default.yml` + gitignored `config/local.yml`
  (per-key replace, ChainMap) + CLI flags on top; a frozen pydantic model
  (`extra="forbid"`) validates the merge — typos fail at load, e.g. debug
  proxy `base_url: http://127.0.0.1:8788`.
- Dev gates: `task check` (pytest + mypy --strict).
