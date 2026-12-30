import re
CITATION=re.compile(r"[A-Z]{2} §\\d+\\.\\d+")
def check_answer(answer,evidence):
 allowed=set(); numbers=set()
 for item in evidence:
  allowed.update(item.get("sections",[]));numbers.update(str(x) for x in item.get("numbers",[]))
 citations=CITATION.findall(answer);bad=[x for x in citations if x not in allowed]
 # Currency and percentages must be present in tool evidence, not invented by the model.
 numeric=re.findall(r"(?:₹\\s*)?\\d+(?:,\\d{3})*(?:\\.\\d+)?%?",answer)
 invalid=[]
 for token in numeric:
  raw=token.replace("₹","").replace(",","").replace("%","").strip()
  if raw and not any(raw==n or raw in n for n in numbers):invalid.append(token)
 return {"ok":not bad and not invalid,"invalid_citations":bad,"unsupported_numbers":invalid}
