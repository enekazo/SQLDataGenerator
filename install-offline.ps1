# Offline Installation Script for SQLDataGenerator (PowerShell)
# Usage: powershell -ExecutionPolicy Bypass -File install-offline.ps1

Write-Host "`n============================================" -ForegroundColor Cyan
Write-Host "SQLDataGenerator Offline Installation" -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

# Check if Python is installed
try {
    $pythonVersion = python --version 2>&1
    Write-Host "[✓] Found Python: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "[✗] ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "    Please install Python 3.10+ first" -ForegroundColor Red
    exit 1
}

# Step 1: Install dependencies
Write-Host "`n[1/3] Installing dependencies from wheels..." -ForegroundColor Yellow
python -m pip install --no-index --find-links .\wheels -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "[✗] Failed to install dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "[✓] Dependencies installed" -ForegroundColor Green

# Step 2: Install SQLDataGenerator
Write-Host "`n[2/3] Installing SQLDataGenerator..." -ForegroundColor Yellow
python -m pip install --no-index --find-links .\wheels -e .
if ($LASTEXITCODE -ne 0) {
    Write-Host "[✗] Failed to install SQLDataGenerator" -ForegroundColor Red
    exit 1
}
Write-Host "[✓] SQLDataGenerator installed" -ForegroundColor Green

# Step 3: Verify installation
Write-Host "`n[3/3] Verifying installation..." -ForegroundColor Yellow
try {
    $result = datagen profile list 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[✓] Installation verified" -ForegroundColor Green
    } else {
        Write-Host "[!] datagen command not yet available (restart PowerShell)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "[!] datagen command not yet available (restart PowerShell)" -ForegroundColor Yellow
}

# Success message
Write-Host "`n============================================" -ForegroundColor Cyan
Write-Host "Installation Complete!" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

Write-Host @"

Next steps:
  1. Create a connection profile:
     datagen profile add mydb

  2. Extract the Oracle schema:
     datagen schema extract mydb

  3. Start the data generator:
     datagen start mydb

For detailed instructions, see OFFLINE_INSTALLATION.md

"@ -ForegroundColor White
