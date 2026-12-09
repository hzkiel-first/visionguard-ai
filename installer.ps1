<#
.SYNOPSIS
    Production Installer for AI_Human_Recognition_System
.DESCRIPTION
    Creates runtime directories, optionally provisions a Python virtual environment,
    installs pinned dependencies from requirements.txt, initializes the SQLite schema,
    and runs pre-flight verification.
#>
param(
    [switch]$UseVenv,
    [switch]$SkipPipInstall,
    [string]$BootstrapAdminUser = "",
    [string]$BootstrapAdminPassword = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "======================================================================"
Write-Host "AI HUMAN RECOGNITION SYSTEM - PRODUCTION INSTALLER"
Write-Host "======================================================================"

# 1. Verify Python availability
$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
    Write-Error "Python 3.10+ is required and was not found on PATH."
    exit 1
}
python --version

# 2. Create required directories
$Dirs = @(
    "$ProjectRoot\config\temp",
    "$ProjectRoot\config\torchinductor",
    "$ProjectRoot\database\backups",
    "$ProjectRoot\face_database",
    "$ProjectRoot\models",
    "$ProjectRoot\reports\pending_snapshots",
    "$ProjectRoot\logs"
)
foreach ($d in $Dirs) {
    if (-not (Test-Path $d)) {
        New-Item -ItemType Directory -Force -Path $d | Out-Null
    }
}
Write-Host "[OK] Runtime directories verified."

# 3. Optional Virtual Environment Setup
$PythonExe = "python"
if ($UseVenv) {
    $VenvDir = Join-Path $ProjectRoot ".venv"
    if (-not (Test-Path $VenvDir)) {
        Write-Host "[SETUP] Creating virtual environment at $VenvDir..."
        python -m venv $VenvDir
    }
    $PythonExe = Join-Path $VenvDir "Scripts\python.exe"
    Write-Host "[OK] Using virtual environment: $PythonExe"
}

# 4. Install dependencies
if (-not $SkipPipInstall) {
    Write-Host "[SETUP] Installing Python packages from requirements.txt..."
    & $PythonExe -m pip install --upgrade pip
    & $PythonExe -m pip install -r (Join-Path $ProjectRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Dependency installation failed."
        exit 1
    }
    Write-Host "[OK] Dependencies installed."
}

# 5. Optional Non-Interactive Admin Bootstrap (forced password change on first login)
if ($BootstrapAdminUser -and $BootstrapAdminPassword) {
    $env:BOOTSTRAP_ADMIN_USERNAME = $BootstrapAdminUser
    $env:BOOTSTRAP_ADMIN_PASSWORD = $BootstrapAdminPassword
    $env:BOOTSTRAP_FORCE_CHANGE = "1"
}

# 6. Pre-flight database, YOLO model & module validation
if (-not $env:TEMP) { $env:TEMP = "$ProjectRoot\config\temp" }
if (-not $env:TMP) { $env:TMP = "$ProjectRoot\config\temp" }
$env:TORCHINDUCTOR_CACHE_DIR = "$ProjectRoot\config\torchinductor"
$env:YOLO_CONFIG_DIR = "$ProjectRoot\config"
if (-not $env:OCCUPANCY_DB_PATH) {
    $env:OCCUPANCY_DB_PATH = "$ProjectRoot\database\system.db"
}

Write-Host "[VERIFY] Running installation pre-flight check..."
& $PythonExe -B -c "
import os
import app

assert app.db is not None
yolo_path = os.path.join(app.PROJECT_ROOT, 'yolov8n.pt')
if not os.path.exists(yolo_path):
    print('[SETUP] yolov8n.pt not found locally. Downloading via Ultralytics...')
    from ultralytics import YOLO
    YOLO(yolo_path)
assert os.path.exists(yolo_path) and os.path.getsize(yolo_path) > 0, f'Missing or empty {yolo_path}'
app.backup_scheduler.stop()
print(f'[OK] Flask app, SQLite schema, backup scheduler, and {os.path.basename(yolo_path)} verified.')
"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Pre-flight verification failed."
    exit 1
}

Write-Host "======================================================================"
Write-Host "INSTALLATION COMPLETE"
Write-Host "Next step: Run .\run_web.ps1 and visit http://127.0.0.1:5000/setup"
Write-Host "======================================================================"
