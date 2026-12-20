"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    data = clean.merge(
        metrics,
        on="shipment_id",
        how="left",
    )
    data = data[data["status"] != "cancelled"]
    report_rows = []
    for carrier in carriers:
        carrier_code = str(carrier["code"]).strip().upper()
        carrier_name = carrier["name"]
        shipments = data[
            data["carrier_code"] == carrier_code
        ]
        shipment_count = len(shipments)
        delivered_shipments = shipments[
            shipments["delivered_at"].notna()
        ]
        delivered_count = len(delivered_shipments)
        valid_on_time = shipments[
            shipments["on_time"].notna()
        ]
        if valid_on_time.empty:
            on_time_rate = None
        else:
            on_time_rate = round(
                valid_on_time["on_time"].astype(bool).mean(),
                4,
            )
        transit_values = delivered_shipments[
            "transit_hours"
        ].dropna()
        if transit_values.empty:
            avg_transit_hours = None
        else:
            avg_transit_hours = round(
                transit_values.mean(),
                2,
            )
        revenue_usd = 0.0
        for _, shipment in shipments.iterrows():
            rate = get_rate(
                shipment["created_at"].date(),
                shipment["currency"],
            )
            revenue_usd += float(shipment["cost"]) / rate
        revenue_usd = round(revenue_usd, 2)
        report_rows.append({
            "carrier_code": carrier_code,
            "carrier_name": carrier_name,
            "shipments": shipment_count,
            "delivered": delivered_count,
            "on_time_rate": on_time_rate,
            "avg_transit_hours": avg_transit_hours,
            "revenue_usd": revenue_usd,
        })
    report = pd.DataFrame(
        report_rows,
        columns=REPORT_COLUMNS,
    )
    report = report.sort_values(
        "carrier_code"
    ).reset_index(drop=True)
    return report
