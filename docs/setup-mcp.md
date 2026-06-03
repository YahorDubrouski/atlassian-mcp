# Atlassian MCP setup in Cursor

## What you get

- Search Confluence from chat
- Read/update pages via agent (after OAuth)
- Complements the Python scripts (scripts work with API token, no MCP needed)

## One-time setup

### 1. MCP config (already in repo)

`.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "atlassian": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote@latest",
        "https://mcp.atlassian.com/v1/mcp/authv2"
      ]
    }
  }
}
```

### 2. Enable in Cursor

1. Open this project folder in Cursor
2. **Cursor Settings → MCP**
3. Find server **`atlassian`** → toggle **On**
4. Browser opens → log in to your Atlassian Cloud site → **Allow**

### 3. Verify

In chat, try:

> List available Confluence tools.

Or:

> Search Confluence for "Getting Started".

If OAuth expired, re-enable the server or click **Reconnect** in MCP settings.

## Example prompts

### Pull (Confluence → local)

> Pull all pages from `docs/confluence-map.json` from Confluence into local `docs/`. Overwrite local files. Log what changed.

### Push (local → Confluence) — explicit only

> Push `docs/getting-started.md` to Confluence page "Demo — Getting Started".

> Push all mapped docs to Confluence.

The agent must **not** push without your explicit message.

## MCP vs scripts

| | MCP (OAuth) | Scripts (API token) |
|---|-------------|---------------------|
| Setup | Browser login in Cursor | `.env` with API token |
| Best for | Interactive agent work | CI, terminal, repeatable pull/push |
| Needs Node | Yes (`npx mcp-remote`) | No |

Use both: MCP for day-to-day in Cursor, scripts for deterministic sync from terminal.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| MCP server red / disconnected | Settings → MCP → Reconnect; check Node/npx installed |
| OAuth loop | Clear browser cookies for atlassian.com, retry |
| "No tools" | Reload Cursor window after enabling MCP |
| Script 401 | Regenerate API token at https://id.atlassian.com/manage-profile/security/api-tokens |

## Official endpoint

`https://mcp.atlassian.com/v1/mcp/authv2` (via `mcp-remote` proxy)
