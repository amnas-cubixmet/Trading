# Research dependency review

Reviewed 20 December 2026. Versions in the tested rows identify the local environment. Other rows identify examined releases from the official project and [PyPI](https://pypi.org/) metadata. An upstream release listing is not an installation or a compatibility test. Review the exact distribution and third-party notices before redistribution. Weight and data rights are separate.

| Component and primary reference | Version reviewed | Terms and local decision |
| --- | --- | --- |
| [Microsoft Qlib](https://github.com/microsoft/qlib) | pyqlib 0.9.7 | MIT. Tested local DataHandlerLP and DatasetH with Pandas. No bundled data. |
| [XGBoost](https://xgboost.readthedocs.io/en/stable/install.html) | xgboost-cpu 3.4.1 | Apache 2.0. Tested CPU wheels on Linux x86-64 with Python 3.12. |
| [LightGBM](https://lightgbm.readthedocs.io/en/latest/Python-Intro.html) | 4.7.0 | MIT. Tested single-threaded CPU trees. Needs compatible native and OpenMP runtimes. |
| [scikit-learn](https://scikit-learn.org/stable/) | 1.8.0 | BSD-3-Clause. Core CPU models with SciPy and NumPy. |
| [FinRL](https://github.com/AI4Finance-Foundation/FinRL) | 0.3.7 | MIT package. Only stock environment loaded. No trading connectors. |
| [FinBERT](https://huggingface.co/ProsusAI/finbert) and [Transformers](https://huggingface.co/docs/transformers/installation) | Transformers 5.27.1 | Apache 2.0 library. Referenced weights list CC BY-NC-SA 4.0. Only a temporary contract fixture ran. |
| [VectorBT](https://github.com/polakowo/vectorbt/blob/master/LICENSE.md) | 1.2.2 | Apache 2.0 with Commons Clause. Deferred for overlap with replay and separate licence review. |
| [PyTorch](https://pytorch.org/get-started/locally/) | 2.9.1+cpu | BSD-style core with bundled notices. CPU wheel tested in isolated lab, no CUDA needed. |
| [TA-Lib](https://github.com/TA-Lib/ta-lib-python) | Python wrapper 0.8.4 | BSD-2-Clause wrapper, native library terms separate. Existing deterministic indicators retained. |
| [NumPy](https://numpy.org/doc/stable/) | 2.3.5 | BSD-3-Clause core plus bundled notices. Core numerical work. |
| [SciPy](https://scipy.org/) | 1.17.0 | BSD-style with bundled notices. Tested rank and numerical support. |
| [Pandas](https://pandas.pydata.org/docs/) | 2.2.3 | BSD-3-Clause. Used for optional Qlib and FinRL frames. |
| [Polars](https://docs.pola.rs/user-guide/installation/) | 2.2.0 | MIT. Additional native column engine deferred. |
| [DuckDB](https://duckdb.org/docs/stable/clients/python/overview) | 2.0.1 | MIT. Embedded Parquet writer and checks. |
| [Optuna](https://optuna.readthedocs.io/en/stable/) | 5.1.0 | MIT. Deferred until an independent tuning budget and outer validation set exist. |
| [MLflow](https://mlflow.org/docs/latest/ml/tracking/) | 3.18.2 | Apache 2.0. SQLite stores trials. No tracking server started. |
| [Ollama](https://docs.ollama.com/api/tags) | API reviewed, Python client 0.6.5 examined | MIT client. Existing HTTP integration only. Runtime and model-specific licences require local verification. |
| [Stable-Baselines3](https://stable-baselines3.readthedocs.io/) and [Gymnasium](https://gymnasium.farama.org/) | 2.9.2 and 1.4.0 | MIT. FinRL wrapper dependencies tested with local CPU. |

Core setup remains [requirements.txt](../requirements.txt) plus the existing npm lockfile. The optional runtime checks used Python 3.12 on Linux x86-64. Windows CI covers core setup and startup only. No GPU or local model memory measurement was established. Use a separate environment, bound study size and inspect actual memory and free disk before installing large libraries. No optional framework is needed for the stock terminal.
