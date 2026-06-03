# Confluence ↔ Local workflow

## What lives where

| Content | Git (`docs/`) | Confluence mirror |
|---------|---------------|-------------------|
| Mapped pages in `confluence-map.json` | Yes — source of truth | Yes |
| Unmapped files (e.g. `sample-page.md`) | Yes | No |
| `.env`, secrets | Never commit | Never sync |

## Page map

Edit `docs/confluence-map.json`:

```json
{
  "base_url": "https://YOUR-SITE.atlassian.net/wiki",
  "space_key": "YOUR_SPACE_KEY",
  "pages": [
    {
      "page_id": "1234567",
      "title": "My Page",
      "local_path": "docs/my-page.md"
    }
  ]
}
```

Run `list_pages.py` to discover page IDs:

```bash
python3 scripts/confluence/list_pages.py
```

## First-time sync checklist

- [ ] Create API token → copy to `.env`
- [ ] Set `base_url` and `space_key` in map
- [ ] Create demo pages in Confluence (see `setup-demo-pages.md`)
- [ ] Fill real `page_id` values in map
- [ ] Run `pull_from_confluence.py` OR ask agent to pull via MCP
- [ ] Review diffs — Confluence content overwrites local mapped files
- [ ] Enable MCP OAuth in Cursor (see `setup-mcp.md`)
- [ ] Commit synced `docs/*.md` to git

## Daily workflow

### Someone edited in Confluence

```bash
python3 scripts/confluence/pull_from_confluence.py
git diff docs/
```

Or ask in Cursor:

> Pull all mapped pages from Confluence.

### You edited locally, want Confluence updated

**Only when you decide to push:**

```bash
python3 scripts/confluence/push_to_confluence.py --dry-run docs/getting-started.md
python3 scripts/confluence/push_to_confluence.py docs/getting-started.md
```

Or in Cursor:

> Push `docs/getting-started.md` to Confluence.

### New page to sync

1. Create page in Confluence
2. `list_pages.py` → copy page ID
3. Add entry to `confluence-map.json`
4. Pull once to create local file with metadata header

## Conflict policy

- **Pull:** Confluence wins — overwrites local mapped files
- **Push:** Local wins — updates Confluence (increments version)
- **Git:** Always commit after pull; never auto-push to Confluence

## Metadata headers

Pulled files include HTML comments (stripped on push):

```markdown
<!-- confluence-page-id: 1234567 -->
<!-- confluence-title: My Page -->
<!-- pulled-from-confluence: version 3 -->
```

Push script refuses if local `page-id` comment doesn't match the map.
