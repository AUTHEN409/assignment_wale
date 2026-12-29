# Start the FastAPI backend locally with auto-reload
Set-Location (Join-Path $PSScriptRoot "..\backend")
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
