#!/usr/bin/env python3
"""Generate a PDF report from the grant finder JSON output."""

import json
import glob
from pathlib import Path
from fpdf import FPDF


class GrantPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(50, 50, 50)
        self.cell(0, 8, "Taiwan Security Monitor - Grant Search Results", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(0, 51, 102)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def sanitize(text: str) -> str:
    """Replace unicode chars that latin-1 can't encode."""
    replacements = {
        "\u2014": "--", "\u2013": "-", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u2026": "...", "\u00a0": " ",
        "\u2010": "-", "\u2011": "-", "\u2012": "-",
        "&amp;": "&", "&ndash;": "-", "&mdash;": "--",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Fallback: strip any remaining non-latin-1
    return text.encode("latin-1", errors="replace").decode("latin-1")


def build_pdf(report: dict, output_path: Path):
    pdf = GrantPDF(orientation="P", unit="mm", format="Letter")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(0, 51, 102)
    pdf.cell(0, 12, "Grant Search Report", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Subtitle
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 7, "Security Studies | Taiwan/China | Indo-Pacific | Disinformation", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Generated: {report['generated'][:10]}", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    keywords = ", ".join(report["search_keywords"])
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(0, 5, f"Keywords: {keywords}", align="C")
    pdf.ln(6)

    # ── Section 1: Grants.gov ──
    gov = report["grants_gov_results"]
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(0, 51, 102)
    pdf.cell(0, 10, f"Grants.gov Results ({len(gov)} opportunities)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(0, 51, 102)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(4)

    for i, g in enumerate(gov, 1):
        # Check if we need a new page (enough space for one entry ~30mm)
        if pdf.get_y() > 240:
            pdf.add_page()

        # Grant number + title
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(0, 0, 0)
        title_text = sanitize(f"{i}. {g['title']}")
        pdf.multi_cell(0, 5.5, title_text, new_x="LMARGIN", new_y="NEXT")

        # Details
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(60, 60, 60)
        pdf.cell(0, 5, sanitize(f"Agency: {g['agency']}    |    Status: {g['status']}    |    Opp #: {g.get('opp_number', 'N/A')}"), new_x="LMARGIN", new_y="NEXT")
        close = g['close_date'] if g['close_date'] != 'N/A' else 'Rolling/TBD'
        pdf.cell(0, 5, sanitize(f"Open: {g['open_date']}    |    Close: {close}"), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5, sanitize(f"Matched keyword: {g['keyword_matched']}"), new_x="LMARGIN", new_y="NEXT")

        # Clickable link
        pdf.set_text_color(0, 102, 204)
        pdf.set_font("Helvetica", "U", 9)
        url = g["url"]
        pdf.cell(0, 5, url, link=url, new_x="LMARGIN", new_y="NEXT")

        pdf.ln(4)

    # ── Section 2: Curated ──
    pdf.add_page()
    curated = report["curated_opportunities"]
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(0, 51, 102)
    pdf.cell(0, 10, f"Curated Foundations & Programs ({len(curated)} listed)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(0, 51, 102)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(4)

    for i, c in enumerate(curated, 1):
        if pdf.get_y() > 225:
            pdf.add_page()

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(0, 0, 0)
        pdf.multi_cell(0, 5.5, sanitize(f"{i}. {c['source']} -- {c['program']}"), new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(60, 60, 60)
        pdf.multi_cell(0, 5, sanitize(c["description"]), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5, sanitize(f"Relevance: {c['relevance']}"), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5, sanitize(f"Amount: {c['amount']}    |    Cycle: {c['cycle']}"), new_x="LMARGIN", new_y="NEXT")

        # Info link
        pdf.set_text_color(0, 102, 204)
        pdf.set_font("Helvetica", "U", 9)
        pdf.cell(0, 5, f"Info: {c['url']}", link=c["url"], new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5, f"Apply: {c['apply_url']}", link=c["apply_url"], new_x="LMARGIN", new_y="NEXT")

        pdf.ln(4)

    pdf.output(str(output_path))
    print(f"PDF saved: {output_path}")


def main():
    output_dir = Path(__file__).parent / "output"
    json_files = sorted(glob.glob(str(output_dir / "full_report_*.json")))
    if not json_files:
        print("No report JSON found. Run grant_finder.py first.")
        return

    latest = json_files[-1]
    print(f"Loading: {latest}")
    with open(latest) as f:
        report = json.load(f)

    pdf_path = output_dir / "TSM_Grant_Report.pdf"
    build_pdf(report, pdf_path)


if __name__ == "__main__":
    main()
