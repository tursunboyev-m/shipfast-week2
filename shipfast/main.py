"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import pandas as pd

from .cleaning import load_reference, read_shipments, clean_shipments
from .events import read_events, delivery_metrics
from .api import ApiClient
from .report import carrier_report
from .load import load_shipments as load_to_postgres

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data_dir = pathlib.Path(a.data)
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    carriers, cities = load_reference(data_dir)
    raw = read_shipments(data_dir / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    events, event_stats = read_events(data_dir / "events")
    metrics = delivery_metrics(clean, events)
    client = ApiClient(
        base_url=a.api_url,
        api_key=a.api_key,
    )
    report = carrier_report(
        clean,
        metrics,
        carriers,
        client.get_rate,
    )
    customers = client.get_all_customers()
    if a.dsn:
        load_to_postgres(clean, a.dsn)
    clean_csv = clean.copy()
    clean_csv["created_at"] = clean_csv["created_at"].map(
        lambda x: x.strftime("%Y-%m-%d %H:%M:%S")
        if pd.notna(x) else ""
    )
    clean_csv["updated_at"] = clean_csv["updated_at"].map(
        lambda x: x.strftime("%Y-%m-%d %H:%M:%S")
        if pd.notna(x) else ""
    )
    clean_csv["promised_date"] = clean_csv["promised_date"].map(
        lambda x: x.strftime("%Y-%m-%d")
        if pd.notna(x) else ""
    )
    clean_csv["weight_kg"] = clean_csv["weight_kg"].map(
        lambda x: f"{x:.3f}" if pd.notna(x) else ""
    )
    clean_csv["cost"] = clean_csv["cost"].map(
        lambda x: f"{x:.2f}" if pd.notna(x) else ""
    )
    clean_csv.to_csv(
        out_dir / "clean_shipments.csv",
        index=False,
        encoding="utf-8",
    )
    rejects.to_csv(
        out_dir / "rejects.csv",
        index=False,
        encoding="utf-8",
    )
    metrics_csv = metrics.copy()
    metrics_csv["delivered_at"] = metrics_csv["delivered_at"].map(
        lambda x: x.strftime("%Y-%m-%d %H:%M:%S")
        if pd.notna(x) else ""
    )
    metrics_csv["transit_hours"] = metrics_csv["transit_hours"].map(
        lambda x: f"{x:.2f}" if pd.notna(x) else ""
    )
    metrics_csv["on_time"] = metrics_csv["on_time"].map(
        lambda x: str(bool(x)).lower() if pd.notna(x) else ""
    )
    metrics_csv.to_csv(
        out_dir / "delivery_metrics.csv",
        index=False,
        encoding="utf-8",
    )
    report_csv = report.copy()
    report_csv["on_time_rate"] = report_csv["on_time_rate"].map(
        lambda x: f"{x:.4f}" if pd.notna(x) else ""
    )
    report_csv["avg_transit_hours"] = report_csv["avg_transit_hours"].map(
        lambda x: f"{x:.2f}" if pd.notna(x) else ""
    )
    report_csv["revenue_usd"] = report_csv["revenue_usd"].map(
        lambda x: f"{x:.2f}" if pd.notna(x) else ""
    )
    report_csv.to_csv(
        out_dir / "carrier_report.csv",
        index=False,
        encoding="utf-8",
    )
    rejects_by_reason = (
        rejects["reason"]
        .value_counts()
        .sort_index()
        .to_dict()
    )
    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": rejects_by_reason,
        "events": event_stats,
        "customers": len(customers),
    }
    with (out_dir / "summary.json").open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            summary,
            file,
            ensure_ascii=False,
            indent=2,
        )
    return 0

if __name__ == "__main__":
    sys.exit(main())
