# Phase 5 (backend side): regenerate Phases 1-3 outputs, write ChartSpecs, run the Python tests,
# export frontend contract fixtures, then start the API server.
# Run from the project root with the venv active:   .\run_phase5.ps1
#                                                    .\run_phase5.ps1 -SkipTests
# The frontend runs in a SECOND terminal:  cd frontend ; npm install ; npm test ; npm run dev
param([switch]$SkipTests, [int]$Port = 8000)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$workbooks = @(
    @{ twb = "inputs\British Airways Reviews.twb"; out = "output\british_airways_reviews"; extra = @("--inventory", "inputs\british_airways_twb_inventory.json") },
    @{ twb = "tests\fixtures\SYNTHETIC_sales_semantics.twb"; out = "output\synthetic_sales_semantics"; extra = @() }
)
foreach ($w in $workbooks) {
    python -m extractor $w.twb -o $w.out @($w.extra)
    if ($LASTEXITCODE -ne 0) { throw "Phase 1/2 failed: $($w.twb)" }
    python -m compiler $w.out
    if ($LASTEXITCODE -ne 0) { throw "Phase 3 failed: $($w.out)" }
    python -m vizspec $w.out
    if ($LASTEXITCODE -ne 0) { throw "Phase 5 ChartSpec build failed: $($w.out)" }
}

if (-not $SkipTests) {
    python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Python tests failed" }
}

python -m backend.export_frontend_fixtures
if ($LASTEXITCODE -ne 0) { throw "Fixture export failed" }

Write-Host "Starting API on http://127.0.0.1:$Port  (Swagger UI: /docs, Ctrl+C to stop)"
Write-Host "Now open a second terminal:  cd frontend ; npm run dev   ->  http://127.0.0.1:5173"
python -m backend --config backend_config.json --port $Port
