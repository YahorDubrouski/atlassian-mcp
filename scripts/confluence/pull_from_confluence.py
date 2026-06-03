#!/usr/bin/env python3
"""
Pull Confluence pages → local markdown (Confluence wins on conflict).

Reads docs/confluence-map.json and .env for API credentials.
Does not push. Safe to run repeatedly.

Usage:
  cp .env.example .env   # fill CONFLUENCE_EMAIL + CONFLUENCE_API_TOKEN
  python3 scripts/confluence/pull_from_confluence.py
  python3 scripts/confluence/pull_from_confluence.py --raw   # also save *.raw.xml next to .md
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from html.parser import HTMLParser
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


# ---- Confluence storage XHTML → Markdown ----------------------------------

CODE_MACRO_RE = re.compile(
    r"<ac:structured-macro[^>]*ac:name=\"code\"[^>]*>"
    r"(?P<inner>.*?)"
    r"</ac:structured-macro>",
    re.DOTALL,
)
PLAIN_BODY_RE = re.compile(
    r"<ac:plain-text-body><!\[CDATA\[(?P<body>.*?)\]\]></ac:plain-text-body>",
    re.DOTALL,
)
LANG_RE = re.compile(
    r"<ac:parameter\s+ac:name=\"language\">(?P<lang>[^<]+)</ac:parameter>",
)


def extract_code_blocks(xhtml: str) -> tuple[str, list[tuple[str, str]]]:
    """Replace each <ac:structured-macro name=code> with a placeholder.

    Returns (xhtml_with_placeholders, [(lang, code_text), ...]).
    """
    blocks: list[tuple[str, str]] = []

    def repl(match: re.Match) -> str:
        inner = match.group("inner")
        body_match = PLAIN_BODY_RE.search(inner)
        body = body_match.group("body") if body_match else ""
        lang_match = LANG_RE.search(inner)
        lang = lang_match.group("lang") if lang_match else ""
        idx = len(blocks)
        blocks.append((lang, body))
        return f"\x00CODEBLOCK{idx}\x00"

    return CODE_MACRO_RE.sub(repl, xhtml), blocks


def strip_ac_namespace(xhtml: str) -> str:
    """Drop unsupported Confluence/AC tags & attributes the parser shouldn't see.

    Keeps the *content* between tags so text isn't lost. Removes self-closing
    layout markers entirely.
    """
    s = xhtml
    s = re.sub(r"<ac:structured-macro[^>]*/>", "", s, flags=re.DOTALL)
    s = re.sub(r"<ac:[^/][^>]*>", "", s, flags=re.DOTALL)
    s = re.sub(r"</ac:[^>]+>", "", s, flags=re.DOTALL)
    s = re.sub(r"<ri:[^/][^>]*/?>", "", s, flags=re.DOTALL)
    s = re.sub(r"</ri:[^>]+>", "", s, flags=re.DOTALL)
    s = re.sub(r"\s(ac|ri|data-[a-z-]+|local-id):[^=]+=\"[^\"]*\"", "", s)
    return s


class ConfluenceToMd(HTMLParser):
    """Render a (cleaned) Confluence storage HTML fragment to Markdown."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.list_stack: list[dict] = []  # {"type": "ul"|"ol", "index": int}
        self.in_table = False
        self.table_rows: list[list[str]] = []
        self.table_is_header_row: list[bool] = []
        self.current_row: list[str] | None = None
        self.current_cell: list[str] | None = None
        self.current_cell_is_header = False
        self.in_pre = 0
        self.in_blockquote = 0
        self.link_stack: list[str] = []
        self.link_text_stack: list[list[str]] = []

    def write(self, s: str) -> None:
        if self.current_cell is not None:
            self.current_cell.append(s)
        elif self.link_text_stack:
            self.link_text_stack[-1].append(s)
        else:
            self.out.append(s)

    def newline(self, n: int = 1) -> None:
        self.write("\n" * n)

    # ------------------------------------------------------------------ tags
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in ("p", "div"):
            if not self.in_table and not self.list_stack:
                self.newline(2)
            elif self.list_stack and self.current_cell is None:
                pass
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.newline(2)
            self.write("#" * int(tag[1]) + " ")
        elif tag == "strong" or tag == "b":
            self.write("**")
        elif tag == "em" or tag == "i":
            self.write("*")
        elif tag == "code":
            if not self.in_pre:
                self.write("`")
        elif tag == "br":
            self.newline(1)
        elif tag == "hr":
            self.newline(2)
            self.write("---")
            self.newline(2)
        elif tag == "ul":
            self.list_stack.append({"type": "ul", "index": 0})
        elif tag == "ol":
            self.list_stack.append({"type": "ol", "index": 0})
        elif tag == "li":
            if not self.list_stack:
                return
            depth = max(0, len(self.list_stack) - 1)
            indent = "  " * depth
            top = self.list_stack[-1]
            self.newline(1)
            if top["type"] == "ol":
                top["index"] += 1
                self.write(f"{indent}{top['index']}. ")
            else:
                self.write(f"{indent}- ")
        elif tag == "blockquote":
            self.in_blockquote += 1
            self.newline(2)
            self.write("> ")
        elif tag == "a":
            href = ""
            for k, v in attrs:
                if k.lower() == "href" and v:
                    href = v
                    break
            self.link_stack.append(href)
            self.link_text_stack.append([])
        elif tag == "table":
            self.in_table = True
            self.table_rows = []
            self.table_is_header_row = []
        elif tag == "tr":
            if self.in_table:
                self.current_row = []
                self.table_is_header_row.append(False)
        elif tag in ("td", "th"):
            if self.in_table:
                self.current_cell = []
                self.current_cell_is_header = tag == "th"
                if tag == "th" and self.table_is_header_row:
                    self.table_is_header_row[-1] = True
        elif tag == "pre":
            self.in_pre += 1
            self.newline(2)
            self.write("```")
            self.newline(1)
        # Other tags: ignored (keep text)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("p", "div"):
            if not self.in_table and not self.list_stack:
                self.newline(2)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.newline(2)
        elif tag == "strong" or tag == "b":
            self.write("**")
        elif tag == "em" or tag == "i":
            self.write("*")
        elif tag == "code":
            if not self.in_pre:
                self.write("`")
        elif tag in ("ul", "ol"):
            if self.list_stack:
                self.list_stack.pop()
            if not self.list_stack:
                self.newline(2)
        elif tag == "li":
            pass
        elif tag == "blockquote":
            self.in_blockquote = max(0, self.in_blockquote - 1)
            self.newline(2)
        elif tag == "a":
            if not self.link_stack:
                return
            href = self.link_stack.pop()
            text_parts = self.link_text_stack.pop()
            text = "".join(text_parts).strip()
            if href and text:
                self.write(f"[{text}]({href})")
            elif text:
                self.write(text)
            elif href:
                self.write(href)
        elif tag == "table":
            self.render_table()
            self.in_table = False
            self.table_rows = []
            self.table_is_header_row = []
        elif tag == "tr":
            if self.in_table and self.current_row is not None:
                self.table_rows.append(self.current_row)
            self.current_row = None
        elif tag in ("td", "th"):
            if self.in_table and self.current_row is not None and self.current_cell is not None:
                cell_text = "".join(self.current_cell).strip()
                cell_text = re.sub(r"\s+", " ", cell_text)
                self.current_row.append(cell_text)
            self.current_cell = None
            self.current_cell_is_header = False
        elif tag == "pre":
            self.in_pre = max(0, self.in_pre - 1)
            self.newline(1)
            self.write("```")
            self.newline(2)

    def handle_data(self, data: str) -> None:
        if self.in_pre:
            self.write(data)
        else:
            self.write(data)

    def render_table(self) -> None:
        rows = [r for r in self.table_rows if r]
        if not rows:
            return
        cols = max(len(r) for r in rows)
        for r in rows:
            while len(r) < cols:
                r.append("")
        first_is_header = bool(self.table_is_header_row and self.table_is_header_row[0])
        self.newline(2)
        if first_is_header:
            header, body = rows[0], rows[1:]
        else:
            header = [f"Col {i + 1}" for i in range(cols)]
            body = rows
        self.write("| " + " | ".join(header) + " |")
        self.newline(1)
        self.write("|" + "|".join([" --- "] * cols) + "|")
        for r in body:
            self.newline(1)
            self.write("| " + " | ".join(r) + " |")
        self.newline(2)


