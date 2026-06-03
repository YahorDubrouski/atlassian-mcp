<!-- confluence-page-id: 0000001 -->
<!-- confluence-title: Demo — Cheat Sheet -->
<!-- pulled-from-confluence: version 1 -->

# Cheat Sheet

## Commands

| Action | Command |
|--------|---------|
| List pages in space | `python3 scripts/confluence/list_pages.py` |
| Pull all mapped pages | `python3 scripts/confluence/pull_from_confluence.py` |
| Push one file | `python3 scripts/confluence/push_to_confluence.py docs/getting-started.md` |
| Push all mapped | `python3 scripts/confluence/push_to_confluence.py --all` |
| Dry-run push | `python3 scripts/confluence/push_to_confluence.py --dry-run docs/cheat-sheet.md` |

## Cursor prompts

**Pull:**

> Pull all pages from `docs/confluence-map.json` from Confluence into local `docs/`. Overwrite local files.

**Push (explicit only):**

> Push `docs/getting-started.md` to Confluence.

## Policy

| Direction | When |
|-----------|------|
| Pull | On request, or after someone edited in Confluence |
| Push | **Only** when you explicitly ask — never automatic |

## Files

| File | Purpose |
|------|---------|
| `docs/confluence-map.json` | Page ID ↔ local path mapping |
| `.cursor/mcp.json` | Atlassian MCP OAuth config |
| `.env` | API token for scripts (not committed) |
