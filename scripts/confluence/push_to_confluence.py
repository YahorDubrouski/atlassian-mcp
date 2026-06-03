#!/usr/bin/env python3
"""
Push local markdown → Confluence pages mapped in docs/confluence-map.json.

Workflow:
  1. Reads local .md (strips <!-- confluence-* --> metadata header).
  2. Converts markdown → Confluence storage XHTML (subset).
  3. PUT /rest/api/content/{id} with version+1 to update the page.

Usage:
  python3 scripts/confluence/push_to_confluence.py --dry-run docs/getting-started.md
  python3 scripts/confluence/push_to_confluence.py docs/getting-started.md docs/cheat-sheet.md
  python3 scripts/confluence/push_to_confluence.py --all
  python3 scripts/confluence/push_to_confluence.py --message "update cheat sheet" docs/cheat-sheet.md

Safety:
  --dry-run prints the XHTML payload without calling the API.
  Refuses to push if local page-id metadata mismatches the map.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
MAP_FILE = ROOT / "docs/confluence-map.json"
ENV_FILE = ROOT / ".env"

META_RE = re.compile(
    r"^<!--\s*(?:confluence-[^>]+|pulled-from-confluence:[^>]+)-->\s*$",
    re.MULTILINE,
)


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


# ---- Markdown → Confluence storage XHTML ---------------------------------

def md_inline(text: str) -> str:
    """Render inline markdown (bold/italic/code/link) to safe XHTML."""
    placeholders: list[str] = []

    def hold(s: str) -> str:
        placeholders.append(s)
        return f"\x00P{len(placeholders) - 1}\x00"

    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: hold(f'<a href="{html.escape(m.group(2), quote=True)}">{html.escape(m.group(1))}</a>'),
        text,
    )
    text = re.sub(r"`([^`]+)`", lambda m: hold(f"<code>{html.escape(m.group(1))}</code>"), text)
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", escaped)

    def restore(match: re.Match) -> str:
        return placeholders[int(match.group(1))]

    return re.sub(r"\x00P(\d+)\x00", restore, escaped)


def render_table(lines: list[str]) -> str:
    rows = []
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append(cells)
    if len(rows) < 2:
        return ""
    sep = rows[1]
    if not all(re.fullmatch(r":?-+:?", c) for c in sep):
        body_rows = rows
        header = None
    else:
        header = rows[0]
        body_rows = rows[2:]
    parts = ["<table><tbody>"]
    if header:
        parts.append("<tr>")
        for c in header:
            parts.append(f"<th><p>{md_inline(c)}</p></th>")
        parts.append("</tr>")
    for r in body_rows:
        parts.append("<tr>")
        for c in r:
            parts.append(f"<td><p>{md_inline(c)}</p></td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def md_to_storage_xhtml(md: str) -> str:
    md = META_RE.sub("", md).strip()
    lines = md.split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)

    def flush_paragraph(buf: list[str]) -> None:
        if not buf:
            return
        text = " ".join(s.strip() for s in buf if s.strip())
        if text:
            out.append(f"<p>{md_inline(text)}</p>")
        buf.clear()

    para: list[str] = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_paragraph(para)
            lang = stripped[3:].strip()
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            code = "\n".join(code_lines)
            macro = (
                '<ac:structured-macro ac:name="code" ac:schema-version="1">'
                '<ac:parameter ac:name="breakoutMode">wide</ac:parameter>'
                '<ac:parameter ac:name="breakoutWidth">760</ac:parameter>'
            )
            if lang:
                macro += f'<ac:parameter ac:name="language">{html.escape(lang)}</ac:parameter>'
            macro += f"<ac:plain-text-body><![CDATA[{code}]]></ac:plain-text-body></ac:structured-macro>"
            out.append(macro)
            i += 1
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            flush_paragraph(para)
            level = len(m.group(1))
            out.append(f"<h{level}>{md_inline(m.group(2).strip())}</h{level}>")
            i += 1
            continue

        if stripped == "---":
            flush_paragraph(para)
            out.append("<hr/>")
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1].strip()):
            flush_paragraph(para)
            tbl = []
            while i < n and lines[i].strip().startswith("|"):
                tbl.append(lines[i])
                i += 1
            out.append(render_table(tbl))
            continue

        if re.match(r"^\s*[-*]\s+", line):
            flush_paragraph(para)
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                item = re.sub(r"^\s*[-*]\s+", "", lines[i])
                items.append(item)
                i += 1
            out.append("<ul>" + "".join(f"<li><p>{md_inline(x)}</p></li>" for x in items) + "</ul>")
            continue

        if re.match(r"^\s*\d+\.\s+", line):
            flush_paragraph(para)
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                items.append(item)
                i += 1
            out.append("<ol>" + "".join(f"<li><p>{md_inline(x)}</p></li>" for x in items) + "</ol>")
            continue

        if stripped.startswith(">"):
            flush_paragraph(para)
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            text = " ".join(s for s in quote_lines if s)
            out.append(f"<blockquote><p>{md_inline(text)}</p></blockquote>")
            continue

        if stripped == "":
            flush_paragraph(para)
            i += 1
            continue

        para.append(line)
        i += 1

    flush_paragraph(para)
    return "".join(out)


# ---- Confluence API ------------------------------------------------------

def http(url: str, email: str, token: str, method: str = "GET", body: dict | None = None) -> dict:
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, method=method)
    req.add_header("Authorization", f"Basic {auth}")
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def get_current(base_url: str, page_id: str, email: str, token: str) -> dict:
    url = f"{base_url.rstrip('/')}/rest/api/content/{page_id}?expand=version,space"
    return http(url, email, token)


def update_page(
    base_url: str,
    page_id: str,
    title: str,
    new_version: int,
    xhtml: str,
    email: str,
    token: str,
    message: str | None,
) -> dict:
    url = f"{base_url.rstrip('/')}/rest/api/content/{page_id}"
    payload: dict = {
        "id": page_id,
        "type": "page",
        "title": title,
        "version": {"number": new_version},
        "body": {"storage": {"value": xhtml, "representation": "storage"}},
    }
    if message:
        payload["version"]["message"] = message
    return http(url, email, token, method="PUT", body=payload)


# ---- CLI -----------------------------------------------------------------

def find_mapping(cfg: dict, local_rel: str) -> dict | None:
    for p in cfg.get("pages", []):
        if Path(p["local_path"]).as_posix() == local_rel:
            return p
    return None


def extract_local_page_id(md: str) -> str | None:
    m = re.search(r"<!--\s*confluence-page-id:\s*(\d+)\s*-->", md)
    return m.group(1) if m else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Push local markdown → Confluence")
    parser.add_argument("paths", nargs="*", help="Markdown files to push (relative to repo root)")
    parser.add_argument("--all", action="store_true", help="Push every page in confluence-map.json")
    parser.add_argument("--dry-run", action="store_true", help="Print XHTML payload, do not call API")
    parser.add_argument("--message", default=None, help="Version comment in Confluence")
    args = parser.parse_args()

    cfg = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    env = load_env()
    base_url = env.get("CONFLUENCE_BASE_URL") or cfg.get("base_url", "")
    email = env.get("CONFLUENCE_EMAIL", "")
    token = env.get("CONFLUENCE_API_TOKEN", "")

    if args.all:
        targets = [p["local_path"] for p in cfg.get("pages", [])]
    elif args.paths:
        targets = []
        for raw in args.paths:
            p = Path(raw)
            if p.is_absolute():
                p = p.resolve().relative_to(ROOT)
            targets.append(p.as_posix())
    else:
        parser.error("Pass file paths or --all")

    if not args.dry_run and (not email or not token):
        print("Missing CONFLUENCE_EMAIL or CONFLUENCE_API_TOKEN in .env", file=sys.stderr)
        sys.exit(1)

    failures = 0
    for rel in targets:
        page = find_mapping(cfg, rel)
        if not page:
            print(f"SKIP {rel} — not in confluence-map.json", file=sys.stderr)
            failures += 1
            continue
        local_path = ROOT / rel
        if not local_path.exists():
            print(f"SKIP {rel} — file missing", file=sys.stderr)
            failures += 1
            continue
        md = local_path.read_text(encoding="utf-8")
        local_pid = extract_local_page_id(md)
        if local_pid and local_pid != str(page["page_id"]):
            print(
                f"REFUSE {rel} — local page-id {local_pid} != map {page['page_id']}",
                file=sys.stderr,
            )
            failures += 1
            continue
        xhtml = md_to_storage_xhtml(md)

        if args.dry_run:
            print(f"\n=== {rel}  →  {page['title']} (id {page['page_id']}) ===")
            print(xhtml)
            continue

        try:
            current = get_current(base_url, str(page["page_id"]), email, token)
            cur_version = current.get("version", {}).get("number", 0)
            cur_title = current.get("title") or page["title"]
            new_version = cur_version + 1
            update_page(
                base_url,
                str(page["page_id"]),
                cur_title,
                new_version,
                xhtml,
                email,
                token,
                args.message,
            )
            print(f"OK  {rel} → {cur_title} (id {page['page_id']}, v{cur_version} → v{new_version})")
        except HTTPError as e:
            body = e.read().decode("utf-8", errors="replace") if e.fp else ""
            print(f"FAIL {rel}: HTTP {e.code} {e.reason}\n{body}", file=sys.stderr)
            failures += 1
        except URLError as e:
            print(f"FAIL {rel}: {e}", file=sys.stderr)
            failures += 1

    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
