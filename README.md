# Confluence ↔ Local sync + Atlassian MCP

Demo repo for a YouTube tutorial: sync selected Confluence pages with local markdown in git, plus Atlassian MCP in Cursor.

## Architecture

```
Confluence Cloud  ←→  docs/*.md (git)     via scripts (API token)
                 ←→  Cursor agent          via MCP (OAuth)
```

**Policy:**

- **Local `docs/`** = source of truth for git
- **`docs/confluence-map.json`** = only pages you want to sync
- **Pull** (Confluence → local): on request
- **Push** (local → Confluence): **only when you explicitly ask**

## Quick start

```bash
cd /var/www/youtube/atlassian-mcp

cp .env.example .env
# fill CONFLUENCE_BASE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN

# Edit docs/confluence-map.json — set base_url, space_key, page IDs

python3 scripts/confluence/list_pages.py      # find page IDs
python3 scripts/confluence/pull_from_confluence.py
```

## MCP in Cursor

1. Open this folder in Cursor (`.cursor/mcp.json` is already configured)
2. **Settings → MCP** → enable `atlassian`
3. Browser OAuth → log in to Atlassian → Allow
4. In chat: *"Search Confluence for Demo Getting Started"*

See [`docs/setup-mcp.md`](docs/setup-mcp.md).

## Scripts

| Script | Purpose |
|--------|---------|
| `list_pages.py` | List all pages in mapped space (get IDs) |
| `pull_from_confluence.py` | Confluence → local `.md` |
| `push_to_confluence.py` | Local `.md` → Confluence |
| `dump_raw.py` | Debug: raw XHTML for a page |

## Docs

| File | Content |
|------|---------|
| [`docs/setup-mcp.md`](docs/setup-mcp.md) | MCP OAuth setup |
| [`docs/workflow.md`](docs/workflow.md) | Pull/push policy, first sync |
| [`docs/setup-demo-pages.md`](docs/setup-demo-pages.md) | Create demo pages in Confluence |
| [`video/SCRIPT.md`](video/SCRIPT.md) | YouTube recording script (RU) |

## Requirements

- Python 3.10+ (stdlib only — no pip install)
- Node.js + npx (for MCP proxy)
- Confluence Cloud account + API token
