# twb-migrator

Reusable Tableau `.twb` → normalized JSON → SQL → API → ChartSpec → React renderer.
First fixture: `inputs/British Airways Reviews.twb`.

| Phase | Scope | Status |
|---|---|---|
| 1 | Parse + audit the TWB into a traceable IR | complete, verified locally |
| 2 | Dashboard layout extraction + normalization | complete, verified locally |
| 3 | SQL extraction, query reconstruction, data mapping | complete, verified locally |
| 4 | Backend server, SQL execution engine, REST API | complete, verified locally (236 tests) |
| 5 | ChartSpec layer + React/TypeScript/ECharts renderer | **written, NOT yet executed** — see `docs/PHASE5.md` |
| 6+ | Interactivity (filters, parameters, actions) | not started |

Requires Python 3.10+ (verified on 3.13). Phase 5 frontend also needs Node.js 22 LTS (npm 10+). All paths are relative to the project root.

## Windows (PowerShell, VS Code terminal)
```powershell
cd path\to\twb-migrator
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Phase 1 + Phase 2 in one command
python -m extractor "inputs\British Airways Reviews.twb" -o "output\british_airways_reviews" --inventory "inputs\british_airways_twb_inventory.json"
# Phase 3: reads the Phase 1/2 JSON in that folder and writes the query files next to it
python -m compiler "output\british_airways_reviews"

python -m extractor.export_schemas --check   # expect: schemas up to date
python -m compiler.export_schemas --check    # expect: schemas up to date
python -m pytest -q                          # expect: 236 passed (30 P1 + 82 P2 + 85 P3 + 39 P4)

# Phase 4: start the API (reads backend_config.json), then open http://127.0.0.1:8000/docs
python -m backend
```
Or run everything with `.\run_phase4.ps1` (regenerates outputs, runs the tests, starts the server;
`run_phase1.ps1` - `run_phase3.ps1` still work). Stop the server with Ctrl+C.
If you obtain the source CSVs, put `ba_reviews.csv` and `Countries.csv` in one folder and run
`python -m compiler "output\british_airways_reviews" --data-dir "C:\path\to\folder"` (add
`--date-format "%d/%m/%Y"` to force a date format). For the API, copy them into
`data\british_airways_reviews\` instead; the backend picks them up on the next request.

Options: `--canvas 1200x700` supplies a reference canvas for dashboards that are
not fixed-size (recorded as `reference_source: "user-supplied"`);
`--phase1-only` skips the layout outputs.

## macOS / Linux
```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m extractor "inputs/British Airways Reviews.twb" -o output/british_airways_reviews \
    --inventory inputs/british_airways_twb_inventory.json
