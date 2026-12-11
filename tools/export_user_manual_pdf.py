"""Export the Markdown user manual to a navigable editorial PDF offline.

    python tools/export_user_manual_pdf.py
    python tools/export_user_manual_pdf.py dist/EdgeAgent/Manuale_Utente.pdf

Converts ``docs/manuale-utente.md`` (or ``--source``) into self-contained HTML
with a cover page, structured navigable table of contents, per-page left
position sidebar, top breadcrumb bar, structured page footer, base64-embedded
local screenshots, and native PDF outline bookmarks, then prints the PDF via a
local Chromium browser (Edge or Chrome) isolating all temporary files on the
destination drive.
"""

from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass, field
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

# ============================================================
# Constants & Errors
# ============================================================

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "docs" / "manuale-utente.md"
DEFAULT_OUTPUT = ROOT / "docs" / "manuale-utente.pdf"
BROWSER_ENV_VAR = "EDGE_PDF_BROWSER"

_IMAGE_MIMES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^(\s*)(`{3,})([\w+-]*)\s*$")
_HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_BLOCKQUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
_LIST_ITEM_RE = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
_STANDALONE_IMG_RE = re.compile(r"^\s*!\[([^\]]*)\]\(([^)]+)\)\s*$")
_CAPTION_LINE_RE = re.compile(r"^\*(?!\*)(.+)(?<!\*)\*$")
_SHORTCUT_RE = re.compile(
    r"^(?:F(?:[1-9]|1[0-2])|Ctrl\+[A-Za-z0-9]+|Alt\+[A-Za-z0-9]+|Shift\+[A-Za-z0-9]+|Invio|Tab|Esc)$"
)
_CHAPTER_NUM_RE = re.compile(r"^(\d+)\.\s+(.+)$")
_STEP_TITLE_RE = re.compile(r"^(Passo\s+\d+)\s*:\s*(.+)$", re.IGNORECASE)

# Palette aligned with src/edge-agent/theme.py (LIGHT tokens, WCAG AA/AAA tested)
_PRINT_CSS = """
@page {
  size: A4 portrait;
  margin: 11mm 11mm 15mm 10mm;
  @bottom-left {
    content: "BPER Edge Agent — Manuale utente";
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 7.8pt;
    color: #475569;
    border-top: 0.5pt solid #cbd5e1;
    padding-top: 2.5mm;
    vertical-align: top;
  }
  @bottom-center {
    content: "Guida operativa offline · Dati sintetici";
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 7.5pt;
    color: #475569;
    border-top: 0.5pt solid #cbd5e1;
    padding-top: 2.5mm;
    vertical-align: top;
  }
  @bottom-right {
    content: "Pagina " counter(page) " di " counter(pages);
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    font-size: 7.8pt;
    font-weight: 600;
    color: #0f172a;
    border-top: 0.5pt solid #cbd5e1;
    padding-top: 2.5mm;
    vertical-align: top;
  }
}
@page :first {
  margin: 16mm 16mm 16mm 16mm;
  @bottom-left { content: none; border: none; }
  @bottom-center { content: none; border: none; }
  @bottom-right { content: none; border: none; }
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  font-family: "Segoe UI", system-ui, -apple-system, Arial, sans-serif;
  font-size: 9.5pt;
  line-height: 1.54;
  color: #0f172a;
  background: #ffffff;
  font-variant-numeric: tabular-nums;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}
a {
  color: #1e40af;
  text-decoration: none;
}
a:focus-visible {
  outline: 2px solid #1e40af;
  outline-offset: 2px;
}
@media screen {
  body { background: #f1f5f9; padding: 24px 16px; }
  main.manual {
    max-width: 980px;
    margin: 0 auto;
    background: #ffffff;
    padding: 32px 36px;
    border-radius: 10px;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.08);
  }
  a:hover { text-decoration: underline; }
}

/* Cover page */
section.cover-page {
  display: flex;
  flex-direction: column;
  min-height: 258mm;
  padding: 6mm 2mm 2mm 2mm;
}
.cover-eyebrow {
  display: inline-block;
  align-self: flex-start;
  font-size: 7.8pt;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #1e40af;
  background: #dbeafe;
  padding: 3pt 8pt;
  border-radius: 4pt;
  margin-bottom: 12pt;
}
.cover-hero {
  border-left: 4pt solid #1e40af;
  padding-left: 14pt;
  margin-bottom: 18pt;
}
.cover-hero h1 {
  font-size: 23pt;
  line-height: 1.18;
  letter-spacing: -0.015em;
  color: #0f172a;
  margin: 0 0 8pt 0;
  border: none;
  padding: 0;
}
.cover-lead p {
  font-size: 10.6pt;
  line-height: 1.55;
  color: #334155;
  margin: 0;
}
.cover-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10pt;
  margin: 8pt 0 14pt 0;
}
.cover-card {
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  border-top: 2.5pt solid #1e40af;
  border-radius: 6pt;
  padding: 11pt 12pt;
}
.cover-card.is-tech {
  border-top-color: #334155;
}
.cover-card-tag {
  font-size: 7.4pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #1e40af;
  margin-bottom: 4pt;
}
.cover-card.is-tech .cover-card-tag {
  color: #334155;
}
.cover-card-title {
  font-size: 11pt;
  font-weight: 700;
  color: #0f172a;
  margin: 0 0 5pt 0;
}
.cover-card-desc {
  font-size: 8.8pt;
  color: #475569;
  line-height: 1.45;
  margin: 0 0 8pt 0;
}
.cover-card-link {
  display: inline-block;
  font-size: 8.5pt;
  font-weight: 700;
  color: #1e40af;
}
.cover-facts {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8pt;
  margin-bottom: 16pt;
}
.cover-fact {
  background: #ffffff;
  border: 0.75pt solid #cbd5e1;
  border-radius: 5pt;
  padding: 8pt 10pt;
}
.cover-fact-label {
  font-size: 7.4pt;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #475569;
  margin-bottom: 2pt;
}
.cover-fact-val {
  font-size: 9.5pt;
  font-weight: 700;
  color: #0f172a;
}
.cover-footer-note {
  margin-top: auto;
}

/* Structured Table of Contents page */
section.toc-page {
  break-before: page;
  page-break-before: always;
  padding: 2mm 2mm 0 2mm;
}
.toc-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 1.5pt solid #1e40af;
  padding-bottom: 6pt;
  margin-bottom: 10pt;
}
.toc-header h2 {
  margin: 0;
  padding: 0;
  border: none;
  font-size: 16pt;
  color: #0f172a;
}
.toc-hint {
  font-size: 8.2pt;
  color: #475569;
}
.toc-part {
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  border-radius: 6pt;
  padding: 9pt 11pt;
  margin-bottom: 10pt;
  break-inside: avoid;
}
.toc-part-head {
  font-size: 8.2pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #1e40af;
  padding-bottom: 5pt;
  margin-bottom: 6pt;
  border-bottom: 0.75pt solid #cbd5e1;
}
.toc-part.is-tech .toc-part-head {
  color: #334155;
}
.toc-chap-block {
  margin-bottom: 5pt;
}
.toc-chap-block:last-child {
  margin-bottom: 0;
}
a.toc-chap-row {
  display: flex;
  align-items: baseline;
  gap: 7pt;
  padding: 2.5pt 4pt;
  border-radius: 4pt;
  color: #0f172a;
  font-weight: 700;
  font-size: 9.4pt;
}
.toc-num {
  display: inline-block;
  min-width: 17pt;
  text-align: center;
  font-size: 7.6pt;
  font-weight: 700;
  color: #1e40af;
  background: #dbeafe;
  padding: 1pt 4pt;
  border-radius: 3pt;
}
.toc-part.is-tech .toc-num {
  color: #1e293b;
  background: #e2e8f0;
}
.toc-dots {
  flex: 1;
  border-bottom: 1pt dotted #cbd5e1;
  margin: 0 4pt;
  transform: translateY(-2pt);
}
.toc-go {
  font-size: 8pt;
  font-weight: 600;
  color: #1e40af;
}
.toc-subs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2pt 12pt;
  padding: 2pt 4pt 3pt 28pt;
}
a.toc-sub-link {
  font-size: 8.2pt;
  color: #475569;
  line-height: 1.35;
  padding: 1pt 0;
}

/* Per-chapter shell with repeating Top Breadcrumb + Left Position Sidebar */
table.chapter-shell {
  width: 100%;
  border-collapse: collapse;
  break-before: page;
  page-break-before: always;
}
table.chapter-shell > thead {
  display: table-header-group;
}
table.chapter-shell > thead > tr > th.chapter-chrome-cell {
  padding: 0;
  border: none;
  background: transparent;
  text-align: left;
  font-weight: normal;
  vertical-align: top;
  position: relative;
  height: 9.5mm;
}
.topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 8mm;
  padding-bottom: 1.5mm;
  border-bottom: 0.75pt solid #cbd5e1;
  font-size: 7.8pt;
  color: #475569;
}
.topbar-crumb {
  display: flex;
  align-items: center;
  gap: 5pt;
  overflow: hidden;
  white-space: nowrap;
}
.topbar-part {
  font-size: 7pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #1e40af;
  background: #dbeafe;
  padding: 1pt 5pt;
  border-radius: 3pt;
}
.topbar-part.is-tech {
  color: #1e293b;
  background: #e9eef6;
}
.topbar-chap {
  font-weight: 600;
  color: #0f172a;
}
a.topbar-toc {
  font-size: 7.6pt;
  font-weight: 700;
  color: #1e40af;
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  padding: 1.5pt 6pt;
  border-radius: 3pt;
  white-space: nowrap;
}
nav.page-sidebar {
  position: absolute;
  left: 0;
  top: 11.5mm;
  width: 36mm;
  padding-right: 3mm;
  border-right: 0.75pt solid #e2e8f0;
  font-size: 7.4pt;
  line-height: 1.32;
}
.sb-pos-card {
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  border-radius: 4pt;
  padding: 4pt 5pt;
  margin-bottom: 6pt;
}
.sb-pos-label {
  font-size: 6.4pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #475569;
}
.sb-pos-value {
  font-size: 7.8pt;
  font-weight: 700;
  color: #1e40af;
  margin-top: 1pt;
}
.sb-pos-sub {
  font-size: 6.7pt;
  font-weight: 600;
  color: #475569;
  margin-top: 0.5pt;
}
.sb-group-title {
  font-size: 6.5pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #475569;
  margin: 6pt 0 3pt 0;
  padding-left: 3pt;
}
a.sb-chap {
  display: block;
  padding: 2pt 4pt;
  margin-bottom: 1.5pt;
  border-radius: 3pt;
  color: #334155;
  border-left: 2pt solid transparent;
}
a.sb-chap.is-active {
  background: #dbeafe;
  color: #1e3a8a;
  font-weight: 700;
  border-left-color: #1e40af;
}
.sb-subs {
  margin: 1.5pt 0 3pt 5pt;
  padding-left: 5pt;
  border-left: 1pt solid #93c5fd;
}
a.sb-sub {
  display: block;
  padding: 1.2pt 2pt;
  font-size: 6.9pt;
  color: #475569;
  line-height: 1.28;
}
table.chapter-shell > tbody > tr > td.chapter-main {
  padding: 2.5mm 0 0 40.5mm;
  border: none;
  vertical-align: top;
}

/* Main Content Typography & Components */
.part-intro-banner {
  background: #e9eef6;
  border-left: 3.5pt solid #1e40af;
  border-radius: 0 5pt 5pt 0;
  padding: 7pt 10pt;
  margin-bottom: 10pt;
}
.part-intro-banner.is-tech {
  border-left-color: #334155;
}
.part-intro-title {
  font-size: 9.2pt;
  font-weight: 700;
  color: #0f172a;
  margin: 0;
}
.chap-header-group {
  margin: 0 0 9pt 0;
  padding-bottom: 6pt;
  border-bottom: 1.25pt solid #cbd5e1;
  break-after: avoid;
  page-break-after: avoid;
}
.chap-eyebrow {
  font-size: 7.4pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #1e40af;
  margin-bottom: 2pt;
}
h1, h2, h3, h4, h5, h6 {
  color: #0f172a;
  font-weight: 700;
  line-height: 1.25;
  break-after: avoid;
  page-break-after: avoid;
}
h1 {
  font-size: 19pt;
  margin: 0 0 8pt 0;
  padding-bottom: 6pt;
  border-bottom: 2pt solid #1e40af;
}
h2 {
  font-size: 14.5pt;
  margin: 14pt 0 6pt 0;
  padding-bottom: 4pt;
  border-bottom: 1pt solid #cbd5e1;
}
.chap-header-group h2 {
  margin: 0;
  padding: 0;
  border: none;
  font-size: 15pt;
}
h3 {
  font-size: 11.2pt;
  margin: 13pt 0 4.5pt 0;
  color: #0f172a;
}
.step-badge {
  display: inline-block;
  font-size: 7.4pt;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #ffffff;
  background: #1e40af;
  padding: 1.5pt 5.5pt;
  border-radius: 3pt;
  margin-right: 5pt;
  vertical-align: 1pt;
}
h4 {
  font-size: 9.8pt;
  margin: 9pt 0 3.5pt 0;
  color: #1e293b;
}
p {
  margin: 0 0 6.5pt 0;
}
ul, ol {
  margin: 0 0 7.5pt 0;
  padding-left: 16pt;
}
li {
  margin-bottom: 2.8pt;
}
li > ul, li > ol {
  margin-top: 2.5pt;
  margin-bottom: 2.5pt;
}
hr {
  border: none;
  border-top: 0.75pt solid #e2e8f0;
  margin: 10pt 0;
}
span.doc-ref {
  color: #1e293b;
  font-weight: 600;
}
code {
  font-family: Consolas, "Cascadia Mono", "Courier New", monospace;
  font-size: 8.4pt;
  background: #f1f5f9;
  color: #0f172a;
  padding: 0.5pt 3pt;
  border-radius: 2.5pt;
}
kbd {
  font-family: "Segoe UI", system-ui, sans-serif;
  font-size: 7.9pt;
  font-weight: 700;
  color: #0f172a;
  background: #ffffff;
  border: 0.75pt solid #94a3b8;
  border-bottom-width: 1.5pt;
  border-radius: 3pt;
  padding: 0.5pt 4pt;
  white-space: nowrap;
}
pre {
  margin: 6pt 0 9pt 0;
  padding: 7.5pt 9.5pt;
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  border-left: 2.5pt solid #64748b;
  border-radius: 4pt;
  white-space: pre-wrap;
  word-break: break-word;
  break-inside: avoid;
  page-break-inside: avoid;
}
pre code {
  background: transparent;
  padding: 0;
  font-size: 8.2pt;
  line-height: 1.42;
}
blockquote.callout {
  margin: 7pt 0 9pt 0;
  padding: 6.5pt 9.5pt;
  border-radius: 0 4pt 4pt 0;
  border: 0.5pt solid #e2e8f0;
  border-left: 3pt solid #1e40af;
  background: #f8fafc;
  color: #0f172a;
  font-size: 9pt;
  break-inside: avoid;
  page-break-inside: avoid;
}
blockquote.callout-warn {
  background: #fffbeb;
  border-color: #fde68a;
  border-left-color: #b45309;
}
blockquote.callout-tip {
  background: #f0f9ff;
  border-color: #bae6fd;
  border-left-color: #1e40af;
}
blockquote.callout p:last-child {
  margin-bottom: 0;
}
div.table-wrap {
  margin: 6pt 0 10pt 0;
  width: 100%;
}
table.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 8.2pt;
  line-height: 1.38;
  border-top: 1pt solid #94a3b8;
  border-bottom: 1pt solid #94a3b8;
}
table.data-table > thead {
  display: table-header-group;
}
table.data-table tr {
  break-inside: avoid;
  page-break-inside: avoid;
}
table.data-table th,
table.data-table td {
  padding: 4pt 5pt;
  vertical-align: top;
  word-break: normal;
  overflow-wrap: break-word;
  border-bottom: 0.5pt solid #cbd5e1;
}
table.data-table th {
  background: #e9eef6;
  color: #0f172a;
  font-weight: 700;
  border-bottom: 1pt solid #94a3b8;
}
table.data-table tbody tr:nth-child(even) td {
  background: #f8fafc;
}
table.data-table code {
  font-size: 7.9pt;
  padding: 0.5pt 2.5pt;
}
figure.manual-figure {
  margin: 7pt 0 10pt 0;
  padding: 5.5pt;
  background: #f8fafc;
  border: 0.75pt solid #cbd5e1;
  border-radius: 5pt;
  text-align: center;
  break-inside: avoid;
  page-break-inside: avoid;
}
figure.manual-figure img {
  display: block;
  max-width: 100%;
  max-height: 86mm;
  width: auto;
  height: auto;
  margin: 0 auto;
  border: 0.5pt solid #cbd5e1;
  border-radius: 3pt;
}
figure.manual-figure img + img {
  margin-top: 5pt;
}
figure.manual-figure figcaption {
  margin-top: 4.5pt;
  padding-top: 3.5pt;
  border-top: 0.5pt solid #e2e8f0;
  font-size: 8.2pt;
  color: #475569;
  font-style: italic;
  text-align: left;
}
.chapter-bottom-nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8pt;
  margin-top: 10pt;
  padding-top: 5.5pt;
  border-top: 0.75pt solid #e2e8f0;
  font-size: 8pt;
  break-inside: avoid;
  page-break-inside: avoid;
  break-before: avoid;
  page-break-before: avoid;
}
a.chap-nav-link {
  color: #1e40af;
  font-weight: 600;
}
span.chap-nav-empty {
  color: #475569;
}
"""


class ManualPdfExportError(RuntimeError):
    """Raised when Markdown conversion or headless PDF printing fails."""


@dataclass(frozen=True)
class RenderConfig:
    """Configuration for offline Markdown-to-HTML conversion."""

    base_dir: Path
    allowed_root: Path
    title: str = "Manuale utente — BPER Edge Agent"


@dataclass(frozen=True)
class SubSectionNav:
    """A third-level subsection inside a chapter for TOC and sidebar navigation."""

    slug: str
    raw_title: str
    short_title: str


@dataclass
class ChapterSection:
    """A major ``<h2>`` chapter with its part context, subsections, and body HTML."""

    slug: str
    raw_title: str
    title_html: str
    short_title: str
    number_badge: str
    part_index: int
    part_label: str
    part_banner_title: str | None = None
    part_banner_notes: list[str] = field(default_factory=list)
    subsections: list[SubSectionNav] = field(default_factory=list)
    blocks_html: list[str] = field(default_factory=list)


# ============================================================
# GFM Heading Slugs & Navigation Labels
# ============================================================


def slugify_heading(raw_text: str, seen: dict[str, int] | None = None) -> str:
    """Generate a GitHub-Flavored Markdown heading id, deduplicating collisions."""
    unwrapped = re.sub(r"(`+)(.+?)\1", r"\2", raw_text)
    unwrapped = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", unwrapped)
    unwrapped = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", unwrapped)
    unwrapped = re.sub(r"\*+", "", unwrapped)
    cleaned = re.sub(r"[^\w\s-]", "", unwrapped.strip().lower(), flags=re.UNICODE)
    base = re.sub(r"\s+", "-", cleaned).strip("-") or "section"
    if seen is None:
        return base
    count = seen.get(base, 0)
    seen[base] = count + 1
    return base if count == 0 else f"{base}-{count}"


