<!-- confluence-page-id: 393217 -->
<!-- confluence-title: Getting Started — Confluence ↔ Local sync -->
<!-- pulled-from-confluence: version 1 -->

# Getting Started — Confluence ↔ Local sync

This page is a **demo** for the YouTube tutorial. After setup, run `pull_from_confluence.py` to overwrite this file with content from your Confluence space.

## The idea

1. **Local markdown** lives in `docs/` — git is source of truth.
2. **`docs/confluence-map.json`** lists only the pages you want to sync.
3. **Pull** (Confluence → local): on request, via script or MCP agent.
4. **Push** (local → Confluence): only when you explicitly ask.

## Quick start

```bash
cp .env.example .env
# fill CONFLUENCE_EMAIL + CONFLUENCE_API_TOKEN

python3 scripts/confluence/list_pages.py
python3 scripts/confluence/pull_from_confluence.py
```

## MCP in Cursor

Enable the `atlassian` server in **Settings → MCP**, complete OAuth, then ask in chat:

> Pull all pages from `docs/confluence-map.json` into local `docs/`.

See `docs/setup-mcp.md` for details.

This sentence was added locally to demonstrate a local → Confluence push.