python -m pytest -q
```

Outputs are written with LF line endings on every OS, so regenerated files are
byte-identical to the shipped ones and the manifest hashes match.

## Outputs (`output/british_airways_reviews/`)
| File | Phase | Contents |
|---|---|---|
| `workbook.json` + split files (`dashboard.json`, `worksheets.json`, ...) | 1 | Traceable workbook IR |
| `inventory_audit.json` / `.md` | 1 | Starter inventory vs XML |
| `manifest.json` | 1 | Hashes of the Phase 1 files |
| `dashboard_layout.json` | 2 | Canvas, coordinate system, every component with geometry, box model, content refs, dependencies |
| `layout_tree.json` | 2 | Container hierarchy only |
| `layout_diagnostics.json` | 2 | Summary of checks + every layout finding |
| `layout_tree.txt` | 2 | Printable tree in snapped pixels |
| `layout_manifest.json` | 2 | Hashes of the Phase 2 files |
| `query_objects.json` | 3 | One Query Object per worksheet: tables, columns, dimensions, measures, calcs, joins, filters, sort, output schema, validation |
| `sql_queries.json` | 3 | Parameterized DuckDB SQL per query + the shared runtime-parameter registry + display SQL with defaults |
| `query_mapping.json` | 3 | Dashboard card / control / action → query ids and runtime parameters |
| `query_diagnostics.json` | 3 | Blockers, unverified semantics, unsupported features, per-query confidence levels |
| `query_report.md` | 3 | Human-readable report: which queries are executable / blocked, and why |
| `query_manifest.json` | 3 | Hashes of the Phase 3 files |

JSON Schemas for the Phase 2 files are in `schemas/` (generated from the
Pydantic models: `python -m extractor.export_schemas`).

## Modules
| Module | Phase | Responsibility |
|---|---|---|
| `extractor/parse_workbook.py` | 1 | Safe XML load, field-ref + shelf parsing, styles, formatted text |
| `extractor/extract_dashboard.py` | 1 | Dashboards, zone tree, zone roles |
| `extractor/extract_worksheets.py` | 1 | Shelves, panes, marks, encodings, filters, sorts, slices, styles |
| `extractor/extract_datasources.py` | 1 | Tables, fields, calculations, bins, relationships, extract, parameters, shared filters |
| `extractor/extract_actions.py` | 1 | Actions + effective targets |
| `extractor/extract_datagraph.py` | 1 | Dynamic bindings (axis title ← parameter) |
| `extractor/normalize.py` | 1 | Assembly, flags, Phase 1 JSON output |
| `extractor/audit.py` | 1 | Inventory vs XML audit |
| `extractor/schema.py` | 1 | Phase 1 Pydantic IR (schema 0.1.0) |
| `extractor/layout_schema.py` | 2 | Phase 2 Pydantic IR (schema 0.2.0) |
| `extractor/layout.py` | 2 | Coordinate system, sizing, geometry, positioning, box model, checks, writers |
| `extractor/export_schemas.py` | 2 | Writes / checks `schemas/*.schema.json` |
| `extractor/__main__.py` | 1+2 | CLI |
| `compiler/query_schema.py` | 3 | Query Object / SQL / mapping / diagnostics Pydantic IR (schema 0.3.0) |
| `compiler/symbols.py` | 3 | Field resolution: Tableau references → typed symbols, table bindings |
| `compiler/tableau_expr.py` | 3 | Tableau formula tokenizer + parser (AST) |
| `compiler/calc_translator.py` | 3 | Modular calc translators (`tableau`, `categorical-bin`), function whitelist, unsupported detection |
| `compiler/query_planner.py` | 3 | Worksheet → plan: dims/measures, FROM (relationships, physical joins, custom SQL), filters, actions, sort |
| `compiler/sql_compiler.py` | 3 | Plan → SQLGlot AST → DuckDB SQL; display SQL |
| `compiler/bindings.py` | 3 | Validates runtime values against parameter specs |
| `compiler/validation.py` | 3 | Syntax, schema-bound (empty declared tables) and optional data execution checks |
| `compiler/build.py` | 3 | Orchestration, card mapping, diagnostics, writers, report |
| `compiler/export_schemas.py` | 3 | Writes / checks Phase 3 JSON Schemas |
| `compiler/__main__.py` | 3 | CLI |

## Phase 2 layout rules (evidence-based, workbook-agnostic)
* **Coordinates:** `<zones is-pixels="true">` ⇒ pixels; otherwise normalized
  0..100000 of the canvas (both defined in Tableau's TWB XSD). Observed extents
  are checked; out-of-range values are errors.
* **Canvas:** only `sizing-mode="fixed"` gives a reference canvas. For
  `range` / `automatic` / `vscroll` the canvas-dependent values stay `null`
  with a `NO_REFERENCE_CANVAS` diagnostic, unless `--canvas` is given.
* **Pixels:** `pixels` is exact; `pixels_snapped` rounds *edges* (half-up),
  so neighbours that touch in Tableau still touch after rounding.
* **Floating vs tiled:** the TWB schema has no floating attribute. Zones
  nested in a container are tiled (structural). Top-level zones are floating
  except the first `layout-basic` (Tableau's tiled root); this convention is
  marked `evidence_level: "inferred"`.
* **Box model:** only values present in `<zone-style>`; absent stays `null`
  (Tableau default), per-side values override shorthands.
* **Layout ≠ chart:** components reference worksheets by name; chart
  configuration stays in `worksheets.json`.

### British Airways findings
* Fixed 1200×700; normalized units; every top-level edge within 0.004px of a
  whole pixel.
* No tiled root: all 7 top-level zones are floating; the 6 sidebar controls are
  tiled in vertical container #10, which they fill exactly.
* Sidebar offset: container #10 is stored at y=14571 (102px) while the title
  ends at 14286 (100px) → 2px gap; it ends 3px above the canvas bottom. The
  container has no padding/margin and its children tile it exactly, so the
  offset is the container's own stored geometry. The children's `margin=4`
  is an inset inside each child.
* No overlaps of any kind; no errors.

## Phase 4 backend
* `backend_config.json` lists the workbooks to serve: `output_dir` (Phase 1-3 JSON), `data_dir`
  (the only folder data files are read from), `data_label` (`user-supplied` or `synthetic-fixture`)
  and optional `date_format`. Relative paths resolve against the config file. Override the file with
  `TWB_BACKEND_CONFIG`, limits with `TWB_BACKEND_MAX_ROWS` / `TWB_BACKEND_DEFAULT_LIMIT`.
* Shipped config serves **British Airways** (data folder empty → every query answers
  `424 missing_data_source`) and the **SYNTHETIC sales** workbook (synthetic CSVs; every result carries
  `data_provenance.synthetic = true`).
* CSVs are loaded by column **name** with strict declared types; dates are ISO or follow the workbook
  locale (`en_GB` = day first); problems are reported as `schema_mismatch`, never coerced.
* Queries run on a read-only DuckDB connection with file access disabled; only registry SQL runs.
* Contract, error codes and examples: `docs/API.md`, real responses: `docs/api_examples/`.

| Module | Responsibility |
|---|---|
| `datasources/csv_loader.py` | Schema-checked CSV loading (shared with Phase 3 `--data-dir`) |
| `backend/config.py` | Settings file + env overrides, trusted folders only |
| `backend/catalog.py` | Loads the 7 JSON files per workbook, cross-checks them, indexes dashboard → card → query → SQL |
| `backend/datasource.py` | Connectors (CSV), schema validation, read-only DuckDB per datasource, reload on file change |
| `backend/engine.py` | Parameter validation (Phase 3 binder), execution, pagination, provenance, batch |
| `backend/serialization.py` | DuckDB values/types → JSON |
| `backend/schemas.py` | API request/response models |
| `backend/errors.py` | Error codes and HTTP statuses |
| `backend/app.py`, `backend/__main__.py` | FastAPI routes / server start |

## Phase 5 renderer (untested until run locally)
* `vizspec/` (Python) turns each worksheet + query into a library-independent **ChartSpec**
  (kind, bindings, colours, formats, titles, inference confidence). Served by
  `GET /api/dashboards/{id}/chart-specs`; `python -m vizspec <output_dir>` writes `chart_specs.json`.
* `frontend/` (React 19 + TypeScript + Vite + ECharts) renders any dashboard the backend serves:
  layout from Phase 2 JSON, data from Phase 4, chart from ChartSpec. Nothing workbook-specific is
  in the frontend code (guarded by `src/test/noHardcoding.test.ts`).
* Commands, architecture, fallbacks and limitations: **`docs/PHASE5.md`**. Runner: `.\run_phase5.ps1`.

## Phase 3 confidence levels
`metadata_extracted` → `sql_generated` → `sql_syntax_validated` (SQLGlot round-trip) →
`sql_schema_bound` (DuckDB runs it on empty tables built from the declared schema) →
`sql_execution_validated` (only with real data via `--data-dir`) →
`results_validated_against_tableau` (never claimed: no Tableau output exists).
British Airways: all 4 queries reach `sql_schema_bound`; status `blocked_missing_data`.

## Open blockers (by design, not fabricated)
CSV data, the Hyper extract, map geometry, rendered mark types (`Automatic`),
relationship cardinality, Tableau collation semantics.
