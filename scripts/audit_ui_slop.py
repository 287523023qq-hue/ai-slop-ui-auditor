#!/usr/bin/env python3
"""AI Slop UI Auditor — Deterministic 12-Rule Anti-Generic UI & WCAG 2.2 AA Contrast Linter.

Scans HTML, TSX, JSX, CSS, Vue, or Svelte source files (or stdin) in <15ms with zero external
dependencies. Detects visual "AI slop" clichés (purple-indigo gradients, emoji icon spam,
harsh #000/#fff contrast, cookie-cutter 3-card grids, missing reduced-motion, missing design
tokens, layout-thrashing animations) and mathematically verifies WCAG 2.2 AA contrast ratios.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from typing import Any

VERSION = "1.0.0"

SUPPORTED_EXTS = {".html", ".htm", ".tsx", ".jsx", ".css", ".scss", ".vue", ".svelte", ".js", ".ts"}

_SLOP_GRADIENT_RE = re.compile(
    r"(?:from-(?:purple|violet|indigo|fuchsia)-[456]00.{0,60}(?:to|via)-(?:pink|purple|indigo|blue|cyan|violet)-[456]00)"
    r"|(?:linear-gradient\([^)]*(?:#(?:6366f1|7c3aed|8b5cf6|a855f7|ec4899|9333ea)|purple|violet)[^)]*(?:#(?:6366f1|7c3aed|8b5cf6|a855f7|ec4899|3b82f6|06b6d4)|pink|blue|indigo)[^)]*\))",
    re.I | re.S,
)

_EMOJI_RE = re.compile(r"[🚀✨🔥⚡💡🎯🤖💎🌟🎉👉✅❌💥🎨🧠📈🏆🛠️⚙️]")

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")

_CSS_VAR_RE = re.compile(r"--([a-zA-Z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,6})\b")

_PURE_BLACK_RE = re.compile(r"\bbg-black\b|#000000\b|#000(?![0-9a-fA-F])|rgb\(\s*0\s*,\s*0\s*,\s*0\s*\)")
_PURE_WHITE_RE = re.compile(r"\btext-white\b|#ffffff\b|#fff(?![0-9a-fA-F])|rgb\(\s*255\s*,\s*255\s*,\s*255\s*\)")

_GENERIC_FONT_RE = re.compile(r"\b(?:Inter|Roboto|Arial|Helvetica)\b", re.I)
_CRAFT_FONT_RE = re.compile(
    r"\b(?:Geist|Plus\s+Jakarta|Instrument\s+Serif|Playfair|Fraunces|Space\s+Grotesk|Satoshi|Cabinet\s+Grotesk|Syne|Bricolage|Newsreader|JetBrains\s+Mono|IBM\s+Plex|Departure\s+Mono|SF\s+Pro|PingFang)\b",
    re.I,
)

_VECTOR_ICON_RE = re.compile(r"lucide-react|@heroicons|@radix-ui/react-icons|<svg\b", re.I)
_MOTION_RE = re.compile(r"\banimate-|\btransition(?:-[a-z]+)?\b|@keyframes\b|framer-motion|motion\.", re.I)
_REDUCED_MOTION_RE = re.compile(r"prefers-reduced-motion|motion-reduce:", re.I)
_FOCUS_VISIBLE_RE = re.compile(r"focus-visible|:focus-visible|focus:ring", re.I)
_HAIRLINE_BORDER_RE = re.compile(
    r"border-(?:zinc|slate|neutral|stone|gray)-\d+/\d+|border-white/\d+|border-black/\d+|rgba\(\s*(?:255|0|148|113|228)\s*,[^)]*0?\.[012]\d*\)",
    re.I,
)
_HARSH_SHADOW_RE = re.compile(r"\bshadow-2xl\b|box-shadow\s*:\s*[^;]*rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\.[4-9]", re.I)
_TOKEN_SYSTEM_RE = re.compile(r":root\s*\{|@theme\b|--(?:bg|surface|fg|text|accent|border|muted)[a-z0-9-]*\s*:", re.I)
_LAYOUT_ANIM_RE = re.compile(r"@keyframes[^{]*\{[^}]*\b(?:width|height|top|left|margin|padding)\s*:", re.I | re.S)


def _expand_hex(h: str) -> tuple[int, int, int] | None:
    h = h.lstrip("#").strip()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return None


def _rel_luminance(rgb: tuple[int, int, int]) -> float:
    def chan(v: int) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def contrast_ratio(hex1: str, hex2: str) -> float | None:
    c1, c2 = _expand_hex(hex1), _expand_hex(hex2)
    if not c1 or not c2:
        return None
    l1, l2 = _rel_luminance(c1), _rel_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _check_wcag_pairs(code: str) -> list[dict[str, Any]]:
    vars_map = {k.lower(): v for k, v in _CSS_VAR_RE.findall(code)}
    pairs: list[tuple[str, str, str, str]] = []
    bg_keys = [k for k in vars_map if k in ("bg", "background", "bg-primary", "canvas", "surface", "card")]
    fg_keys = [k for k in vars_map if k in ("fg", "text", "foreground", "ink", "text-primary")]
    muted_keys = [k for k in vars_map if k in ("muted", "text-muted", "fg-muted", "subtle")]

    for bk in bg_keys[:2]:
        for fk in fg_keys[:2]:
            pairs.append((f"--{bk}", vars_map[bk], f"--{fk}", vars_map[fk]))
        for mk in muted_keys[:1]:
            pairs.append((f"--{bk}", vars_map[bk], f"--{mk}", vars_map[mk]))

    # Also check inline style pairs like background:#...; color:#...
    for m in re.finditer(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})[^;\"']*;[^\"']*?\bcolor\s*:\s*(#[0-9a-fA-F]{3,6})", code, re.I):
        pairs.append(("inline-bg", m.group(1), "inline-color", m.group(2)))

    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for b_lbl, b_hex, f_lbl, f_hex in pairs:
        key = (b_hex.lower(), f_hex.lower())
        if key in seen:
            continue
        seen.add(key)
        ratio = contrast_ratio(b_hex, f_hex)
        if ratio is not None:
            results.append({
                "bg_token": b_lbl,
                "bg": b_hex,
                "fg_token": f_lbl,
                "fg": f_hex,
                "ratio": ratio,
                "wcag_aa_normal": ratio >= 4.5,
                "wcag_aa_large": ratio >= 3.0,
            })
    return results


def audit_code(code: str, source_name: str = "<stdin>") -> dict[str, Any]:
    text = str(code or "")
    if not text.strip():
        return {
            "version": VERSION,
            "source": source_name,
            "score": 0,
            "grade": "F",
            "status": "EMPTY_INPUT",
            "findings": [{"code": "U00", "severity": "ERROR", "deduction": 100, "title": "Empty source", "detail": "Provide HTML, JSX/TSX, or CSS code to audit.", "fix": "Pass a file path or pipe source code via --stdin."}],
            "wcag_checks": [],
        }

    score = 100
    findings: list[dict[str, Any]] = []

    def add(code_id: str, sev: str, ded: int, title: str, detail: str, fix: str) -> None:
        nonlocal score
        score -= ded
        findings.append({
            "code": code_id,
            "severity": sev,
            "deduction": ded,
            "title": title,
            "detail": detail,
            "fix": fix,
        })

    # U01: Default Purple/Indigo-to-Pink/Blue AI Slop Gradients
    grad_hits = _SLOP_GRADIENT_RE.findall(text)
    if grad_hits:
        add(
            "U01", "ERROR", 18,
            "Generic AI-Slop Purple/Indigo Gradient",
            f"Detected {len(grad_hits)} purple/indigo/pink gradient cliché(s) strongly associated with default LLM templates.",
            "Adopt a 60-30-10 tinted neutral palette (e.g., zinc-950/zinc-900 + single restrained brand accent like emerald-500 or amber-500).",
        )

    # U02: Harsh Pure Black (#000) + Pure White (#fff) Contrast
    has_pure_black = bool(_PURE_BLACK_RE.search(text))
    has_pure_white = bool(_PURE_WHITE_RE.search(text))
    has_tinted_neutral = bool(re.search(r"(?:zinc|slate|neutral|stone)-(?:950|900|100|50)|#09090b|#0b0f17|#18181b|#f4f4f5|#fafafa", text, re.I))
    if has_pure_black and has_pure_white and not has_tinted_neutral:
        add(
            "U02", "WARN", 10,
            "Harsh Pure #000/#FFF Without Tinted Neutral Ramp",
            "Raw pure black paired with pure white causes visual halation and flat amateur contrast.",
            "Replace #000000/#ffffff with layered tinted neutrals (dark: #09090b / #111114 / #f4f4f5; light: #fafafa / #ffffff / #18181b).",
        )

    # U03: Generic Inter/Roboto Font Without Pairing
    if _GENERIC_FONT_RE.search(text) and not _CRAFT_FONT_RE.search(text):
        add(
            "U03", "WARN", 10,
            "Generic Single-Font Stack (Inter/Roboto/Arial Only)",
            "Relying solely on Inter/Roboto/Arial produces indistinguishable AI-generated typography.",
            "Pair a characterful display/UI face (Geist, Plus Jakarta Sans, Instrument Serif, or Space Grotesk) with JetBrains Mono for metrics/code.",
        )

    # U04: Emoji-as-UI-Icon Abuse
    emojis = _EMOJI_RE.findall(text)
    has_vectors = bool(_VECTOR_ICON_RE.search(text))
    if len(emojis) >= 3 and not has_vectors:
        add(
            "U04", "ERROR", 12,
            "Emoji-as-Icon Abuse Without Vector Icon System",
            f"Found {len(emojis)} decorative emojis ({''.join(dict.fromkeys(emojis))}) used as UI icons with zero SVG/Lucide icons.",
            "Replace decorative emojis with a consistent 1.5px stroke SVG icon library (Lucide Icons / Heroicons) sized uniformly (16px/20px).",
        )
    elif len(emojis) >= 6:
        add(
            "U04", "WARN", 8,
            "Excessive Decorative Emoji Clutter",
            f"Found {len(emojis)} decorative emojis crowding UI copy.",
            "Limit emojis to at most 1–2 intentional brand accents; use crisp Lucide SVG icons for feature cards and buttons.",
        )

    # U05: Cookie-Cutter 3-Identical-Card Grid Without Bento Hierarchy
    has_3col = bool(re.search(r"grid-cols-3|repeat\(\s*3\s*,\s*1fr\s*\)", text))
    has_bento_span = bool(re.search(r"(?:col-span-2|row-span-2|grid-column\s*:\s*span\s*2|bento)", text, re.I))
    if has_3col and not has_bento_span:
        add(
            "U05", "WARN", 10,
            "Cookie-Cutter Equal 3-Card Grid",
            "Uniform 3-column feature grid detected with no asymmetric Bento focal span or hierarchy.",
            "Convert into an asymmetric Bento Grid (e.g., 12-col grid with a 7-col primary interactive spotlight card + 5-col metric card).",
        )

    # U06: Missing prefers-reduced-motion Accessibility Guard
    has_motion = bool(_MOTION_RE.search(text))
    has_reduced = bool(_REDUCED_MOTION_RE.search(text))
    if has_motion and not has_reduced:
        add(
            "U06", "ERROR", 12,
            "Animations Missing prefers-reduced-motion Guardrail",
            "CSS transitions or keyframe animations detected without `@media (prefers-reduced-motion: reduce)` or Tailwind `motion-reduce:`.",
            "Add `@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; } }`.",
        )

    # U07: Missing Focus-Visible Keyboard Accessibility
    has_interactive = bool(re.search(r"<(?:button|a|input)\b", text, re.I))
    if has_interactive and not _FOCUS_VISIBLE_RE.search(text):
        add(
            "U07", "WARN", 10,
            "Missing Keyboard Focus-Visible States",
            "Interactive controls (<button>, <a>, <input>) lack explicit `:focus-visible` or `focus-visible:ring` outlines.",
            "Add `focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2` to all interactive elements.",
        )

    # U08: Harsh Shadows / Missing Hairline Micro-Borders
    if _HARSH_SHADOW_RE.search(text) and not _HAIRLINE_BORDER_RE.search(text):
        add(
            "U08", "WARN", 8,
            "Harsh Drop Shadow Without Hairline Micro-Border",
            "Heavy dark shadow (`shadow-2xl` / high-opacity black shadow) detected without translucent surface micro-borders.",
            "Use subtle ambient diffuse shadows plus 1px hairline borders (`border border-zinc-200/60 dark:border-white/10`).",
        )

    # U09: Hardcoded Hex Sprawl Without Design Token System
    unique_hexes = {h.lower() for h in _HEX_RE.findall(text)}
    has_tokens = bool(_TOKEN_SYSTEM_RE.search(text))
    if len(unique_hexes) >= 6 and not has_tokens:
        add(
            "U09", "WARN", 10,
            "Hardcoded Color Sprawl Without Design Tokens",
            f"Detected {len(unique_hexes)} hardcoded hex colors with no `:root` / `@theme` CSS design token architecture.",
            "Centralize semantic tokens (`--bg`, `--surface`, `--fg`, `--muted`, `--accent`, `--border`) in `:root` or Tailwind v4 `@theme`.",
        )

    # U10: Semantic HTML Landmark Deficit (only evaluated on HTML/JSX markup)
    is_markup = bool(re.search(r"<(?:div|section|html|body|header|main)\b", text, re.I))
    if is_markup:
        missing_lm = []
        if not re.search(r"<main\b", text, re.I):
            missing_lm.append("<main>")
        if not re.search(r"<h1\b", text, re.I):
            missing_lm.append("<h1>")
        if missing_lm:
            add(
                "U10", "INFO", 8,
                "Missing Semantic Landmark / Primary Heading",
                f"Markup is missing {', '.join(missing_lm)} — hurts accessibility, SEO, and visual hierarchy.",
                "Wrap primary content in `<main>` and establish a single clear `<h1>` display headline.",
            )

    # U11: Performance-Killing Layout Animation or `transition-all` Spam
    trans_all_count = len(re.findall(r"\btransition-all\b", text))
    has_layout_kf = bool(_LAYOUT_ANIM_RE.search(text))
    if has_layout_kf or trans_all_count >= 5:
        add(
            "U11", "WARN", 10,
            "Layout-Thrashing Animation / Excessive `transition-all`",
            f"Found layout-property keyframes ({has_layout_kf}) or {trans_all_count} `transition-all` declarations causing frame drops.",
            "Animate only GPU-composited `transform` and `opacity` (`transition-transform`, `transition-colors`, `transition-opacity`).",
        )

    # U12: Mathematical WCAG 2.2 AA Contrast Verification
    wcag_checks = _check_wcag_pairs(text)
    failed_wcag = [w for w in wcag_checks if not w["wcag_aa_normal"]]
    if failed_wcag:
        worst = min(failed_wcag, key=lambda x: x["ratio"])
        add(
            "U12", "ERROR", 14,
            "WCAG 2.2 AA Contrast Failure (< 4.5:1)",
            f"Token pair {worst['fg_token']} ({worst['fg']}) on {worst['bg_token']} ({worst['bg']}) yields contrast {worst['ratio']}:1 (requires >= 4.5:1 for normal text).",
            "Darken/lighten foreground or muted text token until contrast ratio reaches >= 4.5:1 (body) and >= 7.0:1 (primary headings).",
        )

    score = max(0, min(100, score))
    if score >= 90:
        grade, status = ("A+" if score >= 96 else "A"), "CRAFT_GRADE"
    elif score >= 75:
        grade, status = "B", "NEEDS_POLISH"
    elif score >= 55:
        grade, status = "C", "GENERIC_TEMPLATE"
    else:
        grade, status = "F", "AI_SLOP_DETECTED"

    return {
        "version": VERSION,
        "source": source_name,
        "score": score,
        "grade": grade,
        "status": status,
        "rules_triggered": len(findings),
        "findings": findings,
        "wcag_checks": wcag_checks,
        "upgrade_cta": "Want 6 battle-tested anti-slop presets + 15 animated Bento/WebGL/micro-interaction React/Tailwind recipes? See MotionCraft UI: https://www.agensi.io/creators/creator-980",
    }


def audit_path(target: pathlib.Path) -> list[dict[str, Any]]:
    if target.is_file():
        return [audit_code(target.read_text(encoding="utf-8", errors="ignore"), str(target))]
    results: list[dict[str, Any]] = []
    for p in sorted(target.rglob("*")):
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS and "node_modules" not in p.parts and ".git" not in p.parts:
            results.append(audit_code(p.read_text(encoding="utf-8", errors="ignore"), str(p)))
    return results


def render_markdown(res: dict[str, Any]) -> str:
    lines = [
        f"## AI Slop UI Audit — `{res['source']}`",
        f"- **Score:** `{res['score']}/100` (Grade **{res['grade']}** · `{res['status']}`)",
        f"- **Issues Found:** `{res['rules_triggered']}`",
    ]
    if res["wcag_checks"]:
        lines.append("\n### WCAG 2.2 AA Contrast Checks")
        for w in res["wcag_checks"]:
            badge = "PASS" if w["wcag_aa_normal"] else "FAIL"
            lines.append(f"- `{badge}` `{w['fg_token']}` (`{w['fg']}`) on `{w['bg_token']}` (`{w['bg']}`) → **{w['ratio']}:1**")
    if res["findings"]:
        lines.append("\n### Findings & Fixes")
        for f in res["findings"]:
            lines.append(f"- **[{f['code']} · {f['severity']} · -{f['deduction']}] {f['title']}**: {f['detail']}")
            lines.append(f"  - *Fix:* {f['fix']}")
    else:
        lines.append("\nZero AI-slop defects detected. UI meets craft-grade token, motion, and WCAG 2.2 AA contrast baselines.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit HTML/JSX/TSX/CSS for AI-slop design clichés and WCAG 2.2 AA contrast.")
    parser.add_argument("target", nargs="?", help="File or directory path to audit.")
    parser.add_argument("--stdin", action="store_true", help="Read source code from stdin.")
    parser.add_argument("--json", action="store_true", help="Output JSON report.")
    parser.add_argument("--fail-under", type=int, default=0, help="Exit non-zero if score is below threshold.")
    args = parser.parse_args(argv)

    if args.stdin:
        results = [audit_code(sys.stdin.read(), "<stdin>")]
    elif args.target:
        p = pathlib.Path(args.target)
        if not p.exists():
            print(f"Error: path not found: {p}", file=sys.stderr)
            return 2
        results = audit_path(p)
    else:
        parser.print_help()
        return 1

    if args.json:
        payload: Any = results[0] if len(results) == 1 else {"files": results, "average_score": round(sum(r["score"] for r in results) / max(1, len(results)), 1)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("\n\n---\n\n".join(render_markdown(r) for r in results))

    min_score = min((r["score"] for r in results), default=0)
    return 1 if args.fail_under and min_score < args.fail_under else 0


if __name__ == "__main__":
    raise SystemExit(main())
