# Phase 5 — ChartSpec layer and React rendering engine

> **Status: written, NOT executed.** None of the Phase 5 code (Python `vizspec`, the new backend
> endpoint, CORS, the fixture exporter, the React frontend, or any of its tests) has been run.
> Everything below describes the *intended* behaviour. It becomes "verified" only after it has
> been run locally and the output checked. Phases 1–4 are unchanged and were verified locally
> (236 tests).

## 1. Architecture

```
TWB ─► Phase 1 IR ─► Phase 2 layout ─► Phase 3 query objects + SQL ─► Phase 4 API
                                   │                         │
                                   └──── vizspec (Python) ───┴─► ChartSpec  (GET /chart-specs)
                                                                    │
Browser:  API client (zod) ─► DashboardModel ─► LayoutRenderer ─► zone registry ─► VisualizationCard
                                                                         │
                                       execute (POST, default params) ──► chartModel ─► viz registry
                                                                                         ├ KpiRenderer
                                                                                         ├ TableRenderer
                                                                                         ├ EChartsRenderer (bar/line/scatter)
                                                                                         └ MapRenderer (Natural Earth shapes)
```

The four concerns are kept apart:

| Concern | Lives in | Knows about |
|---|---|---|
| Layout (where) | `frontend/src/layout/*`, Phase 2 JSON | zones, geometry, box model |
| Chart configuration (what) | `vizspec/` → ChartSpec | worksheet shelves, marks, encodings, styles |
| Data (rows) | Phase 4 `/execute` | SQL, parameters, provenance |
| Drawing (how) | `frontend/src/viz/echartsAdapter.ts` | ECharts only |

ChartSpec contains no ECharts concepts. Changing the chart library means replacing
`echartsAdapter.ts`, `EChart.tsx` and the registry entries in `renderers.tsx`.

### Why ChartSpec is built in Python
Worksheet metadata (shelves, mark classes, encodings, style rules, datagraph bindings) is in the
Phase 1 IR. Building the spec next to it avoids re-implementing the Tableau model in TypeScript.
The frontend only *binds* rows to the spec (`chartModel.ts`) and *adapts* to ECharts.

## 2. Chart type resolution (`vizspec/builder.py`)
Tableau's `Automatic` mark is resolved at render time by Tableau and is **not stored** in the TWB.
The builder uses explicit evidence first and labels every inference:

| Order | Rule | Result | Confidence |
|---|---|---|---|
| 1 | Phase 3 marked the query unsupported (e.g. table calculation) | `unresolved` | none |
| 2 | Explicit mark class (Bar, Line, Circle, Text, Map …) | that kind | explicit |
| 3 | Generated latitude/longitude + geographic role | `filled_map` (or `symbol_map`) | medium |
| 4 | Measure Names + Measure Values on text | `kpi` (one row) / `table` | high |
| 5 | Continuous date vs measure | `line` | high |
| 6 | One discrete dimension vs measure(s) | `bar` (faceted for several measures) | high |
| 7 | Measure vs measure | `scatter` | medium |
| 8 | Discrete fields on text only | `table` | medium |
| 9 | Anything else | `unresolved` | none |

Each spec carries `inference.rule`, `evidence` and `caveats`; the card shows a chip
(e.g. "inferred bar · high") and the inspector shows the full list.

## 3. Card states
| State | Trigger | Shows |
|---|---|---|
| loading | request in flight | spinner |
| success | 200 with rows | the chart |
| empty | 200 with 0 rows | "No rows for the current filters." |
| missing data | 424 `missing_data_source` | required sources and their state — no chart, nothing invented |
| schema mismatch | `schema_mismatch` | the backend message |
| unsupported | `unsupported_query` or unresolved ChartSpec | the reasons; the query is not executed |
| error | anything else, including a ChartSpec/result column mismatch | code + message |

## 4. Traceability chain (what the inspector shows when a zone is clicked)
1. **TWB zone** — Phase 2 `source.xpath` + line.
2. **Normalized component** — id, type, positioning mode and evidence, pixel box.
3. **Card / worksheet** — `card_id`, `worksheet_id`.
4. **ChartSpec** — kind, resolution, confidence, rule, evidence, fallbacks.
5. **Query / API** — `query_id`, metadata status, live HTTP status, row count, synthetic flag,
   link to `GET /api/queries/{query_id}/metadata`.
6. **Control** (for control zones) — runtime parameters and the cards they would affect.
7. **React component** — registry entry name and visualization renderer.

*Expected* for British Airways: four cards, all ending in `424 missing_data_source`, kinds KPI,
line, filled map and bar. *Expected* for SYNTHETIC sales: four charts with
`synthetic: true`, and the Ranked card unresolved (`query_unsupported`). Neither has been seen
running yet.

