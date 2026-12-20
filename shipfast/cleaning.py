"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd
from decimal import Decimal

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities

def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")

def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    rejects = []
    latest = {}
    valid_carriers = {
        str(carrier["code"]).strip().upper()
        for carrier in carriers
    }
    city_lookup = {}
    for canonical, aliases in cities.items():
        city_lookup[canonical.strip().casefold()] = canonical
        for alias in aliases:
            city_lookup[alias.strip().casefold()] = canonical
    for row_number, (_, row) in enumerate(raw.iterrows(), start=1):
        shipment_id = str(row["shipment_id"]).strip()
        if not shipment_id:
            rejects.append({
                "row": row_number,
                "shipment_id": "",
                "reason": "MISSING_ID",
            })
            continue
        updated_at = parse_datetime(row["updated_at"])
        if (
            shipment_id not in latest
            or updated_at >= latest[shipment_id]["updated_at"]
        ):
            latest[shipment_id] = {
                "row_number": row_number,
                "data": row,
                "updated_at": updated_at,
            }
    clean_rows = []
    for shipment_id, item in latest.items():
        row = item["data"]
        row_number = item["row_number"]
        reason = None
        try:
            created_at = parse_datetime(row["created_at"])
            promised_date = parse_date(row["promised_date"])
            if created_at is None:
                reason = "BAD_DATE"
        except (ValueError, TypeError):
            reason = "BAD_DATE"
        if reason is not None:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": reason,
            })
            continue
        try:
            weight_kg = parse_weight(row["weight_kg"])
            if weight_kg is None or weight_kg <= 0:
                reason = "BAD_WEIGHT"
        except (ValueError, TypeError):
            reason = "BAD_WEIGHT"
        if reason is not None:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": reason,
            })
            continue
        try:
            cost = parse_amount(row["cost"])
            if cost is None or cost <= Decimal("0"):
                reason = "BAD_COST"
        except (ValueError, TypeError):
            reason = "BAD_COST"
        if reason is not None:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": reason,
            })
            continue
        carrier_code = str(row["carrier_code"]).strip().upper()
        if carrier_code not in valid_carriers:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": "UNKNOWN_CARRIER",
            })
            continue
        origin_key = str(row["origin_city"]).strip().casefold()
        dest_key = str(row["dest_city"]).strip().casefold()
        if origin_key not in city_lookup or dest_key not in city_lookup:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": "UNKNOWN_CITY",
            })
            continue
        origin_city = city_lookup[origin_key]
        dest_city = city_lookup[dest_key]
        status = str(row["status"]).strip().lower()
        status = status.replace("-", "_").replace(" ", "_")
        if status == "canceled":
            status = "cancelled"
        valid_statuses = {
            "created",
            "in_transit",
            "delivered",
            "cancelled",
            "lost",
        }
        if status not in valid_statuses:
            rejects.append({
                "row": row_number,
                "shipment_id": shipment_id,
                "reason": "BAD_STATUS",
            })
            continue
        clean_rows.append({
            "shipment_id": shipment_id,
            "customer_phone": normalize_phone(row["customer_phone"]),
            "carrier_code": carrier_code,
            "origin_city": origin_city,
            "dest_city": dest_city,
            "created_at": created_at,
            "promised_date": promised_date,
            "weight_kg": weight_kg,
            "cost": cost,
            "currency": str(row["currency"]).strip().upper(),
            "status": status,
            "updated_at": item["updated_at"],
        })
    clean = pd.DataFrame(clean_rows, columns=CLEAN_COLUMNS)
    clean = clean.sort_values(
        "shipment_id"
    ).reset_index(drop=True)
    rejects_df = pd.DataFrame(
        rejects,
        columns=["row", "shipment_id", "reason"],
    )
    rejects_df = rejects_df.sort_values(
        "row"
    ).reset_index(drop=True)
    return clean, rejects_df
