#!/usr/bin/env python3
"""Dump raw Confluence storage XHTML for a page (debugging)."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env"
MAP_FILE = ROOT / "docs/confluence-map.json"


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


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: dump_raw.py <page_id>", file=sys.stderr)
        sys.exit(1)
    page_id = sys.argv[1]
    env = load_env()
    email = env.get("CONFLUENCE_EMAIL", "")
    token = env.get("CONFLUENCE_API_TOKEN", "")
    if not email or not token:
        print("Missing CONFLUENCE_EMAIL or CONFLUENCE_API_TOKEN in .env", file=sys.stderr)
        sys.exit(1)
    cfg = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    base_url = env.get("CONFLUENCE_BASE_URL") or cfg.get("base_url", "")
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    url = f"{base_url.rstrip('/')}/rest/api/content/{page_id}?expand=body.storage,version"
    req = Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
    except (HTTPError, URLError) as e:
        print(f"FAIL: {e}", file=sys.stderr)
        sys.exit(1)
    print(data.get("body", {}).get("storage", {}).get("value", ""))


if __name__ == "__main__":
    main()
