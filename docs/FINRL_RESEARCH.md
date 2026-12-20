# FinRL historical allocation lab

Use the optional CPU environment and the same [cash cohort](QLIB_INTEGRATION.md). Select the actual key returned by `python -m scripts.prolab list`.

```sh
python -m scripts.prolab finrl --key "KEY" --steps 1024
```

[isolated.py](../backend/intel/isolated.py) loads only the installed [FinRL stock environment](https://github.com/AI4Finance-Foundation/FinRL/blob/master/finrl/meta/env_stock_trading/env_stocktrading.py) file from FinRL 0.3.7. This avoids root imports of upstream trading clients. The local simulator has no broker connection. The CLI never exports learned weights or modifies operational strategies.

- A2C runs on CPU with one PyTorch thread, seed 31 and 32 steps per update. Allow 128 to 50,000 steps in multiples of 32. Reset each partition to ₹10,000 virtual capital, no shares and no leverage. Actions scale to at most five shares per instrument per step.
- The policy receives cash, holdings and six factors through the preceding close. The wrapper withholds the next open from the observation. It passes that open as the environment's execution price in the column called close. The training reward measures the open-to-open change in marked equity divided by initial capital. The wrapper stops before the upstream terminal no-op to avoid double-counting its reward.
- Train on the initial 80% and reset for the final block. Reuse one frozen policy at 10, 20 and 40 basis points per side. Report net marked return, drawdown, annualised mean over standard deviation with zero cash rate, aggregate charges, nonzero fills and ending shares. The gross equal-weight reference ignores friction. Final holdings remain marked, with no liquidation assumption.
- Simplifications include exact opening prints, flat friction, no queue model and no order-book participation constraints. This environment cannot validate operational execution. A single seed or a small number of trades is inconclusive. A matched benchmark, more seeds, different market regimes and an independent forward study are required before any promotion discussion.

The [test record](TEST_RESULTS.md) covers the CPU workflow and the small observed sample. All challengers remain research-only even if the last block is profitable.
