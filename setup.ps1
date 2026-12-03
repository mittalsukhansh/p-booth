$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
py -3 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "Could not create venv. Install Python 3.11+ first." }
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
if (!(Test-Path config.toml)) { Copy-Item config.example.toml config.toml }
Write-Host "Ready. Run .\.venv\Scripts\python.exe run.py"
