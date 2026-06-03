# AGENTS.md — Cursor rules for this repo

## Source of truth

1. **`docs/*.md`** — canonical for git (markdown in repo).
2. **`docs/confluence-map.json`** — which Confluence pages sync with which local files.
3. Confluence is a **mirror** for non-technical collaborators — not the git source.

## Sync policy

| Direction | When |
|-----------|------|
| Pull (Confluence → local) | On user request, or after someone edited in Confluence |
| Push (local → Confluence) | **Only when user explicitly asks** — never automatic |

## Updating docs

When user asks to pull or push:

1. **Pull via script:** `python3 scripts/confluence/pull_from_confluence.py`
2. **Push via script:** `python3 scripts/confluence/push_to_confluence.py <file>` or `--all`
3. **Pull/push via MCP:** use Atlassian MCP tools after OAuth is configured

After pull, remind user to review diffs — Confluence overwrites local mapped files.

## Do NOT

- Push to Confluence without explicit user request
- Add pages to `confluence-map.json` without user approval
- Commit `.env` (contains API token)
- Sync secrets, credentials, or `.env` content to Confluence

## Paths

- Map: `docs/confluence-map.json`
- Scripts: `scripts/confluence/`
- MCP config: `.cursor/mcp.json`
- Setup guide: `docs/setup-mcp.md`
- Workflow: `docs/workflow.md`

## Slug / local files

Each mapped page has a stable `local_path` under `docs/`. Files not in the map stay local only (e.g. `docs/sample-page.md`).

## Confluence sync

- **Pull (Confluence → local):** when user asks or after Confluence edits — see `docs/workflow.md`.
- **Push (local → Confluence):** **only when user explicitly requests it.** Never auto-push on save.
