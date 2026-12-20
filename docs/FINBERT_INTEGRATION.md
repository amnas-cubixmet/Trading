# Offline financial sentiment

Status is **blocked for trained inference**. The [ProsusAI FinBERT card](https://huggingface.co/ProsusAI/finbert) lists CC BY-NC-SA 4.0. Do not infer commercial permission from the Transformers library licence. No checkpoint is bundled, requested or downloaded. The CLI requires the local operator to review the specific checkpoint, tokenizer, data terms and intended purpose. The acknowledgement flag records an explicit choice to proceed and cannot establish legal permission.

1. Follow [installation](LOCAL_INSTALLATION.md). Use a separately obtained, permitted local BERT sequence classifier, a standard tokenizer, a single model.safetensors file, config.json and tokenizer_config.json, with exactly positive, neutral and negative labels. Use a trusted local directory. No remote model ID, custom code, training or pickle fallback.
2. Retrieve properly attributed current exchange releases in News. Choose an exact cash key from `python -m scripts.prolab list`. Only after checking permissions, run `python -m scripts.prolab sentiment --key "KEY" --local-model "DIRECTORY" --licence-reviewed`.
3. Inspect the resulting local archive in Strategies. Each record preserves source URL, title, publication and receipt time, fingerprint, verification status, company key, announcement reference where supplied and the model weight hash. Reporting period remains null when unavailable. The event topic and potential market impact come from separate evidence rules. Sentiment is language interpretation only.

The offline classifier processes title and summary from the primary exchange source after current-date, identity, verdict, domain, retrieval and injection checks. The standard Ollama path receives no raw article content. Financial BERT truncates at 512 tokens. No sentiment score can qualify an order, replace a disputed fact or bypass the guardian.

[Optional runtime tests](../tests/optional_lab.py) create a tiny untrained classifier under pytest's temporary directory to check safetensors loading, labels, identity and output provenance. That test says nothing about actual sentiment quality, materiality or future returns.
