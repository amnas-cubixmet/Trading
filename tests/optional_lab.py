"""Explicit optional runtime checks. The tiny untrained BERT stays inside tmp_path."""

import pytest
from test_evidence import META, NOW, add
from test_panel import universe

from backend import evidence, store
from backend.intel import isolated, panel


def test_optional_qlib_and_cpu_challengers():
    data = universe()
    a = panel.study(data, 1, True, True)
    b = panel.study(data, 1, False, True)
    assert a["windows"] == b["windows"]
    assert len(a["comparison"]) == 6 and not a["promotion"]


def test_optional_environment():
    a = isolated.allocation(universe(), 128)
    assert a["trainEnd"] < a["first"]
    assert len(a["allocation"]) == 3 and not a["promotion"]
    assert all(min(x["shares"].values()) >= 0 for x in a["allocation"])


def test_offline_bert_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    from transformers import BertConfig, BertForSequenceClassification, BertTokenizer

    monkeypatch.setattr(store, "ROOT", tmp_path / "data")
    store.boot()
    with store.transaction() as db:
        add(db)
        records = evidence.records(db, META, NOW)["today"]
    vocab = {
        token: i
        for i, token in enumerate(
            ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", "example", "limited"]
        )
    }
    BertTokenizer(vocab=vocab).save_pretrained(tmp_path)
    cfg = BertConfig(
        vocab_size=len(vocab),
        hidden_size=8,
        num_hidden_layers=1,
        num_attention_heads=1,
        intermediate_size=12,
        id2label={0: "positive", 1: "negative", 2: "neutral"},
    )
    model = BertForSequenceClassification(cfg)
    model.save_pretrained(tmp_path)
    result = isolated.sentiment(META, records, NOW, tmp_path, True)
    assert result["findings"][0]["url"] == records[0]["url"]
    assert not result["promotion"] and "confidence" not in result
    model.config.id2label = {0: "A", 1: "B", 2: "C"}
    model.save_pretrained(tmp_path)
    with pytest.raises(ValueError, match="mapping"):
        isolated.sentiment(META, records, NOW, tmp_path, True)
