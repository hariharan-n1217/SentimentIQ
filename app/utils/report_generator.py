"""
Report Generator — PDF and CSV exports
"""
import csv
import os
from datetime import datetime
from typing import List, Dict

from fpdf import FPDF


# ── PDF Report ──────────────────────────────────────────────────────────────

class SentimentPDF(FPDF):
    """Custom FPDF subclass with header/footer branding."""

    def header(self):
        self.set_fill_color(220, 20, 60)         # Crimson
        self.rect(0, 0, 210, 18, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(10, 4)
        self.cell(0, 10, "SentimentIQ — Analytics Report", align="L")
        self.set_xy(10, 4)
        self.cell(0, 10, f"Generated: {datetime.now().strftime('%d %b %Y  %H:%M')}", align="R")
        self.set_text_color(0, 0, 0)
        self.ln(20)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def _clean_for_pdf(text: str) -> str:
    """Sanitize strings to latin-1 compatible ASCII representation for standard FPDF fonts."""
    if not text:
        return ""
    replacements = {
        "\u2026": "...",
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u26a0": "[!]",
    }
    for orig, rep in replacements.items():
        text = text.replace(orig, rep)
    return text.encode("latin-1", "replace").decode("latin-1")


def generate_pdf_report(
    product_name: str,
    summary: Dict,
    problems: List[Dict],
    reviews: List[Dict],
    output_path: str,
) -> str:
    """
    Generate a PDF analytics report.
    """
    pdf = SentimentPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    crimson = (220, 20, 60)
    dark    = (30, 30, 30)
    grey    = (100, 100, 100)

    # ── Title Section ─────────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*crimson)
    pdf.cell(0, 10, f"Product: {_clean_for_pdf(product_name)}", ln=True)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*grey)
    pdf.cell(0, 6, "Comprehensive Sentiment Analysis Report", ln=True)
    pdf.ln(4)

    # ── Summary Boxes ─────────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*dark)
    pdf.cell(0, 8, "Executive Summary", ln=True)
    pdf.set_font("Helvetica", "", 10)

    metrics = [
        ("Total Reviews",   str(summary.get("total", 0))),
        ("Positive",        f"{summary.get('positive', 0)}  ({summary.get('pos_pct', 0)}%)"),
        ("Negative",        f"{summary.get('negative', 0)}  ({summary.get('neg_pct', 0)}%)"),
        ("Neutral",         f"{summary.get('neutral',  0)}  ({summary.get('neu_pct', 0)}%)"),
        ("Avg Rating",      f"{summary.get('avg_rating', 'N/A')} / 5"),
    ]

    col_w = 90
    for label, value in metrics:
        pdf.set_fill_color(245, 245, 245)
        pdf.set_text_color(*grey)
        pdf.cell(col_w, 8, label, border=1, fill=True)
        pdf.set_text_color(*dark)
        pdf.cell(col_w, 8, value, border=1, ln=True)
    pdf.ln(6)

    # ── Alert Banner ──────────────────────────────────────────────────────────
    neg_pct = summary.get("neg_pct", 0)
    if neg_pct > 35:
        pdf.set_fill_color(255, 230, 230)
        pdf.set_text_color(*crimson)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 10,
                 f"[!] CRITICAL ALERT: Negative reviews at {neg_pct}% - exceeds 35% threshold!",
                 border=1, fill=True, ln=True)
        pdf.set_text_color(*dark)
        pdf.ln(4)

    # ── Problem Detector ──────────────────────────────────────────────────────
    if problems:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*dark)
        pdf.cell(0, 8, "Detected Problem Areas", ln=True)
        pdf.set_font("Helvetica", "", 10)

        for p in problems:
            sev_color = {"critical": crimson, "high": (200, 80, 0),
                         "medium":   (180, 130, 0), "low": grey}.get(p.get("severity"), grey)
            pdf.set_text_color(*sev_color)
            kws = ", ".join(p.get("keywords", [])[:5])
            line_str = _clean_for_pdf(
                f"* {p.get('aspect')} [{str(p.get('severity','')).upper()}] - {p.get('count')} mentions | Keywords: {kws}"
            )
            pdf.cell(0, 7, line_str, ln=True)
        pdf.set_text_color(*dark)
        pdf.ln(4)

    # ── Recent Reviews Table ──────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Review Samples", ln=True)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(*crimson)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(10,  7, "#",         border=1, fill=True)
    pdf.cell(80,  7, "Review",    border=1, fill=True)
    pdf.cell(25,  7, "Sentiment", border=1, fill=True)
    pdf.cell(20,  7, "Conf %",    border=1, fill=True)
    pdf.cell(15,  7, "Rating",    border=1, fill=True, ln=True)
    pdf.set_text_color(*dark)
    pdf.set_font("Helvetica", "", 8)

    sentiment_colors = {
        "positive": (0, 150, 80),
        "negative": crimson,
        "neutral":  (80, 80, 200),
    }

    for idx, rev in enumerate(reviews[:30], 1):
        raw = str(rev.get("raw_text", ""))
        text_snippet = _clean_for_pdf((raw[:75] + "...") if len(raw) > 75 else raw)
        label        = str(rev.get("sentiment_label", ""))
        conf         = f"{rev.get('confidence', 0):.1f}%"
        rating       = str(rev.get("rating", "-"))
        pdf.cell(10,  6, str(idx), border=1)
        pdf.cell(80,  6, text_snippet, border=1)
        pdf.set_text_color(*sentiment_colors.get(label, dark))
        pdf.cell(25,  6, label.capitalize(), border=1)
        pdf.set_text_color(*dark)
        pdf.cell(20,  6, conf,   border=1)
        pdf.cell(15,  6, rating, border=1, ln=True)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    pdf.output(output_path)
    return output_path


# ── CSV Report ───────────────────────────────────────────────────────────────

def generate_csv_report(reviews: List[Dict], output_path: str) -> str:
    """Export reviews to CSV."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fieldnames = [
        "id", "reviewer_name", "raw_text", "sentiment_label",
        "positive_score", "negative_score", "neutral_score",
        "confidence", "rating", "source", "created_at",
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(reviews)
    return output_path
