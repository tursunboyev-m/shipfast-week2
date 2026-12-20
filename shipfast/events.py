"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import pandas as pd
import json
import pathlib

from .parsing import parse_datetime


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    event_columns = ["event_id", "shipment_id", "type", "ts"]
    stats = {
        "files": 0,
        "lines": 0,
        "bad_lines": 0,
        "duplicates": 0,
        "events": 0,
    }
    events = []
    seen_event_ids = set()
    folder = pathlib.Path(folder)
    files = sorted(folder.glob("*.jsonl"))
    stats["files"] = len(files)
    for file_path in files:
        with file_path.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                stats["lines"] += 1
                try:
                    data = json.loads(line)
                except (json.JSONDecodeError, TypeError):
                    stats["bad_lines"] += 1
                    continue
                if not isinstance(data, dict):
                    stats["bad_lines"] += 1
                    continue
                required_fields = [
                    "event_id",
                    "shipment_id",
                    "type",
                    "ts",
                ]
                values = {}
                for field in required_fields:
                    raw_value = data.get(field)
                    if raw_value is None or isinstance(raw_value, (dict, list, bool)):
                        values = None
                        break
                    raw_value = raw_value if isinstance(raw_value, str) else str(raw_value)
                    raw_value = raw_value.strip()
                    if not raw_value:
                        values = None
                        break
                    values[field] = raw_value
                if values is None:
                    stats["bad_lines"] += 1
                    continue
                event_id = values["event_id"]
                shipment_id = values["shipment_id"]
                event_type = values["type"]
                timestamp = data["ts"] if isinstance(data["ts"], str) else None
                if timestamp is None:
                    stats["bad_lines"] += 1
                    continue
                try:
                    ts = parse_datetime(timestamp)
                    if ts is None:
                        stats["bad_lines"] += 1
                        continue
                except (ValueError, TypeError, OverflowError):
                    stats["bad_lines"] += 1
                    continue
                if event_id in seen_event_ids:
                    stats["duplicates"] += 1
                    continue
                seen_event_ids.add(event_id)
                events.append({
                    "event_id": event_id,
                    "shipment_id": shipment_id,
                    "type": event_type,
                    "ts": ts,
                })
    events_df = pd.DataFrame(
        events,
        columns=event_columns,
    )
    events_df = events_df.sort_values(
        ["ts", "event_id"]
    ).reset_index(drop=True)
    stats["events"] = len(events_df)
    return events_df, stats 

def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    result_columns = ["shipment_id", "delivered_at", "transit_hours", "on_time"]
    shipments = clean[
        ["shipment_id", "created_at", "promised_date", "status"]
    ].copy()
    if shipments.empty:
        return pd.DataFrame(columns=result_columns)
    shipments["created_at"] = pd.to_datetime(shipments["created_at"])
    shipments["status"] = (
        shipments["status"].astype(str).str.strip().str.lower()
    )
    delivered_events = events.loc[
        events["type"] == "delivered",
        ["shipment_id", "ts"],
    ].dropna(subset=["ts"]).copy()
    if delivered_events.empty:
        metrics = shipments.copy()
        metrics["ts"] = pd.Series(pd.NaT, index=metrics.index, dtype="datetime64[ns]")
    else:
        delivered_events["ts"] = pd.to_datetime(delivered_events["ts"])
        shipments = shipments.sort_values("created_at")
        delivered_events = delivered_events.sort_values("ts")
        metrics = pd.merge_asof(
            shipments,
            delivered_events,
            left_on="created_at",
            right_on="ts",
            by="shipment_id",
            direction="forward",
        )
    cancelled = metrics["status"] == "cancelled"
    metrics.loc[cancelled, "ts"] = pd.NaT
    transit_hours = (
        (metrics["ts"] - metrics["created_at"])
        .dt.total_seconds()
        .div(3600)
        .round(2)
    )
    on_time = pd.Series(None, index=metrics.index, dtype="object")
    valid = metrics["ts"].notna() & metrics["promised_date"].notna()
    if valid.any():
        promised = pd.to_datetime(metrics.loc[valid, "promised_date"]).dt.date
        on_time.loc[valid] = metrics.loc[valid, "ts"].dt.date <= promised
    result = pd.DataFrame({
        "shipment_id": metrics["shipment_id"],
        "delivered_at": metrics["ts"],
        "transit_hours": transit_hours,
        "on_time": on_time,
    })
    return result.sort_values("shipment_id").reset_index(drop=True)
