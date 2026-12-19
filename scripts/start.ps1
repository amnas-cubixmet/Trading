param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'

Set-Location (Split-Path $PSScriptRoot)
$env:NEXT_TELEMETRY_DISABLED = '1'
if (Test-Path data/processes.json) { throw 'Run scripts\stop.ps1 before starting again.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8000,3000 -ErrorAction SilentlyContinue) { throw 'Port 8000 or 3000 is busy.' }
$services = @()
try {
    $api = Start-Process -FilePath '.\.venv\Scripts\python.exe' -ArgumentList '-m uvicorn backend.main:app --host 127.0.0.1 --port 8000' -PassThru
    $services += @{id=$api.Id;started=$api.StartTime.ToFileTimeUtc()}
    $web = Start-Process -FilePath 'node.exe' -WorkingDirectory 'apps\web' -ArgumentList 'node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3000' -PassThru
    $services += @{id=$web.Id;started=$web.StartTime.ToFileTimeUtc()}
    $services | ConvertTo-Json | Set-Content data/processes.json
    for ($n=0; $n -lt 30; $n++) {
        if ($api.HasExited -or $web.HasExited) { throw 'Startup failed. Check service output.' }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 2
            $ui = Invoke-WebRequest 'http://127.0.0.1:3000' -UseBasicParsing -TimeoutSec 2
            if ($health.worker -and $ui.StatusCode -eq 200) {
                if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:3000' }
                return
            }
        } catch { Write-Verbose 'Waiting for local services' }
        Start-Sleep -Seconds 1
    }
    throw 'Health check timed out.'
} catch {
    if (Test-Path data/processes.json) { & "$PSScriptRoot\stop.ps1" }
    else { foreach ($service in $services) { Stop-Process -Id $service.id -ErrorAction SilentlyContinue } }
    throw
}
