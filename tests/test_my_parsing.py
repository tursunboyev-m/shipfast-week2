"""My own tests: edge cases for parsing (T1-T3)."""
import datetime as dt
from decimal import Decimal

import pytest

from shipfast.parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight


@pytest.mark.parametrize("raw, expected", [
    ("125 000", "125000.00"), ("1,250.50", "1250.50"), ("1.250,50", "1250.50"),
    ("$12.50", "12.50"), ("98 000 so'm", "98000.00"), ("12,5", "12.50"),
    ("125,000", "125000.00"), ("1.250.000", "1250000.00"), ("-12,50", "-12.50"),
    ("1\u00a0250", "1250.00"), (5, "5.00"), (Decimal("5.5"), "5.50"),
])
def test_amount_ok(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "  ", "-", "n/a", "NA", "null", "None", None])
def test_amount_empty(raw):
    assert parse_amount(raw) is None


@pytest.mark.parametrize("raw", ["1.2345", "1,2,3", "12a", "1234,567", Decimal("5.555")])
def test_amount_bad(raw):
    with pytest.raises(ValueError):
        parse_amount(raw)


@pytest.mark.parametrize("raw, expected", [
    ("2026-11-03 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("2026-11-03T14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("03.11.2026 14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("11/03/2026 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("2026-11-03T09:22:05Z", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T14:22:05+03:00", dt.datetime(2026, 11, 3, 16, 22, 5)),
    ("2026-11-03T14:22:05+05:00", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03T14:22:05-03:00", dt.datetime(2026, 11, 3, 22, 22, 5)),
    ("  2026-11-03 14:22  ", dt.datetime(2026, 11, 3, 14, 22)),
    ("1793000000", dt.datetime(2026, 10, 26, 12, 33, 20)),
])
def test_datetime_ok(raw, expected):
    assert parse_datetime(raw) == expected
    assert parse_datetime(raw).tzinfo is None


@pytest.mark.parametrize("raw", ["", "  ", None])
def test_datetime_empty(raw):
    assert parse_datetime(raw) is None


@pytest.mark.parametrize("raw", ["31.11.2026 10:00", "2026-11-03", "03.11.2026", "12345678", "garbage", "13/25/2026 10:00"])
def test_datetime_bad(raw):
    with pytest.raises(ValueError):
        parse_datetime(raw)


def test_date():
    assert parse_date("2026-11-03") == dt.date(2026, 11, 3)
    assert parse_date("03.11.2026") == dt.date(2026, 11, 3)
    assert parse_date("11/05/2026") == dt.date(2026, 11, 5)
    assert parse_date("") is None
    assert type(parse_date("2026-11-03")) is dt.date
    for bad in ("2026-13-01", "2026-11-03 10:00", "abc"):
        with pytest.raises(ValueError):
            parse_date(bad)


@pytest.mark.parametrize("raw, expected", [
    ("1.5", 1.5), ("1,5", 1.5), ("2.25 kg", 2.25), ("1500g", 1.5), ("0.7KG", 0.7), ("500 G", 0.5),
])
def test_weight(raw, expected):
    assert parse_weight(raw) == expected


def test_weight_bad_and_empty():
    assert parse_weight("") is None
    for bad in ("abc", "1.2.3", "1e3"):
        with pytest.raises(ValueError):
            parse_weight(bad)


@pytest.mark.parametrize("raw, expected", [
    ("+998 90 123 45 67", "+998901234567"), ("90-123-45-67", "+998901234567"),
    ("8 90 123-45-67", "+998901234567"), ("n/a", None), ("", None), ("12345", None),
])
def test_phone(raw, expected):
    assert normalize_phone(raw) == expected
