"""Error contract. Every failure leaves the API as {"error": {"code", "message", "details"}}.

Messages are written for clients: no stack traces, no absolute paths, no credentials.
"""
from __future__ import annotations

from typing import Any, Optional


class BackendError(Exception):
    code = "backend_error"
    status = 500

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def body(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class UnknownDashboard(BackendError):
    code, status = "unknown_dashboard", 404


class UnknownQuery(BackendError):
    code, status = "unknown_query", 404


class UnknownCard(BackendError):
    code, status = "unknown_card", 404


class InvalidRequest(BackendError):
    code, status = "invalid_request", 422


class UnknownParameter(BackendError):
    code, status = "unknown_parameter", 422


class InvalidParameter(BackendError):
    code, status = "invalid_parameter", 422


class UnsupportedQuery(BackendError):
    code, status = "unsupported_query", 422


class MissingDataSource(BackendError):
    code, status = "missing_data_source", 424


class SchemaMismatch(BackendError):
    code, status = "schema_mismatch", 424


class QueryExecutionFailed(BackendError):
    code, status = "query_execution_failed", 500


class ConfigurationError(BackendError):
    code, status = "configuration_error", 503
