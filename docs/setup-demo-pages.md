# Setup demo pages in Confluence

Use this before recording the video or running the scripts for the first time.

## 1. Create a space (or use existing)

- Personal space: `https://YOUR-SITE.atlassian.net/wiki/spaces/viewspaces.action`
- Note the **space key** (e.g. `~712020...` for personal, or `DEMO` for team space)

## 2. Create two pages

In your space, create:

| Title | Suggested content |
|-------|-------------------|
| **Demo — Getting Started** | Copy from `docs/getting-started.md` (body only, skip HTML comments) |
| **Demo — Cheat Sheet** | Copy from `docs/cheat-sheet.md` |

You can paste markdown — Confluence will convert most of it.

## 3. Get page IDs

```bash
cp .env.example .env
# fill credentials

python3 scripts/confluence/list_pages.py
```

Copy the IDs for your two demo pages.

## 4. Update the map

Edit `docs/confluence-map.json`:

```json
{
  "base_url": "https://YOUR-SITE.atlassian.net/wiki",
  "space_key": "YOUR_SPACE_KEY",
  "pages": [
    {
      "page_id": "REAL_ID_HERE",
      "title": "Demo — Getting Started",
      "local_path": "docs/getting-started.md"
    },
    {
      "page_id": "REAL_ID_HERE",
      "title": "Demo — Cheat Sheet",
      "local_path": "docs/cheat-sheet.md"
    }
  ]
}
```

## 5. First pull

```bash
python3 scripts/confluence/pull_from_confluence.py
git diff docs/
```

Local files should now have real version numbers in the metadata header.

## 6. Test push (optional)

Edit `docs/cheat-sheet.md` locally, then:

```bash
python3 scripts/confluence/push_to_confluence.py --dry-run docs/cheat-sheet.md
python3 scripts/confluence/push_to_confluence.py docs/cheat-sheet.md
```

Check the page in Confluence — version should increment.

## Video tip

For recording: have Confluence open in browser side-by-side with Cursor. Show pull overwriting local file, then push updating Confluence live.
