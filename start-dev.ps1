# ============================================================
# IntentShield Arena — Start Backend & Frontend (Windows)
# ============================================================
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"

if (!(Test-Path $VenvPython)) {
    throw "Backend virtualenv not found. Run .\setup.ps1 first."
}

Write-Host "Starting IntentShield Arena..." -ForegroundColor Cyan
Write-Host "  Backend API : http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/docs)" -ForegroundColor Green
Write-Host "  Frontend UI : http://localhost:5173" -ForegroundColor Green

$BackendJob = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory (Join-Path $RootDir "backend") `
    -WindowStyle Hidden `
    -PassThru

try {
    Push-Location (Join-Path $RootDir "frontend")
    npm run dev
} finally {
    Pop-Location
    if ($BackendJob -and !$BackendJob.HasExited) {
        Stop-Process -Id $BackendJob.Id -Force
    }
}
