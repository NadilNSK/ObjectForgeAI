# scripts/check_hardware.ps1
# PowerShell wrapper to run environment check using Python 3.12
param (
    [string]$PythonExe = "py -3.12"
)

Write-Host "Running ObjectForge AI Hardware & Environment Diagnostics..." -ForegroundColor Cyan
Invoke-Expression "$PythonExe scripts/check_environment.py"
