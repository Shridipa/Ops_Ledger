import re

# Policy references may be section-level (e.g. FE §2) or subsection-level.
CITATION = re.compile(r"\b[A-Z]{2} §\d+(?:\.\d+)?\b")


def check_answer(answer, evidence):
    allowed = set()
    numbers = set()
    for item in evidence:
        allowed.update(item.get("sections", []))
        numbers.update(str(x).replace(",", "") for x in item.get("numbers", []))
    citations = CITATION.findall(answer)
    bad = [x for x in citations if x not in allowed]
    clean = CITATION.sub("", answer)
    numeric = re.findall(r"₹?\s*\d[\d,]*(?:\.\d+)?%?", clean)
    invalid = []
    for token in numeric:
        raw = token.replace("₹", "").replace(",", "").replace("%", "").strip()
        if raw and not any(raw == n or raw in n for n in numbers):
            invalid.append(token.strip())
    return {"ok": not bad and not invalid, "invalid_citations": bad, "unsupported_numbers": invalid}
