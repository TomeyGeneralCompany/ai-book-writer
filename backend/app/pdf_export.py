"""Zero-dependency Print-Ready Trade Book PDF 1.4 Typesetter (6x9 in, Times Serif).

Generates publication-ready PDFs offline with zero cloud calls and zero native dependencies:
- 6x9 inch trade-book geometry (432 x 648 pt) with balanced print margins
- Title Page + Copyright / Colophon Page
- Continuous Numbered Paragraphs ([1], [2], [3]...) by default, or Chapter breaks
- Running headers, hairline rule, and centered page numbers
- Back-matter Notes & Sources compiled from the LOTUS Evidence Archive
"""
from __future__ import annotations

import datetime
import re
from typing import Any, Dict, List, Tuple

# 6 x 9 inch standard trade book (in PDF points: 72 pt/in)
PAGE_W = 432.0
PAGE_H = 648.0
MARGIN_L = 54.0   # 0.75 in
MARGIN_R = 54.0   # 0.75 in
MARGIN_T = 60.0
MARGIN_B = 56.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R  # 324 pt

# Approximate glyph width ratios (em fractions) for Adobe standard Times-Roman
_NARROW = set("ijlftI1.,;:'!|()[]` ")
_WIDE = set("mwMWGOQ@#%&")
_MED_WIDE = set("ABCDEFHKNPRUVXYZ023456789")

# Clean WinAnsi mapping for common Unicode punctuation
_UNICODE_TO_WINANSI = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": " -- ",
    "\u2026": "...",
    "\u00a0": " ",
    "\u2022": "*",
    "\u00b7": " - ",
    "\u00a7": "\xa7",  # section sign § in WinAnsi
    "\u00a9": "\xa9",  # copyright © in WinAnsi
}


def _to_winansi_text(text: str) -> str:
    out = text or ""
    for k, v in _UNICODE_TO_WINANSI.items():
        if k in out:
            out = out.replace(k, v)
    # Encode strictly to latin-1 / WinAnsi-safe range
    safe_chars: List[str] = []
    for ch in out:
        code = ord(ch)
        if 32 <= code <= 126 or code in (0xA7, 0xA9, 0xAB, 0xBB, 0xC0, 0xC9, 0xE0, 0xE1, 0xE4, 0xE8, 0xE9, 0xEB, 0xED, 0xEF, 0xF1, 0xF3, 0xF6, 0xFA, 0xFC):
            safe_chars.append(ch)
        elif ch in ("\n", "\r", "\t"):
            safe_chars.append(" ")
        else:
            safe_chars.append(" ")
    return re.sub(r"[ \t]+", " ", "".join(safe_chars)).strip()


def _pdf_escape(text: str) -> bytes:
    """Encode WinAnsi text as a PDF literal string inside parentheses."""
    raw = text.encode("latin-1", errors="replace")
    buf = bytearray(b"(")
    for b in raw:
        if b in (ord("\\"), ord("("), ord(")")):
            buf.append(ord("\\"))
            buf.append(b)
        elif b < 32 or b > 126:
            buf.extend(f"\\{b:03o}".encode("ascii"))
        else:
            buf.append(b)
    buf.append(ord(")"))
    return bytes(buf)


def _estimate_width(text: str, font_size: float, bold: bool = False) -> float:
    scale = 1.05 if bold else 1.0
    total = 0.0
    for ch in text:
        if ch in _NARROW:
            total += 0.29
        elif ch in _WIDE:
            total += 0.78
        elif ch in _MED_WIDE:
            total += 0.66
        else:
            total += 0.48
    return total * font_size * scale


def _wrap_text(text: str, max_width: float, font_size: float, *, bold: bool = False, first_line_indent: float = 0.0) -> List[str]:
    clean = _to_winansi_text(text)
    if not clean:
        return []
    words = clean.split(" ")
    lines: List[str] = []
    cur = ""
    limit = max(60.0, max_width - first_line_indent)
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if _estimate_width(cand, font_size, bold=bold) <= limit:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                limit = max_width
                cur = w
            else:
                # Hard-split unusually long token
                lines.append(w)
                limit = max_width
                cur = ""
    if cur:
        lines.append(cur)
    return lines


