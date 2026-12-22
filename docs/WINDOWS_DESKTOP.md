# Windows desktop launcher

Trading OS is still the existing local Next.js and FastAPI application. The launcher installs per-user Windows shortcuts, not a standalone EXE or a Windows service. No administrator access or cloud hosting is needed.

## Install once

1. Install 64-bit Python 3.12 (including the py launcher), Node.js 24 with npm, and Git. Reopen the terminal after installing runtimes.
2. Clone the main branch or update an existing main checkout. Keep the repository in a permanent local folder. Before updating or rebuilding, pause paper activity, stop the existing services using scripts/stop.ps1, and back up the private data directory.
3. Double-click Install-Trading-OS.cmd in the repository root. It runs the existing dependency installation, frontend build, database check and Python tests; then creates a Desktop shortcut and a current-user Startup shortcut and launches the application.
4. Use the Trading OS desktop icon whenever needed. On Windows sign-in the Startup shortcut launches the same app automatically. Edge or Chrome opens in app-window mode when found; otherwise the default browser opens. Both services remain bound to 127.0.0.1.

If the existing checkout is already built and dependencies are current, run in PowerShell from the root:

    .\scripts\desktop.ps1 -Action Install -SkipSetup

If a downloaded ZIP is marked as coming from the Internet, use Git clone instead or review and unblock the trusted downloaded files. Do not disable your system-wide PowerShell execution policy. The shortcut uses process-scoped RemoteSigned.

## Control automatic startup

From the repository root in PowerShell:

    .\scripts\desktop.ps1 -Action DisableAutoStart
    .\scripts\desktop.ps1 -Action EnableAutoStart
    .\scripts\desktop.ps1 -Action Launch
    .\scripts\desktop.ps1 -Action Uninstall

Uninstall removes only the Desktop and Startup shortcuts. It does not delete your project, virtual environment, market history, ledger, settings or running services. If moving the checkout, remove the shortcuts first and reinstall from the new folder.

## Operation and recovery

The launcher reuses healthy tracked services. After a reboot, it clears a stale process record only when neither recorded PID and start time matches a running process. A partial or unhealthy service set reports an error instead of killing a running worker automatically. Unrelated occupied ports are rejected by the existing start script. Use scripts/doctor.ps1 and scripts/stop.ps1 for troubleshooting. Closing the app window does not stop the services; pause paper activity or use Emergency stop before stopping them.

Auto-start does not connect a broker, restore access tokens, enable live paper execution or create real orders. Re-enter authorised read-only credentials and deliberately enable paper mode when appropriate. Internet is required for fresh market data and initial package installation; without it the local interface can open but market data may be unavailable. Sleep and shutdown interrupt local services. Keep the machine private and do not expose the loopback ports.

## Windows verification

After setup, run the following from PowerShell to check the launcher without opening a browser:

    .\scripts\desktop.ps1 -Action Launch -NoBrowser
    .\scripts\doctor.ps1
    .\scripts\desktop.ps1 -Action Launch -NoBrowser

Confirm both calls succeed and the same process identities remain in data/processes.json. Pause paper activity and stop the services. Install the shortcuts, sign out and back in, and confirm the app opens only once. Disable auto-start and repeat to confirm it no longer launches automatically. Re-enable if desired.
