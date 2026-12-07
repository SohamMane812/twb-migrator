# Phase 1: extract British Airways Reviews.twb and run the test suite.
# Run from the project root:  .\run_phase1.ps1
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

python -m extractor "inputs\British Airways Reviews.twb" `
    -o "output\british_airways_reviews" `
    --inventory "inputs\british_airways_twb_inventory.json"
if ($LASTEXITCODE -ne 0) { throw "Extraction failed" }

python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
