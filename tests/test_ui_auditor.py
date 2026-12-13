#!/usr/bin/env python3
"""End-to-end unit tests for AI Slop UI Auditor CLI + MCP stdio server."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDITOR = ROOT / "scripts" / "audit_ui_slop.py"
MCP_SERVER = ROOT / "scripts" / "mcp_server.py"

sys.path.insert(0, str(ROOT / "scripts"))
from audit_ui_slop import audit_code, contrast_ratio


SLOP_HTML = """<!doctype html>
<html>
<head><style>
body { background: #000000; color: #ffffff; font-family: Inter, sans-serif; }
.hero { background: linear-gradient(135deg, #7c3aed, #ec4899); box-shadow: 0 20px 40px rgba(0,0,0,0.8); }
@keyframes grow { from { width: 10px; } to { width: 200px; } }
.card { background: #121212; color: #444444; }
.x { color: #111111; border-color: #222222; outline-color: #333333; fill: #555555; stroke: #666666; }
</style></head>
<body>
  <div class="hero transition-all">
    <div>🚀 Revolutionize Your Workflow with AI ✨</div>
    <button class="transition-all">🔥 Get Started</button>
  </div>
  <div class="grid grid-cols-3">
    <div class="card transition-all">💡 Smart</div>
    <div class="card transition-all">⚡ Fast</div>
    <div class="card transition-all">🎯 Easy</div>
  </div>
</body></html>"""

CRAFT_HTML = """<!doctype html>
<html lang="en">
<head><style>
:root {
  --bg: #09090b;
  --surface: #111115;
  --fg: #f4f4f5;
  --muted: #a1a1aa;
  --border: rgba(255, 255, 255, 0.09);
  --accent: #10b981;
}
body { background: var(--bg); color: var(--fg); font-family: 'Geist', system-ui, sans-serif; }
.card { background: var(--surface); border: 1px solid var(--border); transition: transform 180ms ease; }
button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) { * { transition-duration: 0.01ms !important; } }
</style></head>
<body>
  <main>
    <h1>Deterministic UI Craft</h1>
    <button><svg width="16" height="16"><circle cx="8" cy="8" r="6"/></svg>Launch</button>
    <section class="grid grid-cols-1 md:grid-cols-12">
      <article class="card md:col-span-7">Focal Bento</article>
      <article class="card md:col-span-5">Metrics</article>
    </section>
  </main>
</body></html>"""


class AISlopAuditorTests(unittest.TestCase):
    def test_wcag_contrast_math(self) -> None:
        self.assertEqual(contrast_ratio("#000000", "#ffffff"), 21.0)
        self.assertGreater(contrast_ratio("#f4f4f5", "#09090b"), 17.0)
        self.assertLess(contrast_ratio("#71717a", "#09090b"), 4.5)
        self.assertGreater(contrast_ratio("#a1a1aa", "#09090b"), 7.0)

    def test_slop_page_scores_low_and_catches_cliches(self) -> None:
        res = audit_code(SLOP_HTML, "slop.html")
        codes = {f["code"] for f in res["findings"]}
        self.assertLess(res["score"], 35)
        self.assertEqual(res["status"], "AI_SLOP_DETECTED")
        for expected in ("U01", "U02", "U03", "U04", "U05", "U06", "U07", "U10", "U11", "U12"):
            self.assertIn(expected, codes)

    def test_craft_page_scores_perfect(self) -> None:
        res = audit_code(CRAFT_HTML, "craft.html")
        self.assertEqual(res["score"], 100)
        self.assertEqual(res["grade"], "A+")
        self.assertEqual(res["status"], "CRAFT_GRADE")
        self.assertEqual(res["findings"], [])

    def test_cli_stdin_json_and_fail_under(self) -> None:
        p = subprocess.run(
            [sys.executable, str(AUDITOR), "--stdin", "--json", "--fail-under", "90"],
            input=SLOP_HTML,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(p.returncode, 1)
        data = json.loads(p.stdout)
        self.assertLess(data["score"], 35)

    def test_mcp_server_end_to_end(self) -> None:
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "audit_ui_code", "arguments": {"code": SLOP_HTML, "source_name": "slop.html"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "check_wcag_contrast", "arguments": {"foreground": "#f4f4f5", "background": "#09090b"}}},
        ]
        p = subprocess.run(
            [sys.executable, str(MCP_SERVER)],
            input="\n".join(json.dumps(r) for r in requests) + "\n",
            text=True,
            capture_output=True,
            check=True,
        )
        responses = [json.loads(line) for line in p.stdout.strip().splitlines()]
        self.assertEqual(len(responses), 4)
        tools = responses[1]["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["audit_ui_code", "check_wcag_contrast"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] is True for t in tools))
        audit_payload = json.loads(responses[2]["result"]["content"][0]["text"])
        self.assertLess(audit_payload["score"], 35)
        wcag_payload = json.loads(responses[3]["result"]["content"][0]["text"])
        self.assertTrue(wcag_payload["wcag_aa_normal"])
        self.assertTrue(wcag_payload["wcag_aaa_normal"])


if __name__ == "__main__":
    unittest.main()
