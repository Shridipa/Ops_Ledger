"""Hybrid policy retrieval: BM25 + optional local dense embeddings.

The local embedding model is downloaded on first semantic search and cached by
FastEmbed. If it cannot load (offline host, missing package, etc.), retrieval
continues with expanded BM25 rather than breaking the support flow.
"""
import logging
import os
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)
POLICY_DIR = Path(__file__).resolve().parent.parent / "policies"
EMBEDDING_MODEL = os.getenv("OPSLEDGER_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
SEMANTIC_MIN_SIMILARITY = float(os.getenv("OPSLEDGER_SEMANTIC_MIN_SIMILARITY", "0.35"))

# Domain vocabulary helps the no-model path understand common customer wording.
SYNONYMS = {
    "refund": {"reimburse", "reimbursement", "repayment", "money", "back", "return"},
    "return": {"refund", "send", "back", "exchange"},
    "fee": {"charge", "deduction", "restocking", "handling"},
    "restocking": {"return", "handling", "processing"},
    "defective": {"defect", "faulty", "broken", "damaged", "malfunction"},
    "faulty": {"defective", "defect", "warranty", "repair", "replacement"},
    "damaged": {"defective", "broken", "faulty", "damage"},
    "shipping": {"delivery", "dispatch", "shipment", "courier"},
    "delivery": {"shipping", "shipment", "arrival", "received"},
    "warranty": {"guarantee", "repair", "replacement"},
    "cancel": {"cancellation", "stop", "void"},
    "enterprise": {"business", "corporate", "premium"},
    "northeast": {"north", "eastern", "regional"},
}

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*|§\s*\d+(?:\.\d+)?", re.I)


def tokenize(value):
    return TOKEN_RE.findall(str(value).lower())


def expand_query(query):
    tokens = tokenize(query)
    expanded = list(tokens)
    for token in tokens:
        expanded.extend(sorted(SYNONYMS.get(token, ())))
    phrase = " ".join(tokens)
    if "money back" in phrase or "give my money" in phrase:
        expanded.extend(["refund", "reimbursement"])
    if "not working" in phrase or "doesn't work" in phrase:
        expanded.extend(["defective", "faulty", "repair"])
    if "send it back" in phrase:
        expanded.extend(["return", "refund"])
    return expanded


def load_sections():
    out = []
    for path in sorted(POLICY_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        current, body = None, []
        for line in content.splitlines():
            if line.startswith("## "):
                if current:
                    out.append({
                        "id": current,
                        "text": "\n".join(body).strip(),
                        "source": path.name,
                    })
                current, body = line[3:].strip(), []
            elif current:
                body.append(line)
        if current:
            out.append({
                "id": current,
                "text": "\n".join(body).strip(),
                "source": path.name,
            })
    return out


SECTIONS = load_sections()
DOCUMENTS = [
    f"{section['id']} {section['source']} {section['text']}"
    for section in SECTIONS
]
TOKENS = [tokenize(document) for document in DOCUMENTS]
INDEX = BM25Okapi(TOKENS) if TOKENS else None

_embedding_model = None
_document_vectors = None
_semantic_unavailable = False


def _semantic_rankings(query):
    """Return (section index, cosine similarity) pairs, or [] if unavailable."""
    global _embedding_model, _document_vectors, _semantic_unavailable
    if _semantic_unavailable or os.getenv("OPSLEDGER_SEMANTIC_SEARCH", "1").lower() in {"0", "false", "no"}:
        return []
    try:
        if _embedding_model is None:
            from fastembed import TextEmbedding
            _embedding_model = TextEmbedding(model_name=EMBEDDING_MODEL)
        if _document_vectors is None:
            _document_vectors = list(_embedding_model.embed(DOCUMENTS))
        query_vector = list(_embedding_model.embed([
            f"Represent this sentence for searching relevant passages: {query}"
        ]))[0]
        ranked = []
        for index, document_vector in enumerate(_document_vectors):
            # BGE vectors are normalized, so dot product is cosine similarity.
            similarity = float(sum(float(a) * float(b) for a, b in zip(query_vector, document_vector)))
            ranked.append((index, similarity))
        return sorted(ranked, key=lambda item: item[1], reverse=True)
    except Exception as exc:  # semantic search must never take down the offline fallback
        logger.warning("Local semantic retrieval unavailable; using BM25 only: %s", exc)
        _semantic_unavailable = True
        return []

def search_policy(query, limit=4):
    if not INDEX or not query.strip():
        return []

    lexical_scores = INDEX.get_scores(expand_query(query))

    lexical_ranked = sorted(
        enumerate(lexical_scores),
        key=lambda item: item[1],
        reverse=True,
    )

    semantic_ranked = _semantic_rankings(query)

    # Reciprocal Rank Fusion combines lexical and semantic rankings.
    fused = {}

    lexical_top = lexical_ranked[:max(8, limit * 2)]

    for rank, (index, score) in enumerate(lexical_top, start=1):
        if score > 0:
            fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank)

    semantic_top = semantic_ranked[:max(8, limit * 2)]
    similarities = dict(semantic_ranked)

    for rank, (index, similarity) in enumerate(semantic_top, start=1):
        if similarity >= SEMANTIC_MIN_SIMILARITY:
            fused[index] = fused.get(index, 0.0) + 1.0 / (60 + rank)

    # Remove common words before measuring query-to-section coverage.
    stopwords = {
        "a", "an", "and", "are", "as", "at", "be", "can", "could", "does",
        "for", "from", "get", "give", "how", "i", "if", "in", "is", "it",
        "my", "of", "on", "or", "the", "their", "they", "to", "what", "when",
        "which", "who", "will", "with", "would",
    }

    query_terms = {
        token
        for token in expand_query(query)
        if len(token) > 2 and token not in stopwords
    }

    original_terms = set(tokenize(query))

    # Preserve broad refund requests such as "I want my money back".
    # Detailed warranty and defect questions must pass stricter filtering.
    specific_context_terms = {
        "faulty", "defective", "broken", "damaged", "damage",
        "warranty", "outside", "window", "product", "delivery",
        "delivered", "shipment", "order", "expired",
    }

    broad_refund_request = (
        (
            "money back" in " ".join(tokenize(query))
            or "give my money" in " ".join(tokenize(query))
        )
        and not bool(original_terms & specific_context_terms)
    )

    results = []

    for index, score in sorted(
        fused.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        section_terms = set(
            tokenize(
                SECTIONS[index]["id"] + " " + SECTIONS[index]["text"]
            )
        )

        overlap = len(query_terms.intersection(section_terms))

        minimum_overlap = 2 if len(query_terms) >= 3 else 1

        # Broad refund requests retain positive BM25 matches.
        # Detailed queries require stronger lexical coverage to
        # filter unrelated policy sections.
        if overlap < minimum_overlap and not (
            broad_refund_request and lexical_scores[index] > 0
        ):
            continue

        results.append({
            **SECTIONS[index],
            "score": round(float(score), 6),
            "bm25_score": round(float(lexical_scores[index]), 4),
            "semantic_score": round(
                float(similarities.get(index, 0.0)), 4
            ),
            "query_overlap": overlap,
        })

        if len(results) >= limit:
            break

    return results
