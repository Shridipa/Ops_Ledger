import app.retrieval as retrieval


def test_tokenizer_handles_punctuation_and_section_markers():
    tokens = retrieval.tokenize("Refunds: RF §2.1 — 30-day window!")
    assert "refunds" in tokens
    assert "rf" in tokens
    assert "30-day" in tokens


def test_bm25_synonyms_retrieve_refund_policy(monkeypatch):
    monkeypatch.setattr(retrieval, "_semantic_rankings", lambda query: [])
    hits = retrieval.search_policy("I want my money back")
    assert hits
    assert any("refund" in (hit["source"] + " " + hit["text"]).lower() for hit in hits)


def test_semantic_failure_degrades_to_bm25(monkeypatch):
    def broken(_query):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(retrieval, "_semantic_rankings", broken)
    hits = retrieval.search_policy("restocking charge")
    assert hits
    assert all("score" in hit and "bm25_score" in hit for hit in hits)


def test_empty_query_returns_no_policy_hits():
    assert retrieval.search_policy("   ") == []
