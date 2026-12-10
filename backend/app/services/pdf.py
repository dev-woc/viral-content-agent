"""PDF rendering (fpdf2, pure Python, no system dependencies).

``render_pdf`` takes a report-payload-shaped dict (see ``services.reports.build_report_payload``)
and returns PDF bytes. Every section tolerates missing/empty/oddly-shaped data and very long text.
"""

from datetime import datetime, timezone
from typing import Any

from fpdf import FPDF
from fpdf.enums import WrapMode, XPos, YPos

MAX_TEXT = 1500  # hard cap per text field so a giant caption cannot blow up the page count
DNA_SECTIONS = ("hook", "format", "emotion", "structure", "cta")


def _txt(v: Any, limit: int = MAX_TEXT) -> str:
    """Coerce to a latin-1-safe string (core PDF fonts) and truncate."""
    s = "" if v is None else str(v)
    s = s.replace("\r", " ").replace("\t", " ")
    s = s.encode("latin-1", "replace").decode("latin-1")
    return s if len(s) <= limit else s[: limit - 3] + "..."


def _num(v: Any, fmt: str = "{:,}") -> str:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "-"
    return fmt.format(v)


def _name(v: Any) -> str:
    return _txt(v).replace("_", " ")


class _Pdf(FPDF):
    def __init__(self, title: str):
        super().__init__(format="A4")
        self.set_auto_page_break(True, margin=15)
        self.set_margins(15, 15, 15)
        self.set_title(title)
        self.set_creator("Viral Content Agent")

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120)
        self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="C")
        self.set_text_color(0)

    def para(self, text: str, size: float = 10, style: str = "", indent: float = 0, h: float = 5) -> None:
        self.set_font("Helvetica", style, size)
        self.set_x(self.l_margin + indent)
        self.multi_cell(
            self.epw - indent, h, _txt(text), wrapmode=WrapMode.CHAR, new_x=XPos.LMARGIN, new_y=YPos.NEXT
        )

    def heading(self, text: str) -> None:
        self.ln(3)
        self.set_font("Helvetica", "B", 13)
        self.set_x(self.l_margin)
        self.multi_cell(self.epw, 7, _txt(text, 200), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(180)
        self.line(self.l_margin, self.get_y(), self.l_margin + self.epw, self.get_y())
        self.ln(2)


def _as_list(v: Any) -> list:
    return v if isinstance(v, list) else []


def _dict(v: Any) -> dict:
    return v if isinstance(v, dict) else {}


def _pattern_label(p: Any) -> str:
    if not isinstance(p, dict):
        return _txt(p, 200)
    for k in ("pattern", "tag", "key", "name", "label", "id"):
        if p.get(k) is not None:
            return _txt(p[k], 200)
    return _txt(p, 200)


def _pattern_detail(p: Any) -> str:
    if not isinstance(p, dict):
        return ""
    parts = []
    for k in ("count", "frequency", "share", "score", "prevalence", "current", "previous", "change"):
        v = p.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            parts.append(f"{k}: {round(v, 3)}")
    return ", ".join(parts)


def _table(pdf: _Pdf, headers: list[str], widths: list[float], rows: list[list[str]]) -> None:
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(230, 230, 235)
    pdf.set_x(pdf.l_margin)
    for h, w in zip(headers, widths):
        pdf.cell(w, 6, h, border=1, fill=True)
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 9)
    for row in rows:
        if pdf.get_y() > pdf.h - 25:
            pdf.add_page()
        pdf.set_x(pdf.l_margin)
        for text, w in zip(row, widths):
            # single-line cells (truncated) keep the layout robust against long text
            max_chars = max(3, int(w / 1.9))
            t = _txt(text, 500)
            if len(t) > max_chars:
                t = t[: max_chars - 3] + "..."
            pdf.cell(w, 6, t, border=1)
        pdf.ln(6)


