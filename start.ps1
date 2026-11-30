# Starts Agent Runtime (:8001), Backend API (:8000), and Frontend Vite (:5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Error "Virtual environment not found at $venvPython. Run: python -m venv .venv && .venv\Scripts\pip install -r backend\requirements.txt"
    exit 1
}

Write-Host "Starting Agent Runtime on http://127.0.0.1:8001 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\agent-runtime'; & '$venvPython' -m uvicorn server:app --host 127.0.0.1 --port 8001"

Write-Host "Starting Backend API on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; & '$venvPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

Write-Host "Starting Frontend Studio on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"

