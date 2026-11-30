"""Write extraction results to JSON, CSV and Excel."""

from __future__ import annotations

import csv
import json
from io import BytesIO, StringIO
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

DOC_COLS = [
    "source", "doc_type", "document_kind", "status", "pages", "invoice_no", "invoice_date", "seller", "buyer",
    "account_holder", "account", "currency", "subtotal", "vat", "total", "amount_due",
    "opening_balance", "closing_balance", "xml_mismatch", "validation_ok", "validation_issues", "error",
]
INV_COLS = ["source", "description", "qty", "unit_price", "amount", "included", "ok"]
TX_COLS = ["source", "account", "date", "description", "debit", "credit", "amount", "balance", "ok", "issue"]


def _issues(doc: dict) -> str:
    return "; ".join(doc.get("validation_issues") or [])


def document_row(doc: dict) -> dict:
    meta = doc.get("meta") or {}
    period = doc.get("period") or {}
    return {
        "source": doc.get("source", ""),
        "doc_type": doc.get("doc_type", ""),
        "document_kind": doc.get("document_kind"),
        "status": doc.get("status") or ("error" if doc.get("error") else ""),
        "pages": meta.get("pages"),
        "invoice_no": doc.get("invoice_no"),
        "invoice_date": doc.get("invoice_date") or (period.get("from") if period else None),
        "seller": doc.get("seller"),
        "buyer": doc.get("buyer"),
        "account_holder": doc.get("account_holder"),
        "account": doc.get("account"),
        "currency": doc.get("currency"),
        "subtotal": doc.get("subtotal"),
        "vat": doc.get("vat"),
        "total": doc.get("total"),
        "amount_due": doc.get("amount_due"),
        "xml_mismatch": "; ".join(f"{k}: page={v['page']} xml={v['xml']}" for k, v in (doc.get("xml_mismatch") or {}).items()),
        "opening_balance": doc.get("opening_balance"),
        "closing_balance": doc.get("closing_balance"),
        "validation_ok": doc.get("validation_ok"),
        "validation_issues": _issues(doc),
        "error": doc.get("error") or "",
    }


def document_rows(doc: dict) -> list[dict]:
    """One row per document, or one row per account for a multi-account statement."""
    if not doc.get("accounts"):
        return [document_row(doc)]
    base = {k: v for k, v in doc.items() if k not in ("accounts", "transactions")}
    return [document_row({**base, **acct}) for acct in doc["accounts"]]


def item_rows(doc: dict) -> tuple[str, list[dict]]:
    source = doc.get("source", "")
    if doc.get("doc_type") == "invoice":
        rows = []
        for line in doc.get("lines") or []:
            rows.append({"source": source, **line})
        return "invoice_lines", rows
    rows = []
    for tx in doc.get("transactions") or []:
        rows.append({"source": source, "account": doc.get("account"), **tx})
    return "transactions", rows


def to_csv(rows: Iterable[dict], columns: list[str]) -> str:
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") if row.get(k) is not None else "" for k in columns})
    return buf.getvalue()


def to_xlsx(docs: list[dict], invoices: list[dict], txs: list[dict]) -> bytes:
    wb = Workbook()
    fill_bad = PatternFill("solid", fgColor="F8D0D0")
    header_font = Font(bold=True)

    def write_sheet(ws, columns, rows, flag_col=None):
        for col, name in enumerate(columns, 1):
            cell = ws.cell(1, col, name)
            cell.font = header_font
        for r, row in enumerate(rows, 2):
            bad = flag_col and row.get(flag_col) is False
            for c, name in enumerate(columns, 1):
                cell = ws.cell(r, c, row.get(name))
                if bad:
                    cell.fill = fill_bad

    ws = wb.active
    ws.title = "Documents"
    write_sheet(ws, DOC_COLS, docs)
    ws2 = wb.create_sheet("Invoice lines")
    write_sheet(ws2, INV_COLS, invoices, "ok")
    ws3 = wb.create_sheet("Transactions")
    write_sheet(ws3, TX_COLS, txs, "ok")
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def write_outputs(docs: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc_rows = [row for d in docs for row in document_rows(d)]
    inv, txs = [], []
    for d in docs:
        kind, rows = item_rows(d)
        (inv if kind == "invoice_lines" else txs).extend(rows)
    (out_dir / "results.json").write_text(
        json.dumps(docs, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (out_dir / "documents.csv").write_text(to_csv(doc_rows, DOC_COLS), encoding="utf-8")
    (out_dir / "invoice_lines.csv").write_text(to_csv(inv, INV_COLS), encoding="utf-8")
    (out_dir / "transactions.csv").write_text(to_csv(txs, TX_COLS), encoding="utf-8")
    (out_dir / "results.xlsx").write_bytes(to_xlsx(doc_rows, inv, txs))
