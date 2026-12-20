# Model registry

All inputs are private, verified series or permitted attributed evidence. No model may change risk limits. See the [machine-readable registry](registry.json) for the original model names and [validation rules](FORECAST_VALIDATION.md) for the later studies.

| Family | Fit and comparison | Status and allowed use |
| --- | --- | --- |
| Drift, ridge, neighbours, trend and reversal | Six causal factors with training-only scaling, expanding mean baseline | Tested numerical research. Ridge and neighbour disagreement may veto the fixed minute rule. |
| Historical logistic | Direction model and chronological calibration checks | Experimental. No displayed success probability. |
| Daily individual-stock comparison | Unchanged, mean, ridge, random forest, gradient boosting and equal ensemble. Conditional quantile boosting checks crossed bands. | Tested in Strategies. No selection by best test result. |
| Daily range v3 | Scaled historical quantiles, untouched terminal block, forward registry | Historical gate tested. Prospective outcomes pending. |
| Panel v1 | Horizon 1, 5 or 20. Ridge penalty 10, logistic classification, volatility estimates, optional XGBoost and LightGBM with 40 trees, depth 3, learning rate 0.05 and seed 31 | CPU runs tested. Equal-weight three-regressor ensemble with boosting enabled. Baseline failure retained. |
| FinRL A2C v1 | Prior-close observations, fixed seed, CPU, held-out cost stress | Experimental CLI only. No checkpoint saved or promoted. |
| Financial BERT tone v1 | Local BERT with three labelled classes, verified announcements only | Adapter contract tested with a disposable untrained model. Trained inference blocked. |
| Ollama | Installed models only. Research role selection, structured evidence checks and counterarguments | Contract tested. No local runtime observed. No numbers, order generation or automatic downloads authorised. |
| Additional neural or temporal forecasters | Require independent data, baseline and licence review | Planned. |

A challenger needs documented inputs, version, feature cutoff, independent benchmark comparison, error by regime and subsequent paper observations. Human review and a separate implementation decision are required. The application provides no model-promotion endpoint.
