# AI Slop UI Auditor — 12-Rule Anti-Generic UI Linter & WCAG 2.2 AA MCP Server

> Zero-dependency deterministic frontend quality gate (`U01–U12`) + exact W3C WCAG 2.2 AA contrast engine + stdio **Model Context Protocol (MCP)** server for **Claude Desktop, Cursor, Windsurf & Claude Code**. Runs in `<15ms`, 100% locally, MIT licensed.

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-287523023qq-hue-ai-slop-ui-auditor-2fad1580/badge.svg)](https://www.tensorblock.co/mcp/servers/github-287523023qq-hue-ai-slop-ui-auditor-2fad1580)

[![Live Web Auditor](https://img.shields.io/badge/Live_Web_Tool-Free_Online_Auditor-10b981?style=flat-square)](https://287523023qq-hue.github.io/ai-slop-ui-auditor/)
[![MCP Server](https://img.shields.io/badge/MCP_Server-v1.0.0_Stdio-2563eb?style=flat-square)](#mcp-server-setup-claude-desktop--cursor--claude-code)
[![MotionCraft Pro](https://img.shields.io/badge/MotionCraft_UI_Pro-%247.99_on_Agensi-8b5cf6?style=flat-square)](https://www.agensi.io/creators/creator-980)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

![Before 0/100 AI Slop vs After 100/100 MotionCraft UI](assets/cover-motioncraft-before-after.png)

Stop shipping interfaces that scream *"AI-generated in 5 seconds."*

- **Try Free Online (Zero Login, 100% Client-Side)**: [**AI Slop UI Auditor Web Studio**](https://gaoyaguo.eu.cc/ui-auditor/) · [GitHub Pages Mirror](https://287523023qq-hue.github.io/ai-slop-ui-auditor/)
- **Zero-Install Remote MCP Endpoint (Official MCP Registry: `cc.eu.gaoyaguo/ai-slop-ui-auditor`)**: `https://gaoyaguo.eu.cc/mcp/ui-auditor` (Streamable HTTP — connect in 1 click without Python!)
- **Need Full Redesigns, 6 Presets & 15 Bento/Motion Recipes?**: [**MotionCraft UI Pro (`$7.99`) on Agensi**](https://www.agensi.io/creators/creator-980)

## What It Catches Deterministically (`U01–U12`)

| Rule | Severity | What It Detects |
| :--- | :---: | :--- |
| **`U01`** | `ERROR` | Generic AI-slop purple/indigo-to-pink hero gradients |
| **`U02`** | `WARN` | Harsh pure `#000000` / `#ffffff` contrast without tinted zinc/slate neutrals |
| **`U03`** | `WARN` | Generic single-font stack (`Inter` / `Roboto` / `Arial` only) |
| **`U04`** | `ERROR` | Decorative emoji-as-UI-icon spam (`🚀✨🔥💡`) with zero SVG vector icons |
| **`U05`** | `WARN` | Cookie-cutter equal 3-card grids lacking asymmetric Bento hierarchy |
| **`U06`** | `ERROR` | CSS/Tailwind animations missing `prefers-reduced-motion` guardrail |
| **`U07`** | `WARN` | Interactive controls missing `:focus-visible` keyboard outlines |
| **`U08`** | `WARN` | Heavy drop shadows (`shadow-2xl`) without translucent hairline borders |
| **`U09`** | `WARN` | Hardcoded hex sprawl (6+ raw hexes) without `:root` / `@theme` tokens |
| **`U10`** | `INFO` | Missing semantic `<main>` landmark or single `<h1>` hierarchy |
| **`U11`** | `WARN` | Layout-thrashing `@keyframes` (`width`/`height`/`top`) or excessive `transition-all` |
| **`U12`** | `ERROR` | Mathematical **WCAG 2.2 AA** contrast failures (`< 4.5:1` relative luminance) |

## Quick Run (Zero Dependencies — Python 3 Stdlib Only)

```bash
# Audit any HTML / TSX / JSX / CSS file or directory
python3 scripts/audit_ui_slop.py path/to/App.tsx --fail-under 90

# Audit via stdin as JSON
python3 scripts/audit_ui_slop.py --stdin --json < index.html

# Run automated unit tests (CLI + WCAG math + MCP server)
python3 -m unittest discover -s tests -v
```

## MCP Server Setup (Claude Desktop / Cursor / Claude Code)

`scripts/mcp_server.py` exposes 2 read-only annotated tools (`readOnlyHint: true`):
1. `audit_ui_code` — Full 12-rule `U01–U12` audit & actionable Tailwind/CSS fixes
2. `check_wcag_contrast` — Exact W3C WCAG 2.2 AA/AAA relative luminance calculator

```json
{
  "mcpServers": {
    "ai-slop-ui-auditor": {
      "command": "python3",
      "args": ["/path/to/ai-slop-ui-auditor/scripts/mcp_server.py"]
    }
  }
}
```

### Try it on Glama
- [AI Slop UI Auditor on Glama MCP](https://glama.ai/mcp/servers/287523023qq-hue/ai-slop-ui-auditor) · [MCP Inspector](https://glama.ai/mcp/inspector)
