# Local installation

Requirements are Git, 64-bit Python 3.12, Node.js 24 and npm. Internet access is needed for package installation and authorised provider requests. No paid AI service, external database or model download is required.

## Windows PowerShell

For a one-time desktop installation and automatic launch at Windows sign-in, double-click `Install-Trading-OS.cmd` after cloning. See [Windows desktop launcher](WINDOWS_DESKTOP.md) for instructions and controls.

For a new checkout run

```powershell
git clone https://github.com/amnas-cubixmet/Trading.git
Set-Location Trading
.\scripts\setup.ps1
.\scripts\start.ps1
```

For an existing checkout stop services and make a backup first. Preserve any local changes. From your intended branch use `git pull --ff-only` and rerun setup after dependency updates. The setup script builds Next.js, initialises the local database and runs Python tests. For following launches run only `.\scripts\start.ps1`. Check health with `.\scripts\doctor.ps1` and stop with `.\scripts\stop.ps1`. Keep the default Windows storage layout.

## Linux and macOS

```sh
git clone https://github.com/amnas-cubixmet/Trading.git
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

## Optional Pro research

The normal application includes Strategies → Compare stocks. First import at least three same-venue cash histories spanning the complete benchmark period. Refresh the corresponding index in Momentum. Use a one- or five-session horizon first. When there is too little aligned history the recorded study explains why. Reopen the same stock to inspect saved trials. [Research design](QUANTITATIVE_ARCHITECTURE.md) explains the separation from trading.

The commands below are optional for a **separate** Python 3.12 Linux x86-64 virtual environment outside the repository. Point TRADING_HOME at the same private directory. Stop heavy training before arming a market session. Install only the group you need. Some upstream packages advertise unrelated notebook, remote tracking or broker dependencies. The selective installation below is only for the tested import paths. A full upstream install is outside this profile. The selective installations omit some declared upstream packages, so `pip check` may report unmet dependencies even when the adapter tests pass. Keep this environment separate from the regular workstation.

```sh
python3.12 -m venv "$HOME/trading-research"
. "$HOME/trading-research/bin/activate"
python -m pip install -r requirements.txt
python -m pip install scipy==1.17.0 pandas==2.2.3
python -m scripts.prolab list
```

For the Qlib and boosted-tree comparison use

```sh
python -m pip install xgboost-cpu==3.4.1 lightgbm==4.7.0 pyyaml filelock redis dill fire ruamel.yaml python-redis-lock tqdm pymongo loguru pydantic-settings pyarrow requests cloudpickle cachetools
python -m pip install --no-deps pyqlib==0.9.7
```

For the allocation environment use

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1+cpu
python -m pip install gymnasium==1.4.0 stable-baselines3==2.9.2 matplotlib
python -m pip install --no-deps finrl==0.3.7
```

For local financial BERT use the CPU PyTorch installation above and `python -m pip install transformers==5.27.1 safetensors`. No model download is part of setup. Review [licences](DEPENDENCY_LICENCES.md) first. See [Qlib](QLIB_INTEGRATION.md), [FinRL](FINRL_RESEARCH.md) and [financial BERT](FINBERT_INTEGRATION.md) for commands and limitations. If all groups are installed, run `python -m pytest tests/optional_lab.py -q` to exercise the optional paths without external data or trained weights.

## Upgrading and recovery

Back up the existing data directory before upgrading. Start once with the new backend to create missing schema objects. Leave old snapshots and forecasts intact. Off-session backups rotate seven weekday slots under the private data directory. Manual backups use distinct names. To recover, shut down both services, preserve the entire current directory including any WAL files, and restore a checked snapshot as verified.db into a fresh private data directory. Preserve Parquet separately. Run `python -m backend.store` there with the intended TRADING_HOME before restart. Inspect the restored account and original market records. Connections never rearm automatically.
