"""DuckDB values -> JSON-safe values, and DuckDB type names -> JSON value kinds."""
from __future__ import annotations

import datetime as dt
import decimal
import math
import uuid
from typing import Any

JSON_KIND = {
    "VARCHAR": "string", "BOOLEAN": "boolean",
    "TINYINT": "integer", "SMALLINT": "integer", "INTEGER": "integer", "BIGINT": "integer", "HUGEINT": "integer",
    "UTINYINT": "integer", "USMALLINT": "integer", "UINTEGER": "integer", "UBIGINT": "integer", "UHUGEINT": "integer",
    "FLOAT": "number", "DOUBLE": "number",
    "DATE": "date", "TIMESTAMP": "date-time", "TIMESTAMP WITH TIME ZONE": "date-time", "TIME": "time",
}


def json_kind(sql_type: str) -> str:
    t = sql_type.upper()
    if t.startswith("DECIMAL"):
        return "decimal-string"  # exact value as a string; never rounded through float
    if t.endswith("[]"):
        return "array"
    return JSON_KIND.get(t, "string")


def to_json(v: Any, problems: dict) -> Any:
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        if math.isfinite(v):
            return v
        problems["non_finite"] = problems.get("non_finite", 0) + 1
        return None
    if isinstance(v, decimal.Decimal):
        return str(v)
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, (list, tuple)):
        return [to_json(x, problems) for x in v]
    if isinstance(v, dict):
        return {str(k): to_json(x, problems) for k, x in v.items()}
    return str(v)
