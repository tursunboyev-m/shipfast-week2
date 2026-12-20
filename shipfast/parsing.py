"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

from datetime import datetime as dt, date as d, timezone, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re


def parse_amount(value) -> Decimal | None:
    """T1. A money string (or int/Decimal) -> Decimal with exactly 2 decimals, None if empty, ValueError if invalid."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Invalid amount")
    if isinstance(value, (int, Decimal)):
        try:
            value = Decimal(value)
            if not value.is_finite():
                raise ValueError("Invalid amount")
            n = value.as_tuple().exponent
            if n < -2:
                raise ValueError("Invalid amount")
            return value.quantize(Decimal("0.00"))
        except InvalidOperation:
            raise ValueError("Invalid amount")
    elif isinstance(value, str):
        value = value.strip().lower()
        if value in ("", "-", "n/a", "na", "null", "none"):
            return None
        for i in (" ", "\u00a0", "\u202f", "\u2009", "$"):
            value = value.replace(i, "")
        for i in ("so'm", "som", "uzs", "usd", "kzt"):
            value = value.replace(i, "")
        if value == "":
            return None
        negative = value.startswith("-")
        if negative:
            value = value[1:]
        if "." in value and "," in value:
            if value.rfind(",") > value.rfind("."):
                parts = value.split(",")
                if len(parts) != 2:
                    raise ValueError("Invalid amount")
                groups = parts[0].split(".")
                if not 1 <= len(groups[0]) <= 3 or not groups[0].isdigit():
                    raise ValueError("Invalid amount")
                for group in groups[1:]:
                    if len(group) != 3 or not group.isdigit():
                        raise ValueError("Invalid amount")
                if len(parts[1]) not in (1, 2) or not parts[1].isdigit():
                    raise ValueError("Invalid amount")
                value = value.replace(".", "")
                value = value.replace(",", ".")
            else:
                parts = value.split(".")
                if len(parts) != 2:
                    raise ValueError("Invalid amount")
                groups = parts[0].split(",")
                if not 1 <= len(groups[0]) <= 3 or not groups[0].isdigit():
                    raise ValueError("Invalid amount")
                for group in groups[1:]:
                    if len(group) != 3 or not group.isdigit():
                        raise ValueError("Invalid amount")
                if len(parts[1]) not in (1, 2) or not parts[1].isdigit():
                    raise ValueError("Invalid amount")
                value = value.replace(",", "")
        elif "," in value:
            parts = value.split(",")
            if len(parts) == 2 and len(parts[1]) in (1, 2) and parts[1].isdigit():
                value = value.replace(",", ".")
            else:
                if not 1 <= len(parts[0]) <= 3 or not parts[0].isdigit():
                    raise ValueError("Invalid amount")
                for part in parts[1:]:
                    if len(part) != 3 or not part.isdigit():
                        raise ValueError("Invalid amount")
                value = value.replace(",", "")
        elif "." in value:
            parts = value.split(".")
            if len(parts) == 2 and len(parts[1]) in (1, 2) and parts[1].isdigit():
                if not parts[0].isdigit():
                    raise ValueError("Invalid amount")
            else:
                if not 1 <= len(parts[0]) <= 3 or not parts[0].isdigit():
                    raise ValueError("Invalid amount")
                for part in parts[1:]:
                    if len(part) != 3 or not part.isdigit():
                        raise ValueError("Invalid amount")
                value = value.replace(".", "")
        try:
            value = Decimal(value)
        except InvalidOperation:
            raise ValueError("Invalid amount")
        if not value.is_finite():
            raise ValueError("Invalid amount")
        n = value.as_tuple().exponent
        if n < -2:
            raise ValueError("Invalid amount")
        try:
            value = value.quantize(Decimal("0.00"))
        except InvalidOperation:
            raise ValueError("Invalid amount")
        if negative:
            value = -value
        return value
    else:
        raise ValueError("Invalid amount")
    
_NAIVE_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S.%f",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M",
    "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
]
_TZ_TAIL = re.compile(r"\s*(Z|[+-]\d{2}:?\d{2})$")
_TASHKENT = timedelta(hours=5)


def _parse_naive(text: str) -> dt:
    text = text.strip().replace("T", " ")
    for fmt in _NAIVE_FORMATS:
        try:
            return dt.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError("Invalid datetime")


def parse_datetime(value) -> dt | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Invalid datetime")
    value = value.strip()
    if value == "":
        return None
    if value.isascii() and value.isdigit():
        if 9 <= len(value) <= 11:
            try:
                utc = dt.fromtimestamp(int(value), tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                raise ValueError("Invalid datetime")
            return utc.astimezone(timezone(_TASHKENT)).replace(tzinfo=None)
        raise ValueError("Invalid datetime")
    match = _TZ_TAIL.search(value)
    if match:
        naive = _parse_naive(value[:match.start()])
        tz = match.group(1)
        if tz == "Z":
            offset = timedelta(0)
        else:
            digits = tz[1:].replace(":", "")
            hours, minutes = int(digits[:2]), int(digits[2:])
            if hours > 23 or minutes > 59:
                raise ValueError("Invalid datetime")
            offset = (-1 if tz[0] == "-" else 1) * timedelta(hours=hours, minutes=minutes)
        return naive - offset + _TASHKENT
    return _parse_naive(value)


def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    if value is None:
        return None
    if isinstance(value, dt):
        raise ValueError("Invalid date")
    if isinstance(value, d):
        return value
    if isinstance(value, str):
        value = value.strip()
        if value == "":
            return None
        formats = ["%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"]
        for i in formats:
            try:
                result = dt.strptime(value, i).date()
            except ValueError:
                continue
            return result
        raise ValueError("Invalid date")
    else:
        raise ValueError("Invalid date")
   
    


def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if value == "":
            return None
        value = value.lower()
        if value.endswith("kg"):
            unit = "kg"
        elif value.endswith("g"):
            unit = "g"
        else:
            unit = "kg"
        number_text = value.removesuffix(unit).strip()
        number_text = number_text.replace(",", ".")
        if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", number_text):
            raise ValueError("Invalid weight")
        try:
            number = Decimal(number_text)
            if not number.is_finite():
                raise ValueError("Invalid weight")
            if unit == "g":
                number = number / Decimal("1000")
            rounded = number.quantize(
                Decimal("0.001"),
                rounding=ROUND_HALF_UP
            )
        except (InvalidOperation, OverflowError):
            raise ValueError("Invalid weight")
        return float(rounded)
    else:
        raise ValueError("Invalid weight")   

def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    if value is None:
        return None
    digits = "".join(char for char in str(value) if char.isdigit())
    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits
    if len(digits) == 9:
        return "+998" + digits
    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]
    return None
