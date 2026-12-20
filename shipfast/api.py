"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import time

import requests  # noqa: F401


class ApiError(Exception):
    """Raised for API failures. `status` is the HTTP status code, or None for a timeout/connection error."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        """Keep every argument. Always wait with self.sleep (never time.sleep directly): tests replace it."""
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self.headers = {
            "X-API-Key": self.api_key
        }
        self.rates_cache = {}

    def get_json(self, path, params=None):
        """GET base_url + path with retries. Returns the parsed JSON body."""
        url = self.base_url + path
        last_status = None
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.get(
                    url,
                    headers=self.headers,
                    params=params,
                    timeout=self.timeout,
                )
            except (requests.Timeout, requests.ConnectionError):
                last_status = None
                if attempt == self.max_retries:
                    raise ApiError(None, "Connection or timeout error")
                wait_time = self.backoff * (2 ** attempt)
                self.sleep(wait_time)
                continue
            status = response.status_code
            last_status = status
            if status == 200:
                return response.json()
            retry_statuses = {
                429,
                500,
                502,
                503,
                504,
            }
            if status in retry_statuses:
                if attempt == self.max_retries:
                    raise ApiError(status, "Maximum retries exceeded")
                retry_after = response.headers.get("Retry-After")
                if retry_after is not None:
                    try:
                        wait_time = float(retry_after)
                    except (ValueError, TypeError):
                        wait_time = self.backoff * (2 ** attempt)
                else:
                    wait_time = self.backoff * (2 ** attempt)
                self.sleep(wait_time)
                continue
            raise ApiError(status, response.text)
        raise ApiError(last_status)
    
    def get_rates(self, day: dt.date) -> dict:
        """Rates for `day` (or the closest earlier day that has rates, at most 7 days back). Cached."""
        if day in self.rates_cache:
            return self.rates_cache[day]
        for days_back in range(8):
            current_day = day - dt.timedelta(days=days_back)
            try:
                data = self.get_json(
                    "/rates",
                    params={"date": current_day.isoformat()},
                )
            except ApiError as error:
                if error.status == 404:
                    continue
                raise
            rates = data["rates"]
            self.rates_cache[day] = rates
            return rates
        raise ApiError(404, f"No rates found for {day}")
    
    def get_rate(self, day: dt.date, currency: str) -> float:
        """Units of `currency` per 1 USD on `day`. USD is always 1.0 (no request)."""
        currency = currency.strip().upper()
        if currency == "USD":
            return 1.0
        rates = self.get_rates(day)
        return float(rates[currency])

    def get_all_customers(self) -> list:
        """Every customer, following next_page until it is null."""
        customers = []
        page = 1
        while page is not None:
            data = self.get_json(
                "/customers",
                params={
                    "page": page
                },
            )
            customers.extend(data["items"])
            page = data["next_page"]
        return customers
