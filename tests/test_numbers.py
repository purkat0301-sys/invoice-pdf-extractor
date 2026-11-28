from invoice_pdf_extractor.numbers import detect_currency, parse_date, parse_number


def test_parse_us_thousands():
    assert parse_number("1,234.56") == 1234.56


def test_parse_spaces_and_comma_decimal():
    assert parse_number("1 234,56") == 1234.56


def test_parse_dot_thousands_comma_decimal():
    assert parse_number("1.234,56") == 1234.56


def test_parse_accounting_negative():
    assert parse_number("(1,234.56)") == -1234.56


def test_parse_currency_prefix():
    assert parse_number("$45.00") == 45.0
    assert parse_number("₸ 1 000,00") == 1000.0


def test_dates():
    assert parse_date("Invoice Date: 15 Oct 2026") == "2026-10-15"
    assert parse_date("31.10.2026") == "2026-10-31"
    assert parse_date("2026-10-31") == "2026-10-31"


def test_currency_detect():
    assert detect_currency("Total 63.84 USD") == "USD"
    assert detect_currency("Итого 10 000 ₸") == "KZT"