def render_pdf(data: dict | None, title: str | None = None) -> bytes:
    data = _dict(data)
    meta = _dict(data.get("report"))
    title = _txt(title or data.get("title") or meta.get("name") or "Viral Content Report", 200)
    generated = data.get("generated_at") or datetime.now(timezone.utc).isoformat()

    pdf = _Pdf(title)
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(pdf.epw, 10, title, wrapmode=WrapMode.CHAR, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(100)
    pdf.para(f"Generated at: {_txt(generated, 60)}", size=9)
    pdf.set_text_color(0)

    pdf.heading("Executive summary")
    pdf.para(data.get("exec_summary") or data.get("executive_summary") or "No summary available.")

    top = [_dict(t) for t in _as_list(data.get("top_clips"))]
    pdf.heading("Top clips")
    if not top:
        pdf.para("No clips in this report.", style="I")
    else:
        rows = []
        for i, t in enumerate(top, 1):
            clip = _dict(t.get("clip"))
            rows.append(
                [
                    str(t.get("rank", i)),
                    _txt(clip.get("platform"), 30),
                    _txt(clip.get("author"), 60),
                    _txt(clip.get("caption"), 200),
                    _num(clip.get("views")),
                    _num(t.get("virality_score"), "{:.2f}"),
                ]
            )
        _table(pdf, ["#", "Platform", "Author", "Caption", "Views", "Score"], [9, 22, 30, 79, 22, 18], rows)

    pdf.heading("ContentDNA breakdown")
    any_dna = False
    for i, t in enumerate(top, 1):
        dna = _dict(t.get("dna"))
        if not dna:
            continue
        any_dna = True
        clip = _dict(t.get("clip"))
        pdf.ln(1)
        pdf.para(f"#{t.get('rank', i)}  {_txt(clip.get('author'), 60)} ({_txt(clip.get('platform'), 30)})", 11, "B")
        if clip.get("url"):
            pdf.para(_txt(clip["url"], 300), 8)
        for sec in DNA_SECTIONS:
            body = _dict(dna.get(sec))
            if body:
                line = "; ".join(f"{_name(k)}: {_name(v)}" for k, v in body.items())
                pdf.para(f"{sec.capitalize()} - {line}", 9, indent=4)
        if dna.get("niche"):
            pdf.para(f"Niche: {_name(dna['niche'])}", 9, indent=4)
        if dna.get("replication_notes"):
            pdf.para(f"Replication notes: {dna['replication_notes']}", 9, indent=4)
        tags = [_txt(x, 60) for x in _as_list(dna.get("pattern_tags"))]
        if tags:
            pdf.para("Tags: " + ", ".join(tags), 9, indent=4)
    if not any_dna:
        pdf.para("No ContentDNA available.", style="I")

    pdf.heading("Patterns")
    patterns = _as_list(data.get("patterns"))
    if not patterns:
        pdf.para("No recurring patterns identified.", style="I")
    for p in patterns:
        detail = _pattern_detail(p)
        pdf.para(f"- {_pattern_label(p)}" + (f" ({detail})" if detail else ""), 10)

    pdf.heading("Pattern delta")
    delta = _dict(data.get("pattern_delta"))
    shown = False
    for key, label in (
        ("new", "New"),
        ("rising", "Rising"),
        ("falling", "Falling"),
        ("fading", "Fading"),
        ("dropped", "Dropped"),
    ):
        items = _as_list(delta.get(key))
        if not items:
            continue
        shown = True
        pdf.para(label, 10, "B")
        for p in items:
            detail = _pattern_detail(p)
            pdf.para(f"- {_pattern_label(p)}" + (f" ({detail})" if detail else ""), 10, indent=4)
    if not shown:
        pdf.para("No pattern changes versus the previous report.", style="I")

    errors = _as_list(data.get("errors"))
    if errors:
        pdf.heading("Source errors")
        for e in errors:
            pdf.para(f"- {_txt(e, 300)}", 9)

    return bytes(pdf.output())
