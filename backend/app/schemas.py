"""Input models and validation helpers (server-side, Russian messages)."""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from . import money

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
QTY_MAX = 100_000
ID_MAX = 9_223_372_036_854_775_807  # SQLite INTEGER upper bound


class ApiValidationError(Exception):
    """Validation failure carrying per-field Russian messages."""

    def __init__(self, fields: dict[str, str], message: str = "Проверьте введённые данные") -> None:
        super().__init__(message)
        self.fields = fields
        self.message = message


def check_date(value: Any) -> str:
    """Return a valid ISO date string or raise ValueError with a Russian message."""
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError("Дата должна быть в формате ГГГГ-ММ-ДД")
    try:
        d = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Такой даты не существует") from None
    if not 2000 <= d.year <= 2100:
        raise ValueError("Год должен быть от 2000 до 2100")
    return value


def check_period(date_from: str, date_to: str) -> None:
    """Validate both dates and their order; raises ApiValidationError."""
    errors: dict[str, str] = {}
    for name, val in (("date_from", date_from), ("date_to", date_to)):
        try:
            check_date(val)
        except ValueError as exc:
            errors[name] = str(exc)
    if not errors and date_from > date_to:
        errors["date_to"] = "Дата окончания не может быть раньше даты начала"
    if errors:
        raise ApiValidationError(errors)


def check_single_date(name: str, value: str) -> None:
    try:
        check_date(value)
    except ValueError as exc:
        raise ApiValidationError({name: str(exc)}) from None


def _qty(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Количество должно быть целым числом")
    if not 1 <= value <= QTY_MAX:
        raise ValueError("Количество должно быть от 1 до 100 000")
    return value


def _id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Нужно выбрать значение из списка")
    if not 1 <= value <= ID_MAX:
        raise ValueError("Нужно выбрать значение из списка")
    return value


def _money(value: Any, *, positive: bool = False) -> int:
    try:
        kop = money.parse_rub_to_kop(value)
    except money.MoneyError as exc:
        raise ValueError(str(exc)) from None
    if positive and kop <= 0:
        raise ValueError("Сумма должна быть больше нуля")
    return kop


class ReceiptBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    receipt_date: Any
    product_id: Any
    qty: Any
    unit_cost: Any

    @field_validator("receipt_date")
    @classmethod
    def _v_date(cls, v: Any) -> str:
        return check_date(v)

    @field_validator("product_id")
    @classmethod
    def _v_product(cls, v: Any) -> int:
        return _id(v)

    @field_validator("qty")
    @classmethod
    def _v_qty(cls, v: Any) -> int:
        return _qty(v)

    @field_validator("unit_cost")
    @classmethod
    def _v_cost(cls, v: Any) -> int:
        """Stored value is kopecks; zero cost is allowed."""
        return _money(v)


class SaleBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sale_date: Any
    product_id: Any
    marketplace_id: Any
    qty: Any
    unit_price: Any
    commission: Any
    logistics: Any
    ads: Any

    @field_validator("sale_date")
    @classmethod
    def _v_date(cls, v: Any) -> str:
        return check_date(v)

    @field_validator("product_id", "marketplace_id")
    @classmethod
    def _v_ids(cls, v: Any) -> int:
        return _id(v)

    @field_validator("qty")
    @classmethod
    def _v_qty(cls, v: Any) -> int:
        return _qty(v)

    @field_validator("unit_price")
    @classmethod
    def _v_price(cls, v: Any) -> int:
        return _money(v, positive=True)

    @field_validator("commission", "logistics", "ads")
    @classmethod
    def _v_costs(cls, v: Any) -> int:
        return _money(v)
