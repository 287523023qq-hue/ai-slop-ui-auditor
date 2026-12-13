#!/usr/bin/env python3
"""AI Slop UI Auditor MCP Server — Zero-dependency Python 3 stdlib stdio MCP Server.

Exposes 2 read-only annotated tools for Claude Desktop, Cursor, Windsurf, and Claude Code:
1. audit_ui_code: Runs 12 deterministic anti-AI-slop & WCAG 2.2 AA contrast checks (U01-U12).
2. check_wcag_contrast: Computes exact W3C WCAG 2.2 relative luminance contrast ratio for any two hex colors.
"""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from audit_ui_slop import audit_code, contrast_ratio

SERVER_NAME = "ai-slop-ui-auditor-mcp"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSION = "2025-03-26"

_RO = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

TOOLS = [
    {
        "name": "audit_ui_code",
        "title": "Audit UI Code for AI Slop & WCAG Contrast",
        "description": "Audit HTML, JSX, TSX, CSS, Vue, or Svelte code against 12 deterministic anti-AI-slop rules (U01-U12) and mathematical WCAG 2.2 AA contrast checks in <15ms.",
        "annotations": {**_RO, "title": "Audit UI Code for AI Slop & WCAG Contrast"},
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "HTML, TSX/JSX, or CSS source code to audit."},
                "source_name": {"type": "string", "default": "component.tsx", "description": "Optional filename label for the report."},
            },
            "required": ["code"],
        },
    },
    {
        "name": "check_wcag_contrast",
        "title": "Check WCAG 2.2 Contrast Ratio",
        "description": "Compute exact W3C relative luminance contrast ratio between two hex colors and check WCAG 2.2 AA (4.5:1 normal / 3.0:1 large) and AAA (7.0:1) compliance.",
        "annotations": {**_RO, "title": "Check WCAG 2.2 Contrast Ratio"},
        "inputSchema": {
            "type": "object",
            "properties": {
                "foreground": {"type": "string", "description": "Foreground hex color (e.g. #f4f4f5)."},
                "background": {"type": "string", "description": "Background hex color (e.g. #09090b)."},
            },
            "required": ["foreground", "background"],
        },
    },
]


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "notifications/initialized" or (req_id is None and method.startswith("notifications/")):
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "audit_ui_code":
            res = audit_code(str(args.get("code", "")), str(args.get("source_name", "component.tsx")))
        elif name == "check_wcag_contrast":
            fg, bg = str(args.get("foreground", "")), str(args.get("background", ""))
            ratio = contrast_ratio(fg, bg)
            if ratio is None:
                return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": "Invalid hex color. Use #RGB or #RRGGBB."}]}}
            res = {
                "foreground": fg,
                "background": bg,
                "contrast_ratio": ratio,
                "wcag_aa_normal": ratio >= 4.5,
                "wcag_aa_large": ratio >= 3.0,
                "wcag_aaa_normal": ratio >= 7.0,
            }
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]}}

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
