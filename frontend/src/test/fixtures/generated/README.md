# Generated contract fixtures

This folder is filled by the backend, not by hand:

```powershell
# from the project root (twb-migrator\), with the Python venv active
python -m backend.export_frontend_fixtures
```

It records the real responses of every configured dashboard (list, detail, cards, chart-specs and
each card's execute call with default parameters). `src/test/contract.test.ts` validates them with
the app's zod schemas and binds every successful result to its ChartSpec. When this folder has no
JSON files, the contract tests are skipped (and say so).
