$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
node --version
.\.venv\Scripts\python.exe -m pip check
if ($LASTEXITCODE) { throw 'Dependency check failed' }
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health'
(Invoke-WebRequest 'http://127.0.0.1:3000' -UseBasicParsing).StatusCode
