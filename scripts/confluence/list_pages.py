#!/usr/bin/env python3
"""
List all pages in the Confluence space from docs/confluence-map.json.

Usage:
  python3 scripts/confluence/list_pages.py
  python3 scripts/confluence/list_pages.py --json   # machine-readable
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
MAP_FILE = ROOT / "docs/confluence-map.json"
ENV_FILE = ROOT / ".env"


def load_env() -> dict[str, str]:
    out: dict[str, str] = {}
    if not ENV_FILE.exists():
        return out
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def api_get(url: str, email: str, token: str) -> dict:
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    req = Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    with urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def list_space_pages(base_url: str, space_key: str, email: str, token: str) -> list[dict]:
    pages: list[dict] = []
    start = 0
    limit = 50
    while True:
        url = (
            f"{base_url.rstrip('/')}/rest/api/content"
            f"?spaceKey={space_key}&type=page&limit={limit}&start={start}"
            f"&expand=ancestors,version"
        )
        data = api_get(url, email, token)
        batch = data.get("results", [])
        if not batch:
            break
        for p in batch:
            ancestors = p.get("ancestors", [])
            parent_id = ancestors[-1]["id"] if ancestors else ""
            parent_title = ancestors[-1].get("title", "") if ancestors else ""
            pages.append(
                {
                    "id": p["id"],
                    "title": p.get("title", ""),
                    "parent_id": parent_id,
                    "parent_title": parent_title,
                    "version": p.get("version", {}).get("number"),
                    "webui": p.get("_links", {}).get("webui", ""),
                }
            )
        if data.get("_links", {}).get("next"):
            start += limit
        else:
            break
    return pages


def main() -> None:
    parser = argparse.ArgumentParser(description="List Confluence pages in mapped space")
    parser.add_argument("--json", action="store_true", help="Output JSON array")
    args = parser.parse_args()

    env = load_env()
    email = env.get("CONFLUENCE_EMAIL", "")
    token = env.get("CONFLUENCE_API_TOKEN", "")
    cfg = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    base_url = env.get("CONFLUENCE_BASE_URL") or cfg.get("base_url", "")
    space_key = cfg.get("space_key", "")

    if not email or not token:
        print("Missing CONFLUENCE_EMAIL or CONFLUENCE_API_TOKEN in .env", file=sys.stderr)
        sys.exit(1)
    if not space_key:
        print("Missing space_key in docs/confluence-map.json", file=sys.stderr)
        sys.exit(1)

    try:
        pages = list_space_pages(base_url, space_key, email, token)
    except HTTPError as e:
        body = e.read().decode() if e.fp else ""
        print(f"HTTP {e.code}: {e.reason}\n{body}", file=sys.stderr)
        sys.exit(1)
    except URLError as e:
        print(f"Network error: {e}", file=sys.stderr)
        sys.exit(1)

    pages.sort(key=lambda x: (x.get("parent_title") or "", x.get("title") or ""))

    if args.json:
        print(json.dumps(pages, indent=2, ensure_ascii=False))
        return

    print(f"Space: {space_key}")
    print(f"Base:  {base_url}")
    print(f"Pages: {len(pages)}\n")
    print(f"{'ID':<12} {'Ver':<5} {'Parent':<30} Title")
    print("-" * 90)
    for p in pages:
        parent = (p.get("parent_title") or "(root)")[:28]
        title = (p.get("title") or "")[:50]
        print(f"{p['id']:<12} {str(p.get('version', '')):<5} {parent:<30} {title}")
    print("\nWeb links (copy into browser):")
    for p in pages:
        path = p.get("webui") or ""
        if path:
            print(f"  {p['id']}: {base_url.rstrip('/')}{path}")


if __name__ == "__main__":
    main()
