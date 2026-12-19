$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
.\.venv\Scripts\python.exe -m backend.store backup
if ($LASTEXITCODE) { throw 'Backup failed' }
Write-Host 'Database snapshot saved under TRADING_HOME/backups. Copy warehouse separately.'
