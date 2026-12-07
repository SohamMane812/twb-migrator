# Phase 4: regenerate Phases 1-3 outputs, run all tests, then start the API server.
# Run from the project root:  .\run_phase4.ps1            (then open http://127.0.0.1:8000/docs)
#                             .\run_phase4.ps1 -SkipTests
param([switch]$SkipTests, [int]$Port = 8000)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

python -m extractor "inputs\British Airways Reviews.twb" -o "output\british_airways_reviews" --inventory "inputs\british_airways_twb_inventory.json"
if ($LASTEXITCODE -ne 0) { throw "Phase 1/2 failed (British Airways)" }
python -m compiler "output\british_airways_reviews"
if ($LASTEXITCODE -ne 0) { throw "Phase 3 failed (British Airways)" }

python -m extractor "tests\fixtures\SYNTHETIC_sales_semantics.twb" -o "output\synthetic_sales_semantics"
if ($LASTEXITCODE -ne 0) { throw "Phase 1/2 failed (synthetic)" }
python -m compiler "output\synthetic_sales_semantics"
if ($LASTEXITCODE -ne 0) { throw "Phase 3 failed (synthetic)" }

if (-not $SkipTests) {
    python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
}

Write-Host "Starting API on http://127.0.0.1:$Port  (Swagger UI: http://127.0.0.1:$Port/docs, Ctrl+C to stop)"
python -m backend --config backend_config.json --port $Port
