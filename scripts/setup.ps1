$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
foreach ($runtime in 'node','npm.cmd') {
    if (-not (Get-Command $runtime -ErrorAction SilentlyContinue)) { throw "Missing $runtime. Install Python 3.12 with launcher and Node.js 24." }
}
if ([int](node -p "process.versions.node.split('.')[0]") -lt 22) { throw 'Use Node.js 24 LTS' }
if ((Get-Command py -ErrorAction SilentlyContinue) -and -not $env:CI) {
    py -3.12 -m venv .venv
} else {
    python -c "import sys; sys.exit(sys.version_info[:2] != (3,12))"
    if ($LASTEXITCODE) { throw 'Python 3.12 required' }
    python -m venv .venv
}
if ($LASTEXITCODE) { throw 'Install Python 3.12 x64' }
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
npm.cmd --prefix apps/web ci
if ($LASTEXITCODE) { throw 'npm ci failed' }
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd --prefix apps/web run build
if ($LASTEXITCODE) { throw 'Frontend build failed' }
& $python -m backend.store
if ($LASTEXITCODE) { throw 'Database check failed' }
& $python -m pytest -q
if ($LASTEXITCODE) { throw 'Tests failed' }
Write-Host 'Ready. Run .\scripts\start.ps1. Optional local Ollama uses port 11434. No models are installed by setup.'
