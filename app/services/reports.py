"""
Report export service.
Generates PDF and CSV analytical exports.
"""
from typing import Dict, List
from app.utils.report_generator import generate_pdf_report, generate_csv_report


def export_pdf(product_name: str, summary: Dict, problems: List[Dict], reviews: List[Dict], output_path: str) -> str:
    """Generate a branded PDF report."""
    return generate_pdf_report(product_name, summary, problems, reviews, output_path)


def export_csv(product_name: str, reviews: List[Dict], output_path: str) -> str:
    """Generate a structured CSV report."""
    return generate_csv_report(product_name, reviews, output_path)

