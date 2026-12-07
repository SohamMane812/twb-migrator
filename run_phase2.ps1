# Phase 1 + Phase 2: extract and normalize British Airways Reviews.twb, then test.
# Run from the project root:  .\run_phase2.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

python -m extractor "inputs\British Airways Reviews.twb" `
    -o "output\british_airways_reviews" `
    --inventory "inputs\british_airways_twb_inventory.json"
if ($LASTEXITCODE -ne 0) { throw "Extraction failed" }

python -m extractor.export_schemas --check
if ($LASTEXITCODE -ne 0) { throw "JSON schemas are stale: run  python -m extractor.export_schemas" }

python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
