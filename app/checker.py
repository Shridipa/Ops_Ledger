import re
from decimal import Decimal, InvalidOperation

# Policy references may be section-level (e.g. FE §2) or subsection-level.
CITATION = re.compile(r"\b[A-Z]{2} §\d+(?:\.\d+)?\b")
NUMBER = re.compile(r"₹?\s*\d[\d,]*(?:\.\d+)?%?")


def _numeric_key(value):
    """Normalize a numeric claim without losing whether it is a percentage."""
    raw = str(value).replace("₹", "").replace(",", "").strip()
    is_percent = raw.endswith("%")
    if is_percent:
        raw = raw[:-1]
    try:
        return Decimal(raw).normalize(), is_percent
    except (InvalidOperation, ValueError):
        return None


def check_answer(answer, evidence):
    allowed = set()
    numbers = set()
    for item in evidence:
        allowed.update(item.get("sections", []))
        numbers.update(
            key for value in item.get("numbers", [])
            if (key := _numeric_key(value)) is not None
        )

    citations = CITATION.findall(answer)
    bad = [section for section in citations if section not in allowed]
    clean = CITATION.sub("", answer)
    # Order IDs are identifiers, not standalone numeric claims.
    clean = re.sub(r"\bORD-\d+\b", "", clean, flags=re.I)
    invalid = []
    for token in NUMBER.findall(clean):
        key = _numeric_key(token)
        if key is not None and key not in numbers:
            invalid.append(token.strip())

    return {
        "ok": not bad and not invalid,
        "invalid_citations": bad,
        "unsupported_numbers": invalid,
    }
