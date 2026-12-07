# Phases 1-3 for British Airways Reviews.twb, then the full test suite.
# Run from the project root:  .\run_phase3.ps1
# Optional: .\run_phase3.ps1 -DataDir "C:\path\to\csvs"   (folder with ba_reviews.csv and Countries.csv)
param([string]$DataDir = "")
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$out = "output\british_airways_reviews"

python -m extractor "inputs\British Airways Reviews.twb" -o $out --inventory "inputs\british_airways_twb_inventory.json"
if ($LASTEXITCODE -ne 0) { throw "Phase 1/2 extraction failed" }

if ($DataDir -ne "") { python -m compiler $out --data-dir $DataDir } else { python -m compiler $out }
if ($LASTEXITCODE -ne 0) { throw "Phase 3 query build failed" }

python -m extractor.export_schemas --check
if ($LASTEXITCODE -ne 0) { throw "Phase 2 JSON schemas are stale" }
python -m compiler.export_schemas --check
if ($LASTEXITCODE -ne 0) { throw "Phase 3 JSON schemas are stale" }

python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
