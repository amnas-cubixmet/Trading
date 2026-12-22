[CmdletBinding()]
param(
    [ValidateSet('Install','Launch','EnableAutoStart','DisableAutoStart','Uninstall')]
    [string]$Action = 'Launch',
    [switch]$SkipSetup,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$url = 'http://127.0.0.1:3000'
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$startup = [Environment]::GetFolderPath('Startup')
$linkName = 'Trading OS.lnk'
$scriptPath = Join-Path $PSScriptRoot 'desktop.ps1'

function Get-ShortcutPath([string]$folder) {
    if ([string]::IsNullOrWhiteSpace($folder)) { throw 'Windows shortcut folder is unavailable.' }
    Join-Path $folder $linkName
}

function Set-TradingShortcut([string]$folder) {
    $path = Get-ShortcutPath $folder
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $shortcut.Arguments = '-NoProfile -ExecutionPolicy RemoteSigned -File "' + $scriptPath + '" -Action Launch'
    $shortcut.WorkingDirectory = $root
    $shortcut.Description = 'Trading OS - local research and paper trading'
    $shortcut.WindowStyle = 7
    $shortcut.Save()
}

function Remove-TradingShortcut([string]$folder) {
    $path = Get-ShortcutPath $folder
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
}

function Assert-Installed {
    foreach ($path in @('.venv\Scripts\python.exe','apps\web\.next\BUILD_ID','apps\web\node_modules\next\dist\bin\next')) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw 'Setup is incomplete. Run Install-Trading-OS.cmd first.'
        }
    }
    if (-not (Get-Command node.exe -ErrorAction SilentlyContinue)) { throw 'Node.js is missing from PATH.' }
}

function Get-TrackedServices {
    if (-not (Test-Path -LiteralPath 'data\processes.json')) { return }
    # Windows PowerShell 5.1 emits a JSON array as a single pipeline object.
    # Assign first, then normalize; wrapping the pipeline directly nests it.
    $parsed = Get-Content -LiteralPath 'data\processes.json' -Raw | ConvertFrom-Json
    $records = @($parsed)
    if ($records.Count -ne 2) { throw 'Invalid process record. Inspect it before running scripts\stop.ps1.' }
    foreach ($record in $records) {
        if (-not $record.id -or -not $record.started) { throw 'Invalid process identity.' }
        $process = Get-Process -Id ([int]$record.id) -ErrorAction SilentlyContinue
        if ($process -and $process.StartTime.ToFileTimeUtc() -eq [long]$record.started) {
            $process
        }
    }
}

function Open-TradingWindow {
    if ($NoBrowser) { return }
    $candidates = @()
    foreach ($directory in @($env:ProgramFiles, [Environment]::GetEnvironmentVariable('ProgramFiles(x86)'), $env:LOCALAPPDATA)) {
        if ($directory) {
            $candidates += Join-Path $directory 'Microsoft\Edge\Application\msedge.exe'
            $candidates += Join-Path $directory 'Google\Chrome\Application\chrome.exe'
        }
    }
    foreach ($browser in $candidates) {
        if (Test-Path -LiteralPath $browser -PathType Leaf) {
            Start-Process -FilePath $browser -ArgumentList "--app=$url"
            return
        }
    }
    Start-Process $url
}

function Start-TradingDesktop {
    Assert-Installed
    $active = @(Get-TrackedServices)
    if ($active.Count -eq 2) {
        $health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 5
        $ui = Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5
        if (-not $health.worker -or $ui.StatusCode -ne 200) {
            throw 'Existing services are unhealthy. Pause paper trading if possible, then use scripts\stop.ps1.'
        }
    } elseif ($active.Count -eq 1) {
        throw 'Only one tracked service is active. Pause paper trading if possible, then run scripts\stop.ps1 and retry.'
    } else {
        # A normal reboot may leave an old PID file. Never kill an unrelated
        # process or clear a record while one of our recorded processes is alive.
        if (Test-Path -LiteralPath 'data\processes.json') {
            & (Join-Path $PSScriptRoot 'stop.ps1')
        }
        & (Join-Path $PSScriptRoot 'start.ps1') -NoBrowser
    }
    Open-TradingWindow
}

# Serialize shortcut launches in this Windows session. The existing service
# scripts retain their independent port checks and process identity safeguards.
$mutex = New-Object System.Threading.Mutex($false, 'Local\TradingOSDesktopLauncher')
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) }
    catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) {
        Write-Host 'Trading OS is already starting or being configured.'
        return
    }
    switch ($Action) {
        'Install' {
            if (-not $SkipSetup) {
                if (@(Get-TrackedServices).Count -gt 0 -or
                    (Get-NetTCPConnection -State Listen -LocalPort 8000,3000 -ErrorAction SilentlyContinue)) {
                    throw 'Stop local services safely before installing or rebuilding.'
                }
                & (Join-Path $PSScriptRoot 'setup.ps1')
            }
            Assert-Installed
            Set-TradingShortcut $desktop
            Set-TradingShortcut $startup
            Write-Host 'Desktop shortcut installed. Trading OS will open when you sign in to Windows.'
            Start-TradingDesktop
        }
        'Launch' { Start-TradingDesktop }
        'EnableAutoStart' {
            Assert-Installed
            Set-TradingShortcut $startup
            Write-Host 'Trading OS will open at Windows sign-in.'
        }
        'DisableAutoStart' {
            Remove-TradingShortcut $startup
            Write-Host 'Automatic launch disabled. Running services were not stopped.'
        }
        'Uninstall' {
            Remove-TradingShortcut $startup
            Remove-TradingShortcut $desktop
            Write-Host 'Shortcuts removed. Source, dependencies, databases and running services were preserved.'
        }
    }
} catch {
    Write-Error $_.Exception.Message -ErrorAction Continue
    if (-not $NoBrowser -and $Action -in @('Launch','Install')) {
        try {
            Add-Type -AssemblyName System.Windows.Forms
            [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Trading OS startup')
        } catch { }
    }
    exit 1
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
