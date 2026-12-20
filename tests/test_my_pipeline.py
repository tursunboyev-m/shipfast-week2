"""My own tests: cleaning (T4) and events (T5, T6)."""
import datetime as dt
import json

import pandas as pd

from shipfast.cleaning import clean_shipments
from shipfast.events import delivery_metrics, read_events

CARRIERS = [{"code": "SWF"}, {"code": "ORZ"}]
CITIES = {"Tashkent": ["toshkent", "ташкент"], "Bukhara": []}


def _row(**kw):
    base = dict(shipment_id="SF-1", customer_phone="90 123 45 67", carrier_code=" swf ", origin_city="toshkent",
                dest_city="Bukhara", created_at="03.11.2026 10:00", promised_date="", weight_kg="1500g",
                cost="125 000", currency=" uzs ", status="IN-TRANSIT", updated_at="2026-11-03 12:00:00")
    base.update(kw)
    return base


def test_clean_latest_version_wins_and_invalid_latest_rejects():
    raw = pd.DataFrame([
        _row(shipment_id="A", updated_at="2026-11-03 12:00:00"),
        _row(shipment_id="A", updated_at="2026-11-04 12:00:00", status="delivered"),
        _row(shipment_id="B", updated_at="2026-11-03 12:00:00"),
        _row(shipment_id="B", updated_at="2026-11-04 12:00:00", cost="abc"),
        _row(shipment_id=" "),
    ])
    clean, rejects = clean_shipments(raw, CARRIERS, CITIES)
    assert list(clean["shipment_id"]) == ["A"]
    assert clean.loc[0, "status"] == "delivered"
    assert clean.loc[0, "carrier_code"] == "SWF" and clean.loc[0, "origin_city"] == "Tashkent"
    assert clean.loc[0, "currency"] == "UZS" and clean.loc[0, "customer_phone"] == "+998901234567"
    assert rejects.to_dict("records") == [
        {"row": 4, "shipment_id": "B", "reason": "BAD_COST"},
        {"row": 5, "shipment_id": "", "reason": "MISSING_ID"},
    ]


def test_clean_same_updated_at_later_row_wins():
    raw = pd.DataFrame([_row(status="created"), _row(status="lost")])
    clean, _ = clean_shipments(raw, CARRIERS, CITIES)
    assert clean.loc[0, "status"] == "lost"


def test_reject_reason_order():
    raw = pd.DataFrame([
        _row(shipment_id="1", created_at="", weight_kg="0"),
        _row(shipment_id="2", weight_kg="0", cost="0"),
        _row(shipment_id="3", cost="0", carrier_code="XXX"),
        _row(shipment_id="4", carrier_code="XXX", origin_city="Paris"),
        _row(shipment_id="5", origin_city="Paris", status="weird"),
        _row(shipment_id="6", status="weird"),
    ])
    _, rejects = clean_shipments(raw, CARRIERS, CITIES)
    assert list(rejects["reason"]) == ["BAD_DATE", "BAD_WEIGHT", "BAD_COST", "UNKNOWN_CARRIER", "UNKNOWN_CITY", "BAD_STATUS"]


def test_read_events(tmp_path):
    (tmp_path / "2026-11-01.jsonl").write_text("\n".join([
        json.dumps({"event_id": "E1", "shipment_id": "A", "type": "delivered", "ts": "2026-11-01T10:00:00+03:00"}),
        "",
        '{"event_id": "E2", "shipment_id": "A", "ty',
        "[1, 2]",
        json.dumps({"event_id": "E3", "shipment_id": "", "type": "delivered", "ts": "2026-11-01T10:00:00Z"}),
        json.dumps({"event_id": "E4", "shipment_id": "A", "type": "delivered", "ts": "not a date"}),
    ]), encoding="utf-8")
    (tmp_path / "2026-11-02.jsonl").write_text(
        json.dumps({"event_id": "E1", "shipment_id": "A", "type": "delivered", "ts": "2026-11-02T10:00:00Z"}), encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ignore me")
    events, stats = read_events(tmp_path)
    assert stats == {"files": 2, "lines": 6, "bad_lines": 4, "duplicates": 1, "events": 1}
    assert events.loc[0, "ts"] == dt.datetime(2026, 11, 1, 12, 0)


def test_delivery_metrics():
    D = dt.datetime
    clean = pd.DataFrame([
        dict(shipment_id="A", created_at=D(2026, 11, 1, 10), promised_date=dt.date(2026, 11, 3), status="in_transit"),
        dict(shipment_id="B", created_at=D(2026, 11, 1, 10), promised_date=dt.date(2026, 11, 3), status="cancelled"),
        dict(shipment_id="C", created_at=D(2026, 11, 1, 10), promised_date=None, status="delivered"),
        dict(shipment_id="D", created_at=D(2026, 11, 1, 10), promised_date=dt.date(2026, 11, 2), status="delivered"),
    ])
    ev = pd.DataFrame([
        ("e1", "A", "delivered", D(2026, 11, 2, 9)), ("e2", "A", "delivered", D(2026, 11, 1, 12)),
        ("e3", "A", "delivered", D(2026, 10, 30, 12)), ("e4", "B", "delivered", D(2026, 11, 2, 9)),
        ("e5", "C", "delivered", D(2026, 11, 2, 9)), ("e6", "D", "delivered", D(2026, 11, 3, 0, 0)),
    ], columns=["event_id", "shipment_id", "type", "ts"])
    m = delivery_metrics(clean, ev).set_index("shipment_id")
    assert m.loc["A", "delivered_at"] == D(2026, 11, 1, 12) and m.loc["A", "transit_hours"] == 2.0 and m.loc["A", "on_time"] is True
    assert pd.isna(m.loc["B", "delivered_at"])
    assert m.loc["C", "transit_hours"] == 23.0 and pd.isna(m.loc["C", "on_time"])
    assert m.loc["D", "on_time"] is False
