# Backend API contract (Phase 4)

Base URL when run locally: `http://127.0.0.1:8000` · Swagger UI: `/docs` · OpenAPI: `/openapi.json`.
Real captured responses for every example below are in `docs/api_examples/`.

## Resolution chain

```
GET /api/dashboards                         -> dashboard_id
GET /api/dashboards/{dashboard_id}/cards    -> card_id, worksheet_id, query_id, layout geometry
GET /api/queries/{query_id}/metadata        -> runtime parameter specs, output schema, readiness
POST /api/queries/{query_id}/execute        -> columns, rows, effective parameters, provenance
```
Every id comes from the generated JSON: `dashboard_id` and `card_id` from `query_mapping.json`,
`worksheet_id` and `query_id` from `query_objects.json`, the SQL from `sql_queries.json`.
`card_id` = `<dashboard_id>/<zone id>`; `layout_ref` points into `dashboard_layout.json`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | configuration status, per-workbook load status and problems |
| GET | `/api/dashboards` | dashboards across all configured workbooks, with Phase 3 status counts and live `cards_execution_ready` |
| GET | `/api/dashboards/{dashboard_id}` | size, full Phase 2 layout, card mapping, controls, actions, accepted parameters |
| GET | `/api/dashboards/{dashboard_id}/cards` | visualization cards (query id, geometry, readiness, output schema), controls (parameter specs, affected cards), actions (targets) |
| GET | `/api/queries/{query_id}/metadata` | dimensions, measures, calcs, filters, output schema, parameter specs, read-only SQL, validation, readiness, diagnostics |
| POST | `/api/queries/{query_id}/execute` | validate + bind parameters, execute, return results |
| POST | `/api/dashboards/{dashboard_id}/execute` | run all (or listed) cards with one shared parameter state; partial failures allowed |

## Requests

```json
POST /api/queries/{query_id}/execute
{ "parameters": {"p_parameter_1": "Quantity"}, "card_id": "<optional>", "limit": 100, "offset": 0 }

POST /api/dashboards/{dashboard_id}/execute
{ "parameters": {"f_none_zone_nk_all": false, "f_none_zone_nk_values": ["Pacific"]}, "card_ids": null, "limit": 100 }
```
* Parameter names and types come from the query metadata (`parameters[]`: `name`, `kind`, `sql_type`,
  `default`, `allowed_values`, `nullable`, `owner`). Omitted names use their defaults.
* **Accepted names differ per query.** A parameter a query does not use is rejected
  (`unknown_parameter`); for example the British Airways `summary` card averages fixed rating columns
  and does not accept the "Pick a metric" parameter `p_parameter_1`. `example_request` in the metadata
  is a valid body for that query. Swagger's pre-filled body is `{"parameters": {}}` (all defaults),
  which every query accepts.
* Filters: categorical `*_all` (bool) + `*_values` (list); ranges `*_all`, `*_min`, `*_max`
  (ISO dates for date fields, `null` = open); actions `*_active` (bool) + `*_values` (list).
* Unknown names, wrong types, values outside `allowed_values` → **422**, never reset to a default.
* Unknown request fields (e.g. `sql`, a path) → **422** `invalid_request`. SQL is never accepted.
* Batch: values are validated once for the whole request; each card receives only the parameters
  its query declares (the rest are listed in `result.parameters.ignored`). That is how filter scope and
  action targeting from the metadata are preserved.

## Success: `ExecuteResponse`

| Field | Meaning |
|---|---|
| `query_id`, `card_id`, `workbook_id`, `worksheet{id,name}` | identity |
| `status` | `"ok"` |
| `columns[]` | `name`, `sql_type` (DuckDB), `json_type` (string/integer/number/date/date-time/decimal-string/boolean), `role`, `caption`, `field_instance`, `hidden` |
| `rows` | row-major arrays aligned with `columns`; dates are ISO strings |
| `row_count`, `offset`, `limit`, `has_more`, `next_offset` | pagination (`limit` defaults/caps come from the config) |
| `parameters` | `effective` bound values, `supplied`, `defaulted` (batch: `ignored`) |
| `filters[]` | each filter's `active` flag and bound values |
| `measure_names`, `client_side` | Measure Names column order; client-side requirements (e.g. geocoding) |
| `data_provenance` | `label`, `synthetic`, source file hashes/rows/date formats, `tableau_snapshot.results_validated_against_snapshot` (always `false` here) |
| `diagnostics[]` | Phase 3 warnings for this query (+ execution notes) |

Batch `DashboardExecuteResponse`: `status` = `complete` / `partial` / `failed`, `summary`,
`succeeded[]`, `failed[]`, `cards[]` with `ok` and either `result` (an ExecuteResponse) or `error`.

## Errors: `{"error": {"code", "message", "details"}}`

| HTTP | code | When |
|---|---|---|
| 404 | `unknown_dashboard` / `unknown_query` / `unknown_card` | id not in the generated JSON |
| 422 | `invalid_request` | malformed body, extra fields, bad limit/offset, card not showing that query |
| 422 | `unknown_parameter` | name not accepted by the query (details list `accepted`) |
| 422 | `invalid_parameter` | type / allowed value / nullability violation (details: `parameter`, `expected_type`, `allowed_values`) |
| 422 | `unsupported_query` | Phase 3 generated no SQL (details: `reasons`) |
| 424 | `missing_data_source` | required files absent (details: `required_sources[]` with `table`, `state`) |
| 424 | `schema_mismatch` | file present but columns missing or values not convertible (details per table/column) |
| 500 | `query_execution_failed` | database error (sanitized: no paths) |
| 503 | `configuration_error` | config missing/invalid, outputs inconsistent, SQL hash mismatch |
| 500 | `internal_error` | anything unexpected (no stack trace) |

## Safety
* Only SQL stored in `sql_queries.json` is executed, after checking its sha256 and that it is a single
  SELECT. `display_sql_with_defaults` is never executed.
* Data is loaded into a DuckDB file in the cache folder, then queried through a connection opened
  `read_only` with `enable_external_access=false` and `lock_configuration=true`.
* Files are read only from each workbook's configured `data_dir`, by their Tableau file names.
