$ErrorActionPreference = "Stop"
Write-Host "Starting EVOLIA Digital Universe Server on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Set-Location -Path "$PSScriptRoot\backend"
python -m uvicorn evolia.main:app --host 127.0.0.1 --port 8000