## 5. Fallbacks (used only where the workbook says nothing)
| Item | Fallback | Where |
|---|---|---|
| Canvas background | `#ffffff` | `LayoutRenderer.tsx` `CANVAS_FALLBACK_BACKGROUND` |
| Text size without `fontsize` | 10 pt | `TextZone.tsx` `TEXT_FALLBACK_PT` |
| Title size without style | 10 pt | `VisualizationCard.tsx` `TITLE_FALLBACK_PT` |
| Font family | system UI stack | `echartsAdapter.ts` `FONT_FAMILY`, `app.css` |
| Number format without one | max 2 decimals, en-US | `format.ts` |
| Colours without an encoding | ECharts default palette | adapter |
| Map shapes | Natural Earth 1:110m (world-atlas 2.0.2) | `geo.ts` |
| Axis/grid styling not stated | ECharts default | adapter |

## 6. Interpretations (inferred, not stated by Tableau documentation)
* Zone-style `margin` is treated as Tableau's **outer padding** (inset before border/background).
* `fontalignment` 0/1/2 → left/center/right.
* Font sizes are points (`pt`), so the browser's px conversion applies.
* Numbers are formatted with a fixed en-US locale (the workbook locale is not applied).
* A `symbol_map` is drawn with the same country shapes in Phase 5 (no separate symbol layer yet); the filled-vs-symbol choice is a caveat in the spec.
* Map names are matched exactly to Natural Earth names; unmatched names are listed under the map.

## 7. Controls are preview-only
Parameter and filter zones render inside a disabled `<fieldset>` with a "preview only" chip,
showing the label, mode, defaults and allowed values from the backend. Cards always execute with
the default parameters. Interaction is Phase 6.

## 8. Fit to window
"Actual size" draws the workbook canvas 1:1; "Fit to window" applies one uniform CSS scale
(`min(availableW/canvasW, availableH/canvasH)`), so proportions never distort. Charts are SVG, so
they stay sharp when scaled. Dashboards without a fixed size fill the viewport instead.

## 9. CORS
In development the Vite server proxies `/api` and `/health` to `VITE_BACKEND_URL`
(default `http://127.0.0.1:8000`), so the browser makes same-origin calls and CORS is not used.
For direct calls (set `VITE_API_BASE_URL`), the backend allows only the origins listed in
`backend_config.json` → `cors_origins` (default `http://localhost:5173`, `http://127.0.0.1:5173`).
`*`, paths and non-list values are rejected at startup. Methods GET/POST, header Content-Type,
no credentials.

## 10. Tests (written, not run)
Python (`tests/`): `test_vizspec.py` (~15), `test_backend_phase5.py` (7). Expected total about
258 — unverified.

Frontend (`frontend/src/**/*.test.ts(x)`, Vitest + Testing Library + jsdom):

| File | Covers |
|---|---|
| `api/client.test.ts` | schema validation, error mapping, POST body, URL encoding |
| `layout/geometry.test.ts` | canvas choice, boxes, relative positions, fit scale, render order |
| `layout/LayoutRenderer.test.tsx` | DOM nesting, positions, z-order, margin inset, registry, preview-only controls |
| `registry/componentRegistry.test.ts` | type → component mapping, unknown types, extension |
| `viz/format.test.ts`, `viz/chartModel.test.ts` | formatting, binding by column name, binding errors |
| `viz/echartsAdapter.test.ts` | bar/facet/line/map options |
| `viz/EChart.test.tsx`, `viz/geo.test.ts` | resize handling, map-name matching |
| `viz/VisualizationCard.test.tsx` | loading → success, 424, unsupported, error, empty, unresolved, KPI |
| `App.test.tsx` | discovery, selection, synthetic banner, missing-data dashboard, offline backend |
| `test/contract.test.ts` | real backend responses (after `python -m backend.export_frontend_fixtures`) |
| `test/noHardcoding.test.ts` | no workbook names/ids in application code |

The controlled fixtures in `src/test/fixtures/controlled.ts` are hand-written and synthetic.

## 11. Known limitations
* No interactivity (filters, parameters, actions, highlighting, tooltips beyond ECharts defaults).
* Tableau's own map geometry, map styling and background tiles are not reproduced.
* Legends are placeholders; reference lines, trend lines, dual axes, table calculations and LOD
  expressions are not drawn.
* Fonts, padding inside charts and axis tick choices will differ from Tableau.
* Visual fidelity has not been compared with Tableau (no screenshots exist yet). Please share
  screenshots of the running app so they can be compared.

## 12. Commands (Windows PowerShell)
Backend terminal, from `twb-migrator\`:
```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\run_phase5.ps1            # regenerate outputs, ChartSpecs, pytest, fixtures, start API
```
Frontend terminal, from `twb-migrator\frontend\`:
```powershell
npm install
npm test
npm run typecheck
npm run dev                 # http://127.0.0.1:5173
```