class _PdfCanvas:
    """Minimal pure-Python PDF 1.4 document builder with Type1 Times fonts."""

    def __init__(self, *, title: str, author: str) -> None:
        self.title = _to_winansi_text(title)
        self.author = _to_winansi_text(author)
        self.pages: List[List[bytes]] = []
        self._cur: List[bytes] = []

    def new_page(self) -> None:
        if self._cur:
            self.pages.append(self._cur)
        self._cur = []

    def draw_text(self, x: float, y: float, text: str, *, font: str = "F1", size: float = 11.0, gray: float = 0.0) -> None:
        clean = _to_winansi_text(text)
        if not clean:
            return
        cmd = (
            f"BT {gray:.2f} g /{font} {size:.2f} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm ".encode("ascii")
            + _pdf_escape(clean)
            + b" Tj ET"
        )
        self._cur.append(cmd)

    def draw_centered(self, y: float, text: str, *, font: str = "F1", size: float = 11.0, bold: bool = False, gray: float = 0.0) -> None:
        clean = _to_winansi_text(text)
        if not clean:
            return
        w = _estimate_width(clean, size, bold=bold)
        x = max(MARGIN_L, (PAGE_W - w) / 2.0)
        self.draw_text(x, y, clean, font=font, size=size, gray=gray)

    def draw_rule(self, x1: float, y: float, x2: float, *, width: float = 0.5, gray: float = 0.65) -> None:
        cmd = f"q {gray:.2f} G {width:.2f} w {x1:.2f} {y:.2f} m {x2:.2f} {y:.2f} l S Q".encode("ascii")
        self._cur.append(cmd)

    def build_bytes(self) -> bytes:
        if self._cur:
            self.pages.append(self._cur)
            self._cur = []
        if not self.pages:
            self.pages.append([])

        objects: List[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        # Reserve catalog (1) and pages (2) placeholders
        add_obj(b"")  # 1: Catalog
        add_obj(b"")  # 2: Pages

        # Fonts: F1=Times-Roman, F2=Times-Bold, F3=Times-Italic
        f1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Times-Roman /Encoding /WinAnsiEncoding >>")
        f2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Times-Bold /Encoding /WinAnsiEncoding >>")
        f3_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Times-Italic /Encoding /WinAnsiEncoding >>")
        resources_str = f"<< /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R /F3 {f3_id} 0 R >> >>".encode("ascii")

        page_ids: List[int] = []
        for cmds in self.pages:
            stream_data = b"\n".join(cmds) + b"\n"
            content_id = add_obj(
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii") + stream_data + b"endstream"
            )
            page_id = add_obj(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.0f} {PAGE_H:.0f}] /Resources ".encode("ascii")
                + resources_str
                + f" /Contents {content_id} 0 R >>".encode("ascii")
            )
            page_ids.append(page_id)

        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
        objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"

        info_id = add_obj(
            b"<< /Title "
            + _pdf_escape(self.title)
            + b" /Author "
            + _pdf_escape(self.author)
            + b" /Creator "
            + _pdf_escape("Tomey General Company Book Studio")
            + b" >>"
        )

        # Serialize PDF with exact byte-offset xref table
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: List[int] = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {info_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
                "ascii"
            )
        )
        return bytes(out)


