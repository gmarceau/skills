---
name: eca-config
description: Addendum to ECA's built-in eca-manage skill — authenticate MCP servers that require OAuth (status "requires-auth", e.g. kagi) via M-x eca-mcp-details then login, where ECA's config files live, and the web-search policy (use the Kagi MCP; do not search by driving Playwright or another automation browser). Use when an ECA MCP server shows "Needs auth" or 0 tools, an MCP tool is missing from the model's tool list, or web search is needed and the browser is not the right tool. To change ECA's config, load eca-manage first, then this for the extra notes.
---

# eca-config — addendum to `eca-manage`

`eca-manage` is built into ECA: it covers how to change ECA (config, models,
skills, rules, hooks, modules…) and links to the docs. Load it first for any
such change. This skill only adds local notes to it; where the two disagree,
follow `eca-manage` and ECA's docs.

## MCP servers that require OAuth

- Symptom: an MCP server shows status `requires-auth` ("Needs auth") in ECA's
  MCP details, with **Tools: 0** — the model has no `<server>__*` tools to
  call, and calls it tries to make are not available. These are remote servers
  configured with a `url` and OAuth (`clientId`, e.g. the `kagi` server at
  `https://mcp.kagi.com/mcp`).
- **Auth flow: `M-x eca-mcp-details`, then `login` on the server's row.**
  (In some ECA versions the same action is labelled `connect`.) This opens the
  OAuth browser flow; once it completes the server turns `running`, its tools
  are registered, and **existing chats pick them up without restart** — the
  model can call them right away, no new chat needed.
- A server configured with an `Authorization` header skips OAuth entirely
  (header auth wins).
- Config keys for these servers live under `mcpServers` in ECA's config: `url`,
  `clientId`, `clientSecret`, `oauthPort`, `scopes`, `clientName`,
  `authScope` (token sharing: `global` default, `workspace`, or a named
  bucket). Schema: <https://eca.dev/config.json>.

## Web search — use the Kagi MCP, not a puppet browser

- For web searches and page reads, use the Kagi MCP tools
  (`kagi__kagi_search_fetch`, `kagi__kagi_extract`). Fast, structured results,
  and it reads pages server-side.
- **Do not attempt web search by driving a browser** (Playwright MCP or any
  other automation browser). It is slow, burns turns on snapshots, and search
  engines / model sites block it with bot walls (Cloudflare "Just a moment…").
  Keep browser automation for what it is for: inspecting and interacting with
  live pages (UI checks, JS-driven apps), not for searching.
- If a search must fall back to a browser anyway (e.g. Kagi down), say so and
  expect bot walls.

## Where config lives

- Global: `~/.config/eca/config.json`; per project: `.eca/config.json`.
- Docs pages: <https://eca.dev/config/<page>>; the same pages as Markdown at
  <https://raw.githubusercontent.com/editor-code-assistant/eca/master/docs/config/<page>.md>.
- After a config change, reload happens on the fly for modules; for other
  changes a new chat usually suffices. `M-x eca-doctor` / the `/doctor`
  command surfaces unknown keys.
