"""Regression fixture for invoices whose line items have no table header.

The AWS invoice lists service names with one amount on the right and no "Description / Qty /
Amount" header row, so the header-driven table reader finds nothing and the document comes back
as NO_ROWS. That is the safe outcome (it is never reported as ok), but it is still a miss.
The test below states the correct answer and is marked xfail(strict=True): it is measurable
today, and it will fail loudly (XPASS) the day the reader handles header-less tables, which is
the cue to remove the marker.
"""
from pathlib import Path

import pytest

from invoice_pdf_extractor import extract_path

AWS = Path(__file__).parent / "real" / "AmazonWebServices.pdf"
EXPECTED = [("AWS Data Transfer", 0.01), ("Amazon Elastic Compute Cloud", 1.87),
            ("Amazon Glacier", 2.22), ("Amazon Simple Storage Service", 0.01)]


def test_no_header_invoice_fails_safe():
    got = extract_path(AWS)
    assert got["total"] == 4.11
    assert got["status"] != "ok" or len(got["lines"]) == len(EXPECTED)


@pytest.mark.xfail(strict=True, reason="header-less line items are not read yet (known gap, see README Limitations)")
def test_no_header_invoice_lines_are_read():
    got = extract_path(AWS)
    assert [(ln["description"], ln["amount"]) for ln in got["lines"]] == EXPECTED
    assert got["status"] == "ok"