def render_manuscript_pdf(manuscript: Dict[str, Any]) -> bytes:
    """Render an assembled manuscript dict (from BookLedgerStore.assemble_manuscript) into print-ready PDF bytes."""
    title = str(manuscript.get("title") or "Untitled Manuscript").strip()
    author = str(manuscript.get("author_name") or "Isaiz James Tomey").strip()
    genre = str(manuscript.get("genre") or "").strip()
    structure_mode = str(manuscript.get("structure_mode") or "numbered_paragraphs")
    total_words = int(manuscript.get("total_words") or 0)
    para_count = int(manuscript.get("paragraph_count") or 0)
    paragraphs: List[Dict[str, Any]] = list(manuscript.get("paragraphs") or [])
    citations: List[Dict[str, Any]] = list(manuscript.get("citations") or [])
    sources: List[Dict[str, Any]] = list(manuscript.get("sources") or [])
    year = datetime.datetime.now().year

    pdf = _PdfCanvas(title=title, author=author)

    # ------------------------------------------------------------------
    # Page 1: Title Page
    # ------------------------------------------------------------------
    pdf.new_page()
    y = PAGE_H - 175.0
    title_lines = _wrap_text(title.upper(), CONTENT_W - 20.0, 19.0, bold=True)
    for tl in title_lines:
        pdf.draw_centered(y, tl, font="F2", size=19.0, bold=True)
        y -= 26.0
    y -= 10.0
    pdf.draw_rule(MARGIN_L + 70.0, y, PAGE_W - MARGIN_R - 70.0, width=0.8, gray=0.25)
    y -= 28.0
    if genre:
        pdf.draw_centered(y, genre, font="F3", size=11.5, gray=0.25)
        y -= 36.0
    pdf.draw_centered(y, f"By {author}", font="F1", size=13.0)
    pdf.draw_centered(MARGIN_B + 32.0, "TOMEY GENERAL COMPANY, LLC", font="F2", size=9.5, bold=True, gray=0.2)
    pdf.draw_centered(MARGIN_B + 18.0, str(year), font="F1", size=9.0, gray=0.35)

    # ------------------------------------------------------------------
    # Page 2: Copyright & Colophon Page
    # ------------------------------------------------------------------
    pdf.new_page()
    cy = PAGE_H - 130.0
    struct_label = (
        f"Continuous Numbered Paragraphs ({para_count} paragraphs)"
        if structure_mode == "numbered_paragraphs"
        else f"Chaptered Edition ({para_count} paragraphs)"
    )
    colophon = [
        (title, "F2", 10.5),
        (f"By {author}", "F1", 10.0),
        ("", "F1", 10.0),
        (f"Copyright \xa9 {year} Tomey General Company LLC.", "F1", 9.5),
        ("All rights reserved.", "F1", 9.5),
        ("", "F1", 9.5),
        (
            "This work is the intellectual property of Tomey General Company LLC. No portion of this publication "
            "may be reproduced, stored in a retrieval system, or transmitted without written permission, except "
            "for brief quotations embodied in critical reviews and scholarly citations.",
            "F1",
            9.0,
        ),
        ("", "F1", 9.0),
        (f"Field: {genre or 'General'}", "F1", 9.0),
        (f"Structure: {struct_label}", "F1", 9.0),
        (f"Length: {total_words:,} words", "F1", 9.0),
        ("Typeset locally by Tomey General Company Book Studio.", "F3", 9.0),
    ]
    for txt, font, sz in colophon:
        if not txt:
            cy -= 11.0
            continue
        for ln in _wrap_text(txt, CONTENT_W, sz, bold=(font == "F2")):
            pdf.draw_text(MARGIN_L, cy, ln, font=font, size=sz, gray=0.15)
            cy -= sz + 4.0

    # ------------------------------------------------------------------
    # Body Pages
    # ------------------------------------------------------------------
    body_page_num = 0
    cursor_y = 0.0
    body_size = 10.5
    leading = 14.8

    def start_body_page(*, show_header: bool = True) -> None:
        nonlocal body_page_num, cursor_y
        pdf.new_page()
        body_page_num += 1
        if show_header:
            short_title = title if len(title) <= 56 else title[:53].rstrip() + "..."
            pdf.draw_centered(PAGE_H - 36.0, short_title, font="F3", size=8.5, gray=0.35)
            pdf.draw_rule(MARGIN_L, PAGE_H - 43.0, PAGE_W - MARGIN_R, width=0.4, gray=0.7)
        pdf.draw_centered(MARGIN_B - 22.0, str(body_page_num), font="F1", size=9.0, gray=0.25)
        cursor_y = PAGE_H - MARGIN_T

    def ensure_space(needed_pt: float) -> None:
        if body_page_num == 0 or cursor_y - needed_pt < MARGIN_B:
            start_body_page(show_header=True)

    if not paragraphs:
        start_body_page(show_header=False)
        pdf.draw_centered(PAGE_H - 180.0, "No committed beats yet. Draft beats to populate this manuscript.", font="F3", size=11.0, gray=0.3)
    elif structure_mode == "numbered_paragraphs":
        start_body_page(show_header=False)
        # Opening manuscript title bar above paragraph [1]
        for tl in _wrap_text(title, CONTENT_W, 14.0, bold=True):
            pdf.draw_centered(cursor_y, tl, font="F2", size=14.0, bold=True)
            cursor_y -= 19.0
        cursor_y -= 8.0
        pdf.draw_rule(MARGIN_L + 90.0, cursor_y, PAGE_W - MARGIN_R - 90.0, width=0.6, gray=0.4)
        cursor_y -= 22.0

        for p in paragraphs:
            marker = str(p.get("marker") or f"[{p.get('number', 1)}]").strip()
            body_text = str(p.get("text") or "").strip()
            if not body_text:
                continue
            marker_w = _estimate_width(marker + " ", body_size, bold=True)
            lines = _wrap_text(body_text, CONTENT_W, body_size, first_line_indent=marker_w)
            if not lines:
                continue
            # Avoid single-line widow at bottom of page
            ensure_space(leading * min(2, len(lines)) + 6.0)
            for idx, ln in enumerate(lines):
                ensure_space(leading)
                if idx == 0:
                    pdf.draw_text(MARGIN_L, cursor_y, marker, font="F2", size=body_size)
                    pdf.draw_text(MARGIN_L + marker_w, cursor_y, ln, font="F1", size=body_size)
                else:
                    pdf.draw_text(MARGIN_L, cursor_y, ln, font="F1", size=body_size)
                cursor_y -= leading
            cursor_y -= 6.5
    else:
        current_chapter = None
        for p in paragraphs:
            ch = int(p.get("chapter_number") or 1)
            if ch != current_chapter:
                current_chapter = ch
                start_body_page(show_header=False)
                cursor_y -= 26.0
                pdf.draw_centered(cursor_y, f"CHAPTER {ch}", font="F2", size=14.0, bold=True)
                cursor_y -= 14.0
                pdf.draw_rule(MARGIN_L + 110.0, cursor_y, PAGE_W - MARGIN_R - 110.0, width=0.6, gray=0.45)
                cursor_y -= 26.0
            body_text = str(p.get("text") or "").strip()
            if not body_text:
                continue
            indent = 16.0
            lines = _wrap_text(body_text, CONTENT_W, body_size, first_line_indent=indent)
            ensure_space(leading * min(2, len(lines)) + 4.0)
            for idx, ln in enumerate(lines):
                ensure_space(leading)
                x = MARGIN_L + (indent if idx == 0 else 0.0)
                pdf.draw_text(x, cursor_y, ln, font="F1", size=body_size)
                cursor_y -= leading
            cursor_y -= 4.0

    # ------------------------------------------------------------------
    # Back Matter: Compiled Citations & Sources (LOTUS Evidence Archive)
    # ------------------------------------------------------------------
    if citations or sources:
        start_body_page(show_header=False)
        cursor_y -= 16.0
        pdf.draw_centered(cursor_y, "NOTES AND SOURCES", font="F2", size=13.5, bold=True)
        cursor_y -= 12.0
        pdf.draw_rule(MARGIN_L + 95.0, cursor_y, PAGE_W - MARGIN_R - 95.0, width=0.6, gray=0.45)
        cursor_y -= 22.0

        note_size = 9.2
        note_lead = 12.8
        for c in citations:
            entry = f"[{c['number']}] {c['source_name']}"
            if c.get("claim_summary"):
                entry += f" -- {c['claim_summary']}"
            if c.get("verbatim_quote"):
                entry += f' ("{c["verbatim_quote"]}")'
            lines = _wrap_text(entry, CONTENT_W, note_size)
            ensure_space(note_lead * min(2, len(lines)) + 4.0)
            for ln in lines:
                ensure_space(note_lead)
                pdf.draw_text(MARGIN_L, cursor_y, ln, font="F1", size=note_size, gray=0.1)
                cursor_y -= note_lead
            cursor_y -= 4.5

        if sources:
            ensure_space(36.0)
            cursor_y -= 8.0
            pdf.draw_text(MARGIN_L, cursor_y, "SOURCE DOCUMENTS", font="F2", size=10.0)
            cursor_y -= 15.0
            for s in sources:
                line_txt = f"* {s['filename']} ({s['word_count']:,} words, SHA-256: {s['sha256']})"
                for ln in _wrap_text(line_txt, CONTENT_W, note_size):
                    ensure_space(note_lead)
                    pdf.draw_text(MARGIN_L, cursor_y, ln, font="F1", size=note_size, gray=0.1)
                    cursor_y -= note_lead
                cursor_y -= 3.0

    return pdf.build_bytes()
