import re
def check_answer(answer,evidence):
 allowed=set()
 for item in evidence:
  allowed.update(item.get("sections",[])); allowed.update(item.get("numbers",[]))
 citations=re.findall(r"[A-Z]{2} §\\d+\\.\\d+",answer)
 bad=[x for x in citations if x not in allowed]
 return {"ok":not bad,"invalid_citations":bad}