def normalize_md(s: str) -> str:
    s = s.replace("\u00a0", " ")
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip() + "\n"


def html_to_md(xhtml: str) -> str:
    if not xhtml:
        return ""
    cleaned, code_blocks = extract_code_blocks(xhtml)
    cleaned = strip_ac_namespace(cleaned)
    parser = ConfluenceToMd()
    parser.feed(cleaned)
    parser.close()
    md = "".join(parser.out)

    def code_repl(match: re.Match) -> str:
        idx = int(match.group(1))
        lang, code = code_blocks[idx]
        fence = "```"
        return f"\n\n{fence}{lang}\n{code.rstrip()}\n{fence}\n\n"

    md = re.sub(r"\x00CODEBLOCK(\d+)\x00", code_repl, md)
    return normalize_md(md)


# ---- Confluence API -------------------------------------------------------

def fetch_page(base_url: str, page_id: str, email: str, token: str) -> dict:
    url = f"{base_url.rstrip('/')}/rest/api/content/{page_id}?expand=body.storage,version"
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    req = Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    with urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def main() -> None:
    parser = argparse.ArgumentParser(description="Pull mapped Confluence pages → docs/")
    parser.add_argument("--raw", action="store_true", help="Also write raw XHTML next to each .md")
    args = parser.parse_args()

    env = load_env()
    email = env.get("CONFLUENCE_EMAIL", "")
    token = env.get("CONFLUENCE_API_TOKEN", "")
    cfg = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    base_url = env.get("CONFLUENCE_BASE_URL") or cfg.get("base_url", "")

    if not email or not token:
        print("Missing CONFLUENCE_EMAIL or CONFLUENCE_API_TOKEN in .env", file=sys.stderr)
        print("  https://id.atlassian.com/manage-profile/security/api-tokens", file=sys.stderr)
        sys.exit(1)

    pulled = 0
    for page in cfg.get("pages", []):
        page_id = page["page_id"]
        local_rel = page["local_path"]
        title = page.get("title", page_id)
        out_path = ROOT / local_rel
        try:
            data = fetch_page(base_url, page_id, email, token)
        except (HTTPError, URLError) as e:
            print(f"FAIL {title} ({page_id}): {e}", file=sys.stderr)
            continue
        xhtml = data.get("body", {}).get("storage", {}).get("value", "")
        md_body = html_to_md(xhtml)
        version = data.get("version", {}).get("number", "?")
        header = (
            f"<!-- confluence-page-id: {page_id} -->\n"
            f"<!-- confluence-title: {title} -->\n"
            f"<!-- pulled-from-confluence: version {version} -->\n\n"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(header + md_body, encoding="utf-8")
        if args.raw:
            (out_path.with_suffix(".raw.xml")).write_text(xhtml, encoding="utf-8")
        print(f"OK  {local_rel}  (v{version}, {len(md_body)} chars)")
        pulled += 1

    print(f"\nPulled {pulled}/{len(cfg.get('pages', []))} pages into docs/")
    if pulled:
        print("Review diffs — Confluence content overwrote local files for mapped pages.")


if __name__ == "__main__":
    main()
