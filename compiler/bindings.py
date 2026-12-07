"""Runtime value binding: validate user-supplied values against parameter specs.

Values are passed to DuckDB as bound parameters; they are never formatted into
SQL text. Anything not declared, mistyped or outside an allowed list raises
``BindingError``.
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Iterable, Optional

from .query_schema import RuntimeParameter


class BindingError(ValueError):
    pass


def _scalar(value: Any, t: str, name: str) -> Any:
    if value is None:
        return None
    if t == "BOOLEAN":
        if not isinstance(value, bool):
            raise BindingError(f"{name}: expected boolean, got {value!r}")
        return value
    if t == "VARCHAR":
        if not isinstance(value, str):
            raise BindingError(f"{name}: expected string, got {value!r}")
        return value
    if t == "BIGINT":
        if isinstance(value, bool) or not isinstance(value, int):
            raise BindingError(f"{name}: expected integer, got {value!r}")
        return value
    if t == "DOUBLE":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BindingError(f"{name}: expected number, got {value!r}")
        return float(value)
    if t == "DATE":
        if isinstance(value, dt.datetime):
            raise BindingError(f"{name}: expected a date, got a datetime")
        if isinstance(value, dt.date):
            return value
        if isinstance(value, str):
            try:
                return dt.date.fromisoformat(value)
            except ValueError:
                raise BindingError(f"{name}: {value!r} is not an ISO date (YYYY-MM-DD)") from None
        raise BindingError(f"{name}: expected a date, got {value!r}")
    if t == "TIMESTAMP":
        if isinstance(value, dt.datetime):
            return value
        if isinstance(value, str):
            try:
                return dt.datetime.fromisoformat(value)
            except ValueError:
                raise BindingError(f"{name}: {value!r} is not an ISO timestamp") from None
        raise BindingError(f"{name}: expected a timestamp, got {value!r}")
    raise BindingError(f"{name}: unsupported parameter type {t}")


def coerce(spec: RuntimeParameter, value: Any) -> Any:
    t = spec.sql_type
    if value is None:
        if t.endswith("[]"):
            raise BindingError(f"{spec.name}: list may be empty but not null")
        if not spec.nullable and spec.kind not in ("range_min", "range_max"):
            raise BindingError(f"{spec.name}: null is not allowed")
        return None
    if t.endswith("[]"):
        if not isinstance(value, (list, tuple)):
            raise BindingError(f"{spec.name}: expected a list, got {value!r}")
        out = [_scalar(v, t[:-2], spec.name) for v in value]
        if any(v is None for v in out):
            raise BindingError(f"{spec.name}: list items may not be null")
        return out
    v = _scalar(value, t, spec.name)
    if spec.allowed_values is not None and v not in spec.allowed_values:
        raise BindingError(f"{spec.name}: {value!r} is not one of {spec.allowed_values}")
    return v


def bind(specs: Iterable[RuntimeParameter], values: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Defaults for every placeholder, overridden by validated ``values``."""
    specs = {s.name: s for s in specs}
    values = dict(values or {})
    unknown = sorted(set(values) - set(specs))
    if unknown:
        raise BindingError(f"unknown parameters {unknown}")
    out = {}
    for name, s in specs.items():
        out[name] = coerce(s, values[name]) if name in values else coerce(s, _default(s))
    return out


def _default(s: RuntimeParameter) -> Any:
    d = s.default
    if isinstance(d, str) and s.sql_type == "DATE":
        return dt.date.fromisoformat(d)
    if isinstance(d, str) and s.sql_type == "TIMESTAMP":
        return dt.datetime.fromisoformat(d)
    return d