def _plain_heading_text(raw_text: str) -> str:
    text = re.sub(r"(`+)(.+?)\1", r"\2", raw_text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\*+", "", text).strip()


def _compact_nav_label(raw_text: str, max_chars: int = 36) -> str:
    """Shorten a chapter or subsection heading cleanly for the left sidebar."""
    plain = _plain_heading_text(raw_text)
    plain = re.sub(r"\s*\([^)]*\)", "", plain).strip()
    if ":" in plain and not _STEP_TITLE_RE.match(plain):
        prefix = plain.split(":", 1)[0].strip()
        if len(prefix) >= 10:
            plain = prefix
    if len(plain) <= max_chars:
        return plain
    cut = plain[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-«(")
    return f"{cut or plain[: max_chars - 1].rstrip(' ,;:-«(')}…"


# ============================================================
# Inline Formatting & Image Data-URI Embedding
# ============================================================


def _embed_image_data_uri(raw_src: str, config: RenderConfig) -> str:
    """Read a local image under ``config.allowed_root`` and encode it as a data URI."""
    src = raw_src.strip().strip("<>")
    if src.startswith("data:image/"):
        return src
    lowered = src.lower()
    if lowered.startswith(("http://", "https://", "//", "file:")):
        raise ManualPdfExportError(f"External image URLs are refused in offline export: {src}")
    candidate = (config.base_dir / src).resolve()
    allowed = config.allowed_root.resolve()
    if not candidate.is_relative_to(allowed):
        raise ManualPdfExportError(f"Image path escapes allowed directory: {src}")
    mime = _IMAGE_MIMES.get(candidate.suffix.lower())
    if mime is None:
        raise ManualPdfExportError(f"Unsupported image extension '{candidate.suffix}': {src}")
    if not candidate.is_file():
        raise FileNotFoundError(f"Manual screenshot not found: {candidate}")
    encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _apply_emphasis(escaped_text: str) -> str:
    out = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", escaped_text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    return re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", out)


class _InlineRenderer:
    """Tokenizing inline Markdown formatter safe against HTML injection."""

    def __init__(self, config: RenderConfig) -> None:
        self._config = config
        self._tokens: list[str] = []

    def _stash(self, fragment: str) -> str:
        idx = len(self._tokens)
        self._tokens.append(fragment)
        return f"\x00T{idx}\x00"

    def _render_code_or_kbd(self, content: str) -> str:
        escaped = html.escape(content, quote=True)
        if _SHORTCUT_RE.match(content.strip()):
            return f"<kbd>{escaped}</kbd>"
        return f"<code>{escaped}</code>"

    def format(self, text: str) -> str:
        self._tokens.clear()
        stage = re.sub(
            r"(`+)(.+?)\1",
            lambda m: self._stash(self._render_code_or_kbd(m.group(2))),
            text,
        )
        stage = re.sub(
            r"!\[([^\]]*)\]\(([^)]+)\)",
            lambda m: self._stash(self._render_image(m.group(1), m.group(2))),
            stage,
        )
        stage = re.sub(
            r"\[([^\]]+)\]\(([^)]+)\)",
            lambda m: self._stash(self._render_link(m.group(1), m.group(2))),
            stage,
        )
        rendered = _apply_emphasis(html.escape(stage, quote=True))
        for idx in range(len(self._tokens) - 1, -1, -1):
            rendered = rendered.replace(f"\x00T{idx}\x00", self._tokens[idx])
        return rendered

    def _render_image(self, alt: str, raw_src: str) -> str:
        uri = _embed_image_data_uri(raw_src, self._config)
        return f'<img src="{uri}" alt="{html.escape(alt, quote=True)}" />'

    def _render_link(self, label: str, raw_href: str) -> str:
        href = raw_href.strip()
        lowered = href.lower()
        if lowered.startswith(("javascript:", "vbscript:", "data:")):
            raise ManualPdfExportError(f"Unsafe link scheme refused: {href}")
        inner = _apply_emphasis(html.escape(label, quote=True))
        if href.startswith("#") or lowered.startswith(("https://", "http://", "mailto:")):
            return f'<a href="{html.escape(href, quote=True)}">{inner}</a>'
        return f'<span class="doc-ref">{inner}</span>'


# ============================================================
# Block-Level Markdown Primitives
# ============================================================


def _split_table_row(line: str) -> list[str]:
    """Split a GFM pipe-table row while keeping backslashes inside code spans literal."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith(r"\|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    buf: list[str] = []
    code_ticks = 0
    idx = 0
    while idx < len(stripped):
        ch = stripped[idx]
        if code_ticks == 0 and ch == "\\" and idx + 1 < len(stripped) and stripped[idx + 1] == "|":
            buf.append("|")
            idx += 2
            continue
        if ch == "`":
            run = 1
            while idx + run < len(stripped) and stripped[idx + run] == "`":
                run += 1
            buf.append("`" * run)
            if code_ticks == 0:
                code_ticks = run
            elif run == code_ticks:
                code_ticks = 0
            idx += run
            continue
        if ch == "|" and code_ticks == 0:
            cells.append("".join(buf).strip())
            buf.clear()
        else:
            buf.append(ch)
        idx += 1
    cells.append("".join(buf).strip())
    return cells


def _parse_table_alignments(line: str) -> list[str] | None:
    stripped = line.strip()
    if "|" not in stripped:
        return None
    cells = _split_table_row(stripped)
    if not cells:
        return None
    alignments: list[str] = []
    for cell in cells:
        if not re.match(r"^:?-{3,}:?$", cell):
            return None
        if cell.startswith(":") and cell.endswith(":"):
            alignments.append("center")
        elif cell.endswith(":"):
            alignments.append("right")
        else:
            alignments.append("left")
    return alignments


def _is_table_start(lines: list[str], index: int) -> bool:
    return (
        index + 1 < len(lines)
        and lines[index].lstrip().startswith("|")
        and _parse_table_alignments(lines[index + 1]) is not None
    )


def _is_block_starter(lines: list[str], index: int) -> bool:
    line = lines[index]
    return bool(
        not line.strip()
        or _FENCE_RE.match(line)
        or _HR_RE.match(line)
        or _HEADING_RE.match(line)
        or _BLOCKQUOTE_RE.match(line)
        or _LIST_ITEM_RE.match(line)
        or _is_table_start(lines, index)
    )


def _callout_class(quote_lines: list[str]) -> str:
    first = next((ln.strip().lower() for ln in quote_lines if ln.strip()), "")
    if first.startswith(("**attenzione", "attenzione:")):
        return "callout callout-warn"
    if first.startswith(("**suggerimento", "**regola base")):
        return "callout callout-tip"
    return "callout callout-info"


def _consume_fence(lines: list[str], start: int) -> tuple[str, int]:
    match = _FENCE_RE.match(lines[start])
    assert match is not None
    indent, ticks, lang = len(match.group(1)), match.group(2), match.group(3)
    close_re = re.compile(rf"^\s*`{{{len(ticks)},}}\s*$")
    body: list[str] = []
    idx = start + 1
    while idx < len(lines) and not close_re.match(lines[idx]):
        raw = lines[idx]
        trim = min(indent, len(raw) - len(raw.lstrip(" ")))
        body.append(raw[trim:])
        idx += 1
    if idx < len(lines):
        idx += 1
    cls = f' class="lang-{html.escape(lang, quote=True)}"' if lang else ""
    escaped = html.escape("\n".join(body), quote=False)
    return f"<pre><code{cls}>{escaped}</code></pre>", idx


def _consume_table(lines: list[str], start: int, inline: _InlineRenderer) -> tuple[str, int]:
    headers = _split_table_row(lines[start])
    alignments = _parse_table_alignments(lines[start + 1]) or ["left"] * len(headers)
    col_count = len(headers)
    head_cells = "".join(
        f'<th style="text-align:{alignments[c] if c < len(alignments) else "left"}">'
        f"{inline.format(headers[c])}</th>"
        for c in range(col_count)
    )
    rows_html: list[str] = []
    idx = start + 2
    while idx < len(lines) and lines[idx].lstrip().startswith("|"):
        row = _split_table_row(lines[idx])
        padded = row + [""] * max(0, col_count - len(row))
        cells_html = "".join(
            f'<td style="text-align:{alignments[c] if c < len(alignments) else "left"}">'
            f"{inline.format(padded[c])}</td>"
            for c in range(col_count)
        )
        rows_html.append(f"<tr>{cells_html}</tr>")
        idx += 1
    table_html = (
        '<div class="table-wrap"><table class="data-table">'
        f"<thead><tr>{head_cells}</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )
    return table_html, idx


def _consume_indented_blockquote(
    lines: list[str],
    start: int,
    base_indent: int,
    inline: _InlineRenderer,
    seen_slugs: dict[str, int],
) -> tuple[str, int]:
    quote_lines: list[str] = []
    idx = start
    while idx < len(lines):
        qm = _BLOCKQUOTE_RE.match(lines[idx])
        ci = len(lines[idx].expandtabs(4)) - len(lines[idx].lstrip())
        if qm is None or ci <= base_indent:
            break
        quote_lines.append(qm.group(1))
        idx += 1
    cls = _callout_class(quote_lines)
    return f'<blockquote class="{cls}">{_render_simple_blocks(quote_lines, inline, seen_slugs)}</blockquote>', idx


def _consume_list_item_body(
    lines: list[str],
    start: int,
    base_indent: int,
    lead_text: str,
    inline: _InlineRenderer,
    seen_slugs: dict[str, int],
) -> tuple[str, int]:
    text_parts = [lead_text]
    children: list[str] = []
    idx = start
    while idx < len(lines) and lines[idx].strip():
        raw_child = lines[idx]
        child_indent = len(raw_child.expandtabs(4)) - len(raw_child.lstrip())
        sub_item = _LIST_ITEM_RE.match(raw_child)
        if sub_item is not None and len(sub_item.group(1).expandtabs(4)) > base_indent:
            sub_html, idx = _consume_list(lines, idx, inline, seen_slugs)
            children.append(sub_html)
            continue
        if child_indent > base_indent and _BLOCKQUOTE_RE.match(raw_child) is not None:
            q_html, idx = _consume_indented_blockquote(lines, idx, base_indent, inline, seen_slugs)
            children.append(q_html)
            continue
        if child_indent > base_indent and sub_item is None:
            text_parts.append(raw_child.strip())
            idx += 1
            continue
        break
    lead = inline.format(" ".join(part for part in text_parts if part))
    return f"<li>{lead}{''.join(children)}</li>", idx


def _consume_list(
    lines: list[str],
    start: int,
    inline: _InlineRenderer,
    seen_slugs: dict[str, int],
) -> tuple[str, int]:
    first = _LIST_ITEM_RE.match(lines[start])
    assert first is not None
    base_indent = len(first.group(1).expandtabs(4))
    ordered = first.group(2).endswith(".")
    start_num = int(first.group(2)[:-1]) if ordered else 1
    items: list[str] = []
    idx = start

    while idx < len(lines):
        if not lines[idx].strip():
            peek = idx + 1
            while peek < len(lines) and not lines[peek].strip():
                peek += 1
            next_m = _LIST_ITEM_RE.match(lines[peek]) if peek < len(lines) else None
            if (
                next_m is None
                or len(next_m.group(1).expandtabs(4)) != base_indent
                or next_m.group(2).endswith(".") != ordered
            ):
                break
            idx = peek
        match = _LIST_ITEM_RE.match(lines[idx])
        if (
            match is None
            or len(match.group(1).expandtabs(4)) != base_indent
            or match.group(2).endswith(".") != ordered
        ):
            break
        item_html, idx = _consume_list_item_body(
            lines, idx + 1, base_indent, match.group(3).strip(), inline, seen_slugs
        )
        items.append(item_html)

    tag = "ol" if ordered else "ul"
    start_attr = f' start="{start_num}"' if ordered and start_num != 1 else ""
    return f"<{tag}{start_attr}>{''.join(items)}</{tag}>", idx


def _try_consume_caption(lines: list[str], start: int, inline: _InlineRenderer) -> tuple[str, int]:
    peek = start
    while peek < len(lines) and not lines[peek].strip():
        peek += 1
    if peek >= len(lines) or _is_block_starter(lines, peek):
        return "", start
    after = peek + 1
    if after < len(lines) and lines[after].strip() and not _is_block_starter(lines, after):
        return "", start
    caption_match = _CAPTION_LINE_RE.match(lines[peek].strip())
    if caption_match is None:
        return "", start
    return f"<figcaption>{inline.format(caption_match.group(1))}</figcaption>", peek + 1


def _consume_paragraph_or_figure(
    lines: list[str],
    start: int,
    inline: _InlineRenderer,
) -> tuple[str, int]:
    para: list[str] = []
    idx = start
    while idx < len(lines) and not _is_block_starter(lines, idx):
        para.append(lines[idx].strip())
        idx += 1
    if para and all(_STANDALONE_IMG_RE.match(item) for item in para):
        images_html = "".join(inline.format(item) for item in para)
        caption_html, idx = _try_consume_caption(lines, idx, inline)
        return f'<figure class="manual-figure">{images_html}{caption_html}</figure>', idx
    return f"<p>{inline.format(' '.join(para))}</p>", idx


def _consume_blockquote(
    lines: list[str],
    start: int,
    inline: _InlineRenderer,
    seen_slugs: dict[str, int],
) -> tuple[str, int]:
    quote_lines: list[str] = []
    idx = start
    while idx < len(lines):
        qm = _BLOCKQUOTE_RE.match(lines[idx])
        if qm is None:
            break
        quote_lines.append(qm.group(1))
        idx += 1
    cls = _callout_class(quote_lines)
    inner = _render_simple_blocks(quote_lines, inline, seen_slugs)
    return f'<blockquote class="{cls}">{inner}</blockquote>', idx


def _format_h3_html(raw_title: str, slug: str, inline: _InlineRenderer) -> str:
    step_match = _STEP_TITLE_RE.match(raw_title)
    if step_match is not None:
        badge = html.escape(step_match.group(1), quote=True)
        rest = inline.format(step_match.group(2).strip())
        return f'<h3 id="{slug}"><span class="step-badge">{badge}</span>{rest}</h3>'
    return f'<h3 id="{slug}">{inline.format(raw_title)}</h3>'


def _render_simple_blocks(
    lines: list[str],
    inline: _InlineRenderer,
    seen_slugs: dict[str, int],
) -> str:
    blocks: list[str] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue
        if _FENCE_RE.match(line):
            block, idx = _consume_fence(lines, idx)
        elif _HR_RE.match(line):
            block, idx = "<hr />", idx + 1
        elif (heading := _HEADING_RE.match(line)) is not None:
            level = len(heading.group(1))
            raw_title = heading.group(2).strip()
            slug = slugify_heading(raw_title, seen_slugs)
            block = (
                _format_h3_html(raw_title, slug, inline)
                if level == 3
                else f'<h{level} id="{slug}">{inline.format(raw_title)}</h{level}>'
            )
            idx += 1
        elif _BLOCKQUOTE_RE.match(line):
            block, idx = _consume_blockquote(lines, idx, inline, seen_slugs)
        elif _is_table_start(lines, idx):
            block, idx = _consume_table(lines, idx, inline)
        elif _LIST_ITEM_RE.match(line):
            block, idx = _consume_list(lines, idx, inline, seen_slugs)
        else:
            block, idx = _consume_paragraph_or_figure(lines, idx, inline)
        blocks.append(block)
    return "\n".join(blocks)


# ============================================================
# Structured Editorial Manual Layout (Cover, TOC, Sidebar, Footer)
# ============================================================


def _has_editorial_manual_structure(lines: list[str]) -> bool:
    """Detect multi-chapter manuals with an explicit Indice/Sommario section."""
    h2_count = 0
    has_toc = False
    for line in lines:
        if _FENCE_RE.match(line):
            continue
        match = _HEADING_RE.match(line)
        if match is not None and len(match.group(1)) == 2:
            title_low = match.group(2).strip().lower()
            if title_low in ("indice", "sommario"):
                has_toc = True
            else:
                h2_count += 1
    return has_toc and h2_count >= 2


def _parse_manual_chapters(
    lines: list[str],
    inline: _InlineRenderer,
) -> tuple[str, list[str], list[str], str, list[ChapterSection]]:
    """Split a full manual into cover metadata, TOC slug, and structured chapters."""
    seen_slugs: dict[str, int] = {}
    doc_title = "Manuale utente"
    cover_leads: list[str] = []
    cover_notes: list[str] = []
    toc_slug = "indice"
    chapters: list[ChapterSection] = []
    current: ChapterSection | None = None
    in_toc = False
    part_idx = 1
    part_label = "Parte I · Guida Operatore"
    pending_part_title: str | None = None
    pending_part_notes: list[str] = []

    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue
        heading = _HEADING_RE.match(line)
        if heading is not None:
            level = len(heading.group(1))
            raw_title = heading.group(2).strip()
            if level == 1 and current is None and not in_toc:
                slugify_heading(raw_title, seen_slugs)
                doc_title = _plain_heading_text(raw_title)
                idx += 1
                continue
            if level == 2:
                slug = slugify_heading(raw_title, seen_slugs)
                if raw_title.lower() in ("indice", "sommario"):
                    toc_slug = slug
                    in_toc = True
                    idx += 1
                    continue
                in_toc = False
                if raw_title.startswith(("Parte I:", "Parte II:")):
                    part_idx = 1 if raw_title.startswith("Parte I:") else 2
                    part_label = (
                        "Parte I · Guida Operatore"
                        if part_idx == 1
                        else "Parte II · Supporto IT & Dev"
                    )
                    pending_part_title = _plain_heading_text(raw_title)
                    pending_part_notes = []
                    idx += 1
                    continue
                num_m = _CHAPTER_NUM_RE.match(_plain_heading_text(raw_title))
                if num_m is None and current is not None:
                    current.subsections.append(
                        SubSectionNav(
                            slug=slug,
                            raw_title=raw_title,
                            short_title=_compact_nav_label(raw_title, max_chars=33),
                        )
                    )
                    current.blocks_html.append(f'<h3 id="{slug}">{inline.format(raw_title)}</h3>')
                    idx += 1
                    continue
                badge = f"{int(num_m.group(1)):02d}" if num_m else "§"
                current = ChapterSection(
                    slug=slug,
                    raw_title=raw_title,
                    title_html=inline.format(raw_title),
                    short_title=_compact_nav_label(raw_title),
                    number_badge=badge,
                    part_index=part_idx,
                    part_label=part_label,
                    part_banner_title=pending_part_title,
                    part_banner_notes=list(pending_part_notes),
                )
                pending_part_title = None
                pending_part_notes.clear()
                chapters.append(current)
                idx += 1
                continue
            if in_toc:
                idx += 1
                continue
            if level == 3 and current is not None:
                slug = slugify_heading(raw_title, seen_slugs)
                current.subsections.append(
                    SubSectionNav(
                        slug=slug,
                        raw_title=raw_title,
                        short_title=_compact_nav_label(raw_title, max_chars=33),
                    )
                )
                current.blocks_html.append(_format_h3_html(raw_title, slug, inline))
                idx += 1
                continue
            slug = slugify_heading(raw_title, seen_slugs)
            if current is not None:
                current.blocks_html.append(f'<h{level} id="{slug}">{inline.format(raw_title)}</h{level}>')
            idx += 1
            continue

        if in_toc:
            idx += 1
            continue
        if _HR_RE.match(line):
            if current is not None:
                current.blocks_html.append("<hr />")
            idx += 1
            continue
        if _FENCE_RE.match(line):
            block, idx = _consume_fence(lines, idx)
        elif _BLOCKQUOTE_RE.match(line):
            block, idx = _consume_blockquote(lines, idx, inline, seen_slugs)
        elif _is_table_start(lines, idx):
            block, idx = _consume_table(lines, idx, inline)
        elif _LIST_ITEM_RE.match(line):
            block, idx = _consume_list(lines, idx, inline, seen_slugs)
        else:
            block, idx = _consume_paragraph_or_figure(lines, idx, inline)

        if pending_part_title is not None:
            pending_part_notes.append(block)
        elif current is None:
            if block.startswith("<blockquote"):
                cover_notes.append(block)
            else:
                cover_leads.append(block)
        else:
            current.blocks_html.append(block)

    return doc_title, cover_leads, cover_notes, toc_slug, chapters


def _render_cover_page(
    doc_title: str,
    cover_leads: list[str],
    cover_notes: list[str],
    toc_slug: str,
    chapters: list[ChapterSection],
) -> str:
    part1_first = next((c for c in chapters if c.part_index == 1), chapters[0])
    part2_first = next((c for c in chapters if c.part_index == 2), None)
    cards = [
        '<div class="cover-card">'
        '<div class="cover-card-tag">Parte I · Operatività quotidiana</div>'
        '<div class="cover-card-title">Guida per l&#x27;operatore (Edge Agent)</div>'
        '<p class="cover-card-desc">Avvio rapido, cattura dello schermo dal vivo, guida alla pratica PEF, '
        "revisione celle e bozze, gestione coda, esportazione Excel e FAQ. Nessuna configurazione richiesta.</p>"
        f'<a class="cover-card-link" href="#{part1_first.slug}">Vai alla Parte I &rarr;</a>'
        "</div>"
    ]
    if part2_first is not None:
        cards.append(
            '<div class="cover-card is-tech">'
            '<div class="cover-card-tag">Parte II · Riferimento tecnico &amp; IT</div>'
            '<div class="cover-card-title">Supporto IT, analisti e sviluppatori</div>'
            '<p class="cover-card-desc">Struttura del pacchetto portable offline, parametri postazione, '
            "recupero d&#x27;emergenza DPAPI, GUI desktop Tkinter da file e CLI batch.</p>"
            f'<a class="cover-card-link" href="#{part2_first.slug}">Vai alla Parte II &rarr;</a>'
            "</div>"
        )
    facts_html = (
        '<div class="cover-facts">'
        '<div class="cover-fact"><div class="cover-fact-label">Avvia / Pausa cattura</div>'
        '<div class="cover-fact-val"><kbd>F9</kbd></div></div>'
        '<div class="cover-fact"><div class="cover-fact-label">Esporta file Excel</div>'
        '<div class="cover-fact-val"><kbd>Ctrl+E</kbd></div></div>'
        '<div class="cover-fact"><div class="cover-fact-label">Consultazione rapida</div>'
        f'<div class="cover-fact-val"><a href="#{toc_slug}">Sommario interattivo &rarr;</a></div></div>'
        "</div>"
    )
    return (
        '<section class="cover-page">'
        '<div class="cover-eyebrow">Manuale Utente &amp; Guida Operativa · Edizione Offline</div>'
        '<div class="cover-hero">'
        f"<h1>{html.escape(doc_title, quote=True)}</h1>"
        f'<div class="cover-lead">{"".join(cover_leads)}</div>'
        "</div>"
        f'<div class="cover-grid">{"".join(cards)}</div>'
        f"{facts_html}"
        f'<div class="cover-footer-note">{"".join(cover_notes)}</div>'
        "</section>"
    )


def _render_toc_part(title: str, chapters: list[ChapterSection], *, is_tech: bool) -> str:
    if not chapters:
        return ""
    cls = "toc-part is-tech" if is_tech else "toc-part"
    rows: list[str] = []
    for chap in chapters:
        clean_title = html.escape(_plain_heading_text(chap.raw_title), quote=True)
        subs_html = ""
        if chap.subsections:
            sub_links = "".join(
                f'<a class="toc-sub-link" href="#{sub.slug}">'
                f"{html.escape(_plain_heading_text(sub.raw_title), quote=True)}</a>"
                for sub in chap.subsections
            )
            subs_html = f'<div class="toc-subs">{sub_links}</div>'
        rows.append(
            '<div class="toc-chap-block">'
            f'<a class="toc-chap-row" href="#{chap.slug}">'
            f'<span class="toc-num">{html.escape(chap.number_badge)}</span>'
            f"<span>{clean_title}</span>"
            '<span class="toc-dots"></span>'
            '<span class="toc-go">Vai &rarr;</span>'
            f"</a>{subs_html}</div>"
        )
    return (
        f'<div class="{cls}">'
        f'<div class="toc-part-head">{html.escape(title)}</div>'
        f'{"".join(rows)}</div>'
    )


def _render_toc_page(toc_slug: str, chapters: list[ChapterSection]) -> str:
    part1 = [c for c in chapters if c.part_index == 1]
    part2 = [c for c in chapters if c.part_index == 2]
    alias = '<span id="sommario"></span>' if toc_slug != "sommario" else ""
    return (
        f'<section class="toc-page" id="{toc_slug}">{alias}'
        '<div class="toc-header">'
        "<h2>Sommario navigabile</h2>"
        '<span class="toc-hint">Clicca su un capitolo o usa la barra laterale sinistra in ogni pagina</span>'
        "</div>"
        + _render_toc_part("Parte I — Guida per l'operatore (BPER Edge Agent)", part1, is_tech=False)
        + _render_toc_part(
            "Parte II — Appendice per supporto IT, analisti e sviluppatori", part2, is_tech=True
        )
        + "</section>"
    )


def _render_sidebar_for_chapter(
    active_index: int,
    chapters: list[ChapterSection],
) -> str:
    active = chapters[active_index]
    total = len(chapters)
    pos_main = f"Capitolo {active_index + 1} di {total}"
    pos_sub = active.part_label
    groups: list[tuple[str, list[ChapterSection]]] = [
        ("Parte I · Operatore", [c for c in chapters if c.part_index == 1]),
        ("Parte II · IT & Sviluppo", [c for c in chapters if c.part_index == 2]),
    ]
    parts_html: list[str] = [
        '<div class="sb-pos-card">'
        '<div class="sb-pos-label">Posizione attuale</div>'
        f'<div class="sb-pos-value">{html.escape(pos_main)}</div>'
        f'<div class="sb-pos-sub">{html.escape(pos_sub)}</div>'
        "</div>"
    ]
    for group_title, items in groups:
        if not items:
            continue
        parts_html.append(f'<div class="sb-group-title">{html.escape(group_title)}</div>')
        for chap in items:
            is_cur = chap.slug == active.slug
            cls = "sb-chap is-active" if is_cur else "sb-chap"
            parts_html.append(
                f'<a class="{cls}" href="#{chap.slug}">{html.escape(chap.short_title)}</a>'
            )
            if is_cur and chap.subsections:
                subs = "".join(
                    f'<a class="sb-sub" href="#{sub.slug}">{html.escape(sub.short_title)}</a>'
                    for sub in chap.subsections
                )
                parts_html.append(f'<div class="sb-subs">{subs}</div>')
    return f'<nav class="page-sidebar" aria-label="Navigazione manuale">{"".join(parts_html)}</nav>'


def _render_chapter_shell(
    index: int,
    chapters: list[ChapterSection],
    toc_slug: str,
) -> str:
    chap = chapters[index]
    is_tech = chap.part_index == 2
    part_cls = "topbar-part is-tech" if is_tech else "topbar-part"
    part_short = "Parte II · IT & Dev" if is_tech else "Parte I · Operatore"
    sidebar_html = _render_sidebar_for_chapter(index, chapters)
    topbar_html = (
        '<div class="topbar">'
        '<div class="topbar-crumb">'
        f'<span class="{part_cls}">{part_short}</span>'
        "<span>&rsaquo;</span>"
        f'<span class="topbar-chap">{html.escape(_plain_heading_text(chap.raw_title))}</span>'
        "</div>"
        f'<a class="topbar-toc" href="#{toc_slug}">&uarr; Sommario</a>'
        "</div>"
    )
    banner_html = ""
    if chap.part_banner_title:
        b_cls = "part-intro-banner is-tech" if is_tech else "part-intro-banner"
        banner_html = (
            f'<div class="{b_cls}">'
            f'<p class="part-intro-title">{html.escape(chap.part_banner_title)}</p>'
            f"</div>{''.join(chap.part_banner_notes)}"
        )
    eyebrow = (
        f"Capitolo {chap.number_badge} · {chap.part_label}"
        if chap.number_badge != "§"
        else chap.part_label
    )
    body_blocks = list(chap.blocks_html)
    while body_blocks and body_blocks[-1] == "<hr />":
        body_blocks.pop()

    prev_html = (
        f'<a class="chap-nav-link" href="#{chapters[index - 1].slug}">'
        f"&larr; {html.escape(chapters[index - 1].short_title)}</a>"
        if index > 0
        else '<span class="chap-nav-empty">Inizio guida</span>'
    )
    next_html = (
        f'<a class="chap-nav-link" href="#{chapters[index + 1].slug}">'
        f"{html.escape(chapters[index + 1].short_title)} &rarr;</a>"
        if index + 1 < len(chapters)
        else '<span class="chap-nav-empty">Fine manuale</span>'
    )
    bottom_nav = (
        '<div class="chapter-bottom-nav">'
        f"{prev_html}"
        f'<a class="chap-nav-link" href="#{toc_slug}">&uarr; Torna al sommario</a>'
        f"{next_html}"
        "</div>"
    )
    joined_blocks = "\n".join(body_blocks)
    return (
        '<table class="chapter-shell">'
        '<thead><tr><th class="chapter-chrome-cell">'
        f"{topbar_html}{sidebar_html}"
        "</th></tr></thead>"
        '<tbody><tr><td class="chapter-main">'
        f"{banner_html}"
        '<div class="chap-header-group">'
        f'<div class="chap-eyebrow">{html.escape(eyebrow)}</div>'
        f'<h2 id="{chap.slug}">{chap.title_html}</h2>'
        "</div>"
        f"{joined_blocks}"
        f"{bottom_nav}"
        "</td></tr></tbody></table>"
    )


def render_markdown_document(markdown_text: str, config: RenderConfig) -> str:
    """Convert a Markdown manual into a standalone HTML5 page ready for PDF printing."""
    normalized = markdown_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    inline = _InlineRenderer(config)

    if _has_editorial_manual_structure(lines):
        doc_title, leads, notes, toc_slug, chapters = _parse_manual_chapters(lines, inline)
        parts = [
            _render_cover_page(doc_title, leads, notes, toc_slug, chapters),
            _render_toc_page(toc_slug, chapters),
            *(_render_chapter_shell(i, chapters, toc_slug) for i in range(len(chapters))),
        ]
        body_html = "\n".join(parts)
        title = doc_title
    else:
        title = config.title
        for line in lines:
            heading = _HEADING_RE.match(line)
            if heading is not None and len(heading.group(1)) == 1:
                title = _plain_heading_text(heading.group(2))
                break
        body_html = _render_simple_blocks(lines, inline, seen_slugs={})

    escaped_title = html.escape(title, quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="it">\n'
        "<head>\n"
        '  <meta charset="utf-8" />\n'
        f"  <title>{escaped_title}</title>\n"
        f"  <style>{_PRINT_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        f'  <main class="manual">\n{body_html}\n  </main>\n'
        "</body>\n"
        "</html>\n"
    )


# ============================================================
# Headless Browser Discovery & Drive-Local PDF Export
# ============================================================


def find_pdf_browser(explicit: Path | None = None) -> Path:
    """Locate Microsoft Edge or Google Chrome for headless PDF printing."""
    override = explicit or (Path(os.environ[BROWSER_ENV_VAR]) if os.environ.get(BROWSER_ENV_VAR) else None)
    if override is not None:
        resolved = override.expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Configured PDF browser does not exist: {resolved}")
        return resolved

    for command in ("msedge", "msedge.exe", "google-chrome", "chrome", "chrome.exe", "chromium", "chromium-browser"):
        found = shutil.which(command)
        if found:
            return Path(found).resolve()

    program_roots = [
        os.environ.get("ProgramFiles"),
        os.environ.get("ProgramFiles(x86)"),
        r"C:\Program Files",
        r"C:\Program Files (x86)",
    ]
    relative_candidates = (
        Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
        Path("Google") / "Chrome" / "Application" / "chrome.exe",
    )
    for root in program_roots:
        if not root:
            continue
        for rel in relative_candidates:
            candidate = Path(root) / rel
            if candidate.is_file():
                return candidate.resolve()

    raise ManualPdfExportError(
        f"No headless Chromium browser (Edge or Chrome) found; set {BROWSER_ENV_VAR} to the executable path."
    )


def _remove_staging_dir(directory: Path) -> None:
    for attempt in range(6):
        if not directory.exists():
            return
        shutil.rmtree(directory, ignore_errors=attempt < 5)
        if not directory.exists():
            return
        time.sleep(0.1)


def _build_browser_command(
    browser_exe: Path,
    html_path: Path,
    staged_pdf: Path,
    profile_dir: Path,
    cache_dir: Path,
    tmp_dir: Path,
) -> tuple[list[str], dict[str, str]]:
    env = os.environ.copy()
    env["TMP"] = str(tmp_dir)
    env["TEMP"] = str(tmp_dir)
    env["TMPDIR"] = str(tmp_dir)
    env["LOCALAPPDATA"] = str(profile_dir)
    env["APPDATA"] = str(profile_dir)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    command = [
        str(browser_exe),
        "--headless",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-sync",
        "--disable-background-networking",
        "--disable-component-update",
        "--no-pdf-header-footer",
        "--generate-pdf-document-outline",
        f"--user-data-dir={profile_dir}",
        f"--disk-cache-dir={cache_dir}",
        f"--crash-dumps-dir={tmp_dir}",
        f"--print-to-pdf={staged_pdf}",
        html_path.as_uri(),
    ]
    return command, env


def render_html_to_pdf(
    html_document: str,
    destination: Path,
    *,
    browser: Path | None = None,
    staging_parent: Path | None = None,
    timeout_seconds: int = 120,
) -> Path:
    """Print standalone HTML to ``destination`` keeping all temp/profile directories on the target drive."""
    browser_exe = find_pdf_browser(browser)
    target = destination.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    work_root = staging_parent.resolve() if staging_parent is not None else target.parent
    work_root.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(prefix=".manual-pdf-", dir=work_root))
    try:
        profile_dir, cache_dir, tmp_dir = staging / "profile", staging / "cache", staging / "tmp"
        for folder in (profile_dir, cache_dir, tmp_dir):
            folder.mkdir(parents=True, exist_ok=True)
        html_path, staged_pdf = staging / "manual.html", staging / "manual.pdf"
        html_path.write_text(html_document, encoding="utf-8")
        command, env = _build_browser_command(
            browser_exe, html_path, staged_pdf, profile_dir, cache_dir, tmp_dir
        )
        completed = subprocess.run(
            command, env=env, capture_output=True, text=True, timeout=timeout_seconds, check=False
        )
        if not staged_pdf.is_file() or staged_pdf.stat().st_size == 0:
            stderr_tail = (completed.stderr or "").strip()[-600:]
            raise ManualPdfExportError(
                f"Headless PDF export produced no file (exit {completed.returncode}): {stderr_tail}"
            )
        with staged_pdf.open("rb") as handle:
            magic = handle.read(5)
        if magic != b"%PDF-":
            raise ManualPdfExportError(f"Generated file is not a valid PDF (header={magic!r})")
        os.replace(staged_pdf, target)
    finally:
        _remove_staging_dir(staging)
    return target


def export_user_manual_pdf(
    destination: Path = DEFAULT_OUTPUT,
    *,
    source: Path = DEFAULT_SOURCE,
    allowed_root: Path = ROOT,
    browser: Path | None = None,
    html_output: Path | None = None,
    staging_parent: Path | None = None,
) -> Path:
    """Convert ``source`` Markdown manual into a verified PDF at ``destination``."""
    resolved_source = source.resolve()
    if not resolved_source.is_file():
        raise FileNotFoundError(f"Markdown manual not found: {resolved_source}")
    markdown_text = resolved_source.read_text(encoding="utf-8")
    config = RenderConfig(base_dir=resolved_source.parent, allowed_root=allowed_root.resolve())
    html_document = render_markdown_document(markdown_text, config)
    if html_output is not None:
        resolved_html = html_output.resolve()
        resolved_html.parent.mkdir(parents=True, exist_ok=True)
        resolved_html.write_text(html_document, encoding="utf-8")
    return render_html_to_pdf(
        html_document,
        destination,
        browser=browser,
        staging_parent=staging_parent,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "destination",
        nargs="?",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Destination PDF path (default: {DEFAULT_OUTPUT.relative_to(ROOT)})",
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="Input Markdown manual path")
    parser.add_argument(
        "--browser",
        type=Path,
        default=None,
        help=f"Explicit path to Edge/Chrome executable (overrides {BROWSER_ENV_VAR})",
    )
    parser.add_argument(
        "--html-out",
        type=Path,
        default=None,
        help="Optional path to also save the standalone intermediate HTML",
    )
    args = parser.parse_args(argv)
    written = export_user_manual_pdf(
        args.destination,
        source=args.source,
        browser=args.browser,
        html_output=args.html_out,
    )
    sys.stdout.write(f"[OK] Manuale utente PDF: {written}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
