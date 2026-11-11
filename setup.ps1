# ============================================================
# IntentShield Arena (AgentBreak x IntentGuard) — Windows Setup
# ============================================================
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "==> Checking environment & prerequisites..." -ForegroundColor Cyan

# Copy .env.example ONLY if .env does not already exist
if (!(Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (edit .env to add GEMINI_API_KEY / PAYPAL_CLIENT_ID if desired)." -ForegroundColor Green
} else {
    Write-Host "Preserving existing .env file." -ForegroundColor Yellow
}

# Detect Python 3.11+ or uv
$HasUv = Get-Command uv -ErrorAction SilentlyContinue
if (!(Test-Path "backend\.venv\Scripts\python.exe")) {
    if ($HasUv) {
        Write-Host "==> Creating backend virtual environment via uv (Python 3.12)..." -ForegroundColor Cyan
        uv venv backend\.venv --python 3.12
    } else {
        Write-Host "==> Creating backend virtual environment via python -m venv..." -ForegroundColor Cyan
        python -m venv backend\.venv
    }
}

$VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"
if (!(Test-Path $VenvPython)) {
    throw "Failed to locate backend virtual environment Python at $VenvPython"
}

Write-Host "==> Installing backend Python dependencies..." -ForegroundColor Cyan
if ($HasUv) {
    uv pip install --python $VenvPython -r backend\requirements.txt
} else {
    & $VenvPython -m pip install --upgrade pip
    & $VenvPython -m pip install -r backend\requirements.txt
}

Write-Host "==> Applying database migrations & seeding catalog..." -ForegroundColor Cyan
Push-Location backend
& $VenvPython -m alembic upgrade head
Pop-Location
& $VenvPython scripts\seed_demo.py

Write-Host "==> Installing frontend dependencies..." -ForegroundColor Cyan
Push-Location frontend
npm install
Pop-Location

Write-Host ""
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "Start development servers with: .\start-dev.ps1" -ForegroundColor Cyan
