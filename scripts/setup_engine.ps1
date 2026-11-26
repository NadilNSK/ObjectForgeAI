# scripts/setup_engine.ps1
# Automated, idempotent environment setup for ObjectForge AI on Windows

param(
    [string]$PythonVersion = "3.12"
)

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "ObjectForge AI - Environment Setup & Dependency Installer" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Verify Python launcher availability
Write-Host "[1/5] Verifying Python $PythonVersion runtime..." -ForegroundColor Yellow
$pyVer = & py -$PythonVersion --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "Python $PythonVersion not found. Please install Python $PythonVersion."
    exit 1
}
Write-Host "Using: $pyVer" -ForegroundColor Green

# 2. Create or verify virtual environment
Write-Host "[2/5] Creating / Verifying virtual environment in .venv..." -ForegroundColor Yellow
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & py -$PythonVersion -m venv .venv
    Write-Host "Virtual environment initialized." -ForegroundColor Green
} else {
    Write-Host "Virtual environment already exists." -ForegroundColor Green
}

# 3. Upgrade pip & build tools
Write-Host "[3/5] Upgrading pip..." -ForegroundColor Yellow
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip

# 4. Install PyTorch with CUDA 12.1
Write-Host "[4/5] Installing PyTorch with CUDA 12.1 acceleration..." -ForegroundColor Yellow
& ".\.venv\Scripts\python.exe" -m pip install --default-timeout=120 torch torchvision --index-url https://download.pytorch.org/whl/cu121

# 5. Install ObjectForge AI requirements
Write-Host "[5/5] Installing ObjectForge AI core requirements..." -ForegroundColor Yellow
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Validating CUDA Acceleration..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -c "import torch; print('CUDA Available:', torch.cuda.is_available()); print('Device Name:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A')"
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Setup Completed Successfully!" -ForegroundColor Green
