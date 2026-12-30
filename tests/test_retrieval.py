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


def test_semantic_disabled_degrades_to_bm25(monkeypatch):
    monkeypatch.setattr(retrieval, "_semantic_unavailable", True)
    hits = retrieval.search_policy("restocking charge")
    assert hits
    assert all("score" in hit and "bm25_score" in hit for hit in hits)


def test_empty_query_returns_no_policy_hits():
    assert retrieval.search_policy("   ") == []


def test_semantic_noise_is_filtered_from_warranty_query(monkeypatch):
    monkeypatch.setattr(retrieval, "_semantic_rankings", lambda query: [
        (i, 0.91 - i * 0.01) for i in range(len(retrieval.SECTIONS))
    ])
    hits = retrieval.search_policy(
        "If a faulty product is outside the normal return window, can I get money back?"
    )
    ids = [hit["id"] for hit in hits]
    assert any("warranty" in hit["source"].lower() or "WR §" in hit["id"] for hit in hits)
    assert not any(hit["id"] == "CN §3 Failed refund" for hit in hits)
