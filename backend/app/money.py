"""Exact money conversion: user rubles (text) <-> integer kopecks, no binary floats."""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_KOP = 1_000_000_000  # 10 million rubles per single value; keeps JSON sums below 2**53

_SPACES = re.compile(r"[\s  ]")
_PATTERN = re.compile(r"^\d+(\.\d{1,2})?$")


class MoneyError(ValueError):
    """Raised when a money value cannot be parsed exactly."""


def parse_rub_to_kop(value: object) -> int:
    """Parse rubles given as str/int/Decimal into integer kopecks.

    Accepts '1500', '1 500,50', '1500.5'. Rejects negatives, more than 2
    fractional digits, exponents and floats (floats can't be represented exactly).
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise MoneyError("Сумму нужно передать строкой или целым числом")
    if isinstance(value, int):
        text = str(value)
    elif isinstance(value, Decimal):
        text = format(value, "f")
    elif isinstance(value, str):
        text = _SPACES.sub("", value).replace(",", ".")
    else:
        raise MoneyError("Некорректная сумма")
    if not text:
        raise MoneyError("Сумма не указана")
    if text.startswith("-"):
        raise MoneyError("Сумма не может быть отрицательной")
    if not _PATTERN.match(text):
        raise MoneyError("Сумма должна быть числом с не более чем двумя знаками после запятой")
    try:
        kop = int(Decimal(text) * 100)
    except InvalidOperation as exc:  # pragma: no cover - guarded by regex
        raise MoneyError("Некорректная сумма") from exc
    if kop > MAX_KOP:
        raise MoneyError("Сумма слишком большая: не более 10 000 000 ₽")
    return kop


def kop_to_rub_str(kop: int) -> str:
    """Integer kopecks -> plain decimal string '1500.50' (sign kept)."""
    sign = "-" if kop < 0 else ""
    kop = abs(kop)
    return f"{sign}{kop // 100}.{kop % 100:02d}"


def margin_percent(profit_kop: int, revenue_kop: int) -> str | None:
    """Profit / revenue * 100, rounded half-up to 0.01; None when revenue is zero."""
    if revenue_kop == 0:
        return None
    value = (Decimal(profit_kop) * 100 / Decimal(revenue_kop)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return format(value, "f")
