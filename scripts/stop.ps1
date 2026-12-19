$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (Test-Path data/processes.json) {
    foreach ($service in (Get-Content data/processes.json -Raw | ConvertFrom-Json)) {
        $proc = Get-Process -Id $service.id -ErrorAction SilentlyContinue
        if ($proc -and ($proc.StartTime.ToFileTimeUtc() -eq [long]$service.started)) {
            & taskkill.exe /PID $proc.Id /T /F
            if ($LASTEXITCODE) { throw 'Stop failed. Check running processes.' }
        }
    }
    Remove-Item data/processes.json
}
