# Sample page (local only)

This file is **not** in `confluence-map.json`. It stays local — useful for drafts, notes, or content you never mirror to Confluence.

## When to keep a page local

- Work-in-progress drafts
- Secrets or credentials (never sync these)
- Repo-specific config that teammates don't need in Confluence

## When to add to the map

Edit `docs/confluence-map.json` when a page should sync both ways:

```json
{
  "page_id": "1234567",
  "title": "My Page Title",
  "local_path": "docs/my-page.md"
}
```

Run `python3 scripts/confluence/list_pages.py` to find page IDs in your space.
