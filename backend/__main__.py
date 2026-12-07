"""Start the API server.

    python -m backend                         # uses ./backend_config.json, http://127.0.0.1:8000/docs
    python -m backend --config other.json --port 8001
"""
from __future__ import annotations

import argparse
import os

import uvicorn

from .config import ENV_CONFIG


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="backend", description="TWB migrator API server (Phase 4)")
    ap.add_argument("--config", help=f"backend config JSON (default: ${ENV_CONFIG} or ./backend_config.json)")
    ap.add_argument("--host", default="127.0.0.1", help="bind address (default 127.0.0.1: this computer only)")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    if args.config:
        os.environ[ENV_CONFIG] = args.config
    uvicorn.run("backend.app:app_from_env", factory=True, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
