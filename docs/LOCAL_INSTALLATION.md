# Local installation

Use the review branch until the pull request has been evaluated. Requirements are Git, 64-bit Python 3.12, Node.js 24 and npm. Internet access is needed for package installation and authorised provider requests. No paid AI service, external database or model download is required.

## Windows PowerShell

For a new checkout run

```powershell
git clone --branch feature/autonomous-paper-engine https://github.com/amnas-cubixmet/Trading.git
Set-Location Trading
.\scripts\setup.ps1
.\scripts\start.ps1
```

For an existing checkout stop services and make a backup first. Preserve any local changes. From the review branch use `git pull --ff-only` and rerun setup after dependency updates. The setup script builds Next.js, initialises the local database and runs Python tests. For following launches run only `.\scripts\start.ps1`. Check health with `.\scripts\doctor.ps1` and stop with `.\scripts\stop.ps1`. Keep the default Windows storage layout.

## Linux and macOS

```sh
git clone --branch feature/autonomous-paper-engine https://github.com/amnas-cubixmet/Trading.git
cd Trading
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix apps/web ci
npm --prefix apps/web run build
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal in the repository run `npm --prefix apps/web start`. Open [Trading OS](http://127.0.0.1:3000). The [API](http://127.0.0.1:8000/docs) runs on the same machine. Never run multiple API workers or publicly forward these ports.

## First session

1. Open Stocks. Search for an Indian cash equity and fetch a verified history. Use several names from the same exchange and period for comparisons. An empty installation correctly shows DATA UNAVAILABLE.
2. Open Momentum and refresh the exchange benchmark. In Advanced Scans pick a rule, run it and inspect the recorded evidence. Visit Chart Patterns to inspect earlier formations. Stock AI offers English and Malayalam evidence explanations even if a local model is absent.
3. Strategies requires at least 180 sessions for comparison or 521 for model evaluation. Research provides additional studies and a historical contracts monitor. Strategy lab creates a tested replay. Replay and live paper have separate ledgers.
4. Settings opens the Data center, Local AI, Journal and System tools. Use a read-only [Upstox token](https://upstox.com/developer/api-documentation/analytics-token/) only if entitled. No token should enter chat, terminal arguments, Git or an issue. Test financial access through Company & news.
5. To verify a live session, leave paper disarmed and check the worker, market status and clocks. Run `python -m scripts.verify_feed --seconds 60` with the virtual environment's Python during an eligible session. This samples the local API only. A pass establishes just that observation window. See [risk controls](RISK_POLICY.md) before arming simulated execution.

Closing the browser does not stop the backend. Sleep, shutdown or loss of internet can interrupt it. Keep the workstation private. Read [storage and upgrades](DATA_PROVENANCE.md) before restoring data.
