# ShipFast — Week 2 (Python for Data Engineering)

GitHub: https://github.com/tursunboyev-m/shipfast-week2   

## Run

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q
python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn DSN]
```

Python 3.11+ is supported (no use of `date.strptime`, which exists only in 3.14).

## Modules

| Module | Task |
|---|---|
| `parsing.py` | T1–T3: amounts, datetimes, dates, weights, phones |
| `cleaning.py` | T4: `clean_shipments` |
| `events.py` | T5–T6: `read_events`, `delivery_metrics` |
| `api.py` | T7: `ApiClient` (retries, backoff, Retry-After, 404 fallback, cache, pagination) |
| `report.py` | T8: `carrier_report` |
| `load.py` | T9: idempotent upsert into PostgreSQL |
| `main.py` | T10: the pipeline |
