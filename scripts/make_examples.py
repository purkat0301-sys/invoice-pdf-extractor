#!/usr/bin/env python3
"""Generate the example text-layer PDFs checked into examples/."""

from pathlib import Path
from fpdf import FPDF

ROOT = Path(__file__).resolve().parents[1] / "examples"


def write(name: str, lines: list[tuple[str, str]]):
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(20, 20, 20)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    for style, text in lines:
        pdf.set_font("Helvetica", style=style, size=14 if style == "B" else 11)
        if not text:
            pdf.ln(7)
            continue
        pdf.cell(0, 7, text, new_x="LMARGIN", new_y="NEXT")
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(path))
    print("wrote", path)


def main():
    write("sample_invoice.pdf", [
        ("B", "INVOICE"),
        ("", ""),
        ("", "Invoice No: INV-2026-0142"),
        ("", "Invoice Date: 15 Oct 2026"),
        ("", "Due Date: 29 Oct 2026"),
        ("", ""),
        ("", "Seller: Northwind Supplies Ltd"),
        ("", "Buyer: Steppe Trading LLP"),
        ("", ""),
        ("", "Description                Qty    Unit Price     Amount"),
        ("", "Office paper A4             10          4.50      45.00"),
        ("", "Shipping                     1         12.00      12.00"),
        ("", ""),
        ("", "Subtotal                                          57.00"),
        ("", "VAT 12%                                            6.84"),
        ("", "Total                                             63.84 USD"),
    ])
    write("sample_statement.pdf", [
        ("B", "BANK STATEMENT"),
        ("", ""),
        ("", "Account holder: Steppe Trading LLP"),
        ("", "IBAN: KZ123456789012345678"),
        ("", "Opening balance: 1000.00 USD"),
        ("", ""),
        ("", "Date          Description              Debit     Credit    Balance"),
        ("", "2026-10-01    Opening carry               0.00      0.00    1000.00"),
        ("", "2026-10-05    Payment received            0.00    250.00    1250.00"),
        ("", "2026-10-12    Office rent               200.00      0.00    1050.00"),
        ("", ""),
        ("", "Closing balance: 1050.00"),
    ])


if __name__ == "__main__":
    main()
