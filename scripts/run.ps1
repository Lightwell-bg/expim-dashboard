# Run the dashboard on Windows PowerShell.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\run.ps1 [-FreshDemo] [-Db <path>] [-Build]
param(
    [switch]$FreshDemo,
    [string]$Db,
    [switch]$Build
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
if (-not (Test-Path $VenvPython)) {
    Write-Host 'Creating virtual environment .venv ...'
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'python -m venv failed' }
    & $VenvPython -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
}

$Dist = Join-Path $Root 'frontend\dist\index.html'
if ($Build -or -not (Test-Path $Dist)) {
    Write-Host 'Building frontend ...'
    Push-Location (Join-Path $Root 'frontend')
    try {
        npm install
        if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'npm run build failed' }
    }
    finally {
        Pop-Location
    }
}

if ($FreshDemo) {
    # A new file name; no existing database is touched or deleted.
    $env:APP_DB_PATH = 'data/demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.db'
}
elseif ($Db) {
    $env:APP_DB_PATH = $Db
}

if ($env:APP_DB_PATH) {
    Write-Host "Database: $($env:APP_DB_PATH)"
}
else {
    Write-Host 'Database: data/app.db (from config.ini)'
}
Write-Host 'URL: http://127.0.0.1:8000  (stop with Ctrl+C)'

& $VenvPython -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
