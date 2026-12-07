"""Backend settings.

Configuration is a JSON file (default ``backend_config.json`` in the current
folder, or the path in ``TWB_BACKEND_CONFIG``). Relative paths inside it are
resolved against the config file's own folder, so the project stays portable.
Only folders named here are ever read: API requests cannot supply paths.

    {
      "workbooks": [
        {"id": "british_airways_reviews",
         "output_dir": "output/british_airways_reviews",
         "data_dir": "data/british_airways_reviews",
         "data_label": "user-supplied",
         "date_format": null}
      ],
      "cache_dir": ".cache/backend",
      "default_limit": 1000,
      "max_rows": 5000,
      "cors_origins": ["http://localhost:5173", "http://127.0.0.1:5173"]
    }

Environment overrides: TWB_BACKEND_MAX_ROWS, TWB_BACKEND_DEFAULT_LIMIT.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .errors import ConfigurationError

DATA_LABELS = ("user-supplied", "synthetic-fixture")
DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
ENV_CONFIG = "TWB_BACKEND_CONFIG"


@dataclass
class WorkbookConfig:
    id: str
    output_dir: Path
    data_dir: Optional[Path]
    data_label: str = "user-supplied"
    date_format: Optional[str] = None


@dataclass
class Settings:
    workbooks: list[WorkbookConfig]
    cache_dir: Path
    default_limit: int = 1000
    max_rows: int = 5000
    config_name: str = ""  # file name only, never the full path
    problems: list[str] = field(default_factory=list)
    # Phase 5: browser origins allowed to call the API directly (the Vite dev server proxies
    # /api, so CORS is only needed when VITE_API_BASE_URL points straight at the backend).
    cors_origins: list[str] = field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))


def _int_env(name: str, default: int) -> int:
    v = os.environ.get(name)
    if v is None:
        return default
    if not v.isdigit() or int(v) <= 0:
        raise ConfigurationError(f"environment variable {name} must be a positive integer")
    return int(v)


def load_settings(path: Optional[Path | str] = None) -> Settings:
    p = Path(path or os.environ.get(ENV_CONFIG) or "backend_config.json")
    if not p.is_file():
        raise ConfigurationError(f"backend configuration file '{p.name}' was not found",
                                 {"hint": f"create it or set {ENV_CONFIG}"})
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ConfigurationError(f"backend configuration file '{p.name}' is not valid JSON") from None
    base = p.resolve().parent
    if not isinstance(raw, dict) or not isinstance(raw.get("workbooks"), list):
        raise ConfigurationError("configuration must be an object with a 'workbooks' list")
    seen, wbs = set(), []
    allowed = {"id", "output_dir", "data_dir", "data_label", "date_format"}
    for i, w in enumerate(raw["workbooks"]):
        if not isinstance(w, dict) or not w.get("id") or not w.get("output_dir"):
            raise ConfigurationError(f"workbooks[{i}] needs 'id' and 'output_dir'")
        extra = set(w) - allowed
        if extra:
            raise ConfigurationError(f"workbooks[{i}] has unknown keys {sorted(extra)}")
        wid = str(w["id"])
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", wid):
            raise ConfigurationError(f"workbook id {wid!r} may only use letters, digits, '_', '-', '.'")
        if wid in seen:
            raise ConfigurationError(f"duplicate workbook id {wid!r}")
        seen.add(wid)
        label = w.get("data_label", "user-supplied")
        if label not in DATA_LABELS:
            raise ConfigurationError(f"workbook {wid!r}: data_label must be one of {list(DATA_LABELS)}")
        wbs.append(WorkbookConfig(id=wid, output_dir=(base / w["output_dir"]).resolve(),
                                  data_dir=(base / w["data_dir"]).resolve() if w.get("data_dir") else None,
                                  data_label=label, date_format=w.get("date_format")))
    s = Settings(workbooks=wbs, cache_dir=(base / raw.get("cache_dir", ".cache/backend")).resolve(),
                 default_limit=int(raw.get("default_limit", 1000)), max_rows=int(raw.get("max_rows", 5000)),
                 config_name=p.name)
    origins = raw.get("cors_origins", list(DEFAULT_CORS_ORIGINS))
    if not isinstance(origins, list) or not all(isinstance(o, str) and re.fullmatch(r"https?://[^/\s]+", o)
                                                for o in origins):
        raise ConfigurationError("cors_origins must be a list of origins like 'http://localhost:5173' "
                                 "(scheme://host[:port], no path, no '*')")
    s.cors_origins = list(origins)
    s.max_rows = _int_env("TWB_BACKEND_MAX_ROWS", s.max_rows)
    s.default_limit = _int_env("TWB_BACKEND_DEFAULT_LIMIT", s.default_limit)
    if s.default_limit <= 0 or s.max_rows <= 0 or s.default_limit > s.max_rows:
        raise ConfigurationError("default_limit and max_rows must be positive and default_limit <= max_rows")
    return s
