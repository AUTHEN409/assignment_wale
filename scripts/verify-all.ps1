# Run Phase 1 verification checks across backend and frontend
$ErrorActionPreference = "Stop"

Write-Host "==> Backend compile & tests" -ForegroundColor Cyan
Push-Location (Join-Path $PSScriptRoot "..\backend")
python -m compileall -q app
pytest
Pop-Location

Write-Host "==> Frontend checks" -ForegroundColor Cyan
Push-Location (Join-Path $PSScriptRoot "..\frontend")
npm run typecheck
npm run lint
npm run test
npm run build
Pop-Location

Write-Host "All Phase 1 verification checks passed." -ForegroundColor Green
