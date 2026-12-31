# PakBrand AI — Automated Windows Setup Script
# Run in PowerShell: .\setup.ps1

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "=== PakBrand AI Setup ===" -ForegroundColor Cyan

# 1. Verify Python 3.12 availability
$PythonCmd = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    $ver = & py -3.12 --version 2>$null
    if ($LASTEXITCODE -eq 0) { $PythonCmd = @("py", "-3.12") }
}
if (-not $PythonCmd) {
    $candidate = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
    if (Test-Path $candidate) {
        $PythonCmd = @($candidate)
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $PythonCmd = @("python")
    }
}
if (-not $PythonCmd) {
    Write-Host "Python 3.12 not found. Installing via winget..." -ForegroundColor Yellow
    winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
    $PythonCmd = @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe")
}

# 2. Extract model bundle if assets/ is missing
if (-not (Test-Path "$ProjectRoot\assets\models\best.pt")) {
    if (Test-Path "$ProjectRoot\PakBrand_AI_Final.zip") {
        Write-Host "Extracting PakBrand_AI_Final.zip into assets/..." -ForegroundColor Cyan
        New-Item -ItemType Directory -Path "$ProjectRoot\assets" -Force | Out-Null
        Expand-Archive -Path "$ProjectRoot\PakBrand_AI_Final.zip" -DestinationPath "$ProjectRoot\assets" -Force
    } else {
        Write-Warning "assets/models/best.pt and PakBrand_AI_Final.zip not found. Please place model assets in assets/."
    }
}

# 3. Create virtual environment
$VenvPython = "$ProjectRoot\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment (.venv)..." -ForegroundColor Cyan
    if ($PythonCmd.Count -eq 2) {
        & $PythonCmd[0] $PythonCmd[1] -m venv "$ProjectRoot\.venv"
    } else {
        & $PythonCmd[0] -m venv "$ProjectRoot\.venv"
    }
}

# 4. Install CPU PyTorch + application dependencies
Write-Host "Upgrading pip..." -ForegroundColor Cyan
& $VenvPython -m pip install --upgrade pip

Write-Host "Installing CPU-compatible PyTorch & torchvision..." -ForegroundColor Cyan
& $VenvPython -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

Write-Host "Installing project dependencies from requirements.txt..." -ForegroundColor Cyan
& $VenvPython -m pip install -r "$ProjectRoot\requirements.txt"

# 5. Ensure runtime folders exist
New-Item -ItemType Directory -Path "$ProjectRoot\data\uploads" -Force | Out-Null
New-Item -ItemType Directory -Path "$ProjectRoot\data\qr_exports" -Force | Out-Null
New-Item -ItemType Directory -Path "$ProjectRoot\keys" -Force | Out-Null

Write-Host "`nSetup complete! Launch the app with .\run.bat or:" -ForegroundColor Green
Write-Host "  .venv\Scripts\python.exe -m streamlit run app.py" -ForegroundColor White
