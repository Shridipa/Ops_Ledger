from pathlib import Path
from rank_bm25 import BM25Okapi
POLICY_DIR=Path(__file__).resolve().parent.parent/"policies"
def load_sections():
 out=[]
 for p in sorted(POLICY_DIR.glob("*.md")):
  text=p.read_text(encoding="utf-8"); current=None; body=[]
  for line in text.splitlines():
   if line.startswith("## "):
    if current: out.append({"id":current,"text":"\\n".join(body),"source":p.name})
    current=line[3:].strip(); body=[]
   elif current: body.append(line)
  if current: out.append({"id":current,"text":"\\n".join(body),"source":p.name})
 return out
SECTIONS=load_sections(); TOKENS=[s["text"].lower().split() for s in SECTIONS]; INDEX=BM25Okapi(TOKENS) if TOKENS else None
def search_policy(query,limit=4):
 if not INDEX:return []
 scores=INDEX.get_scores(query.lower().split()); ranked=sorted(enumerate(scores),key=lambda x:x[1],reverse=True)[:limit]
 return [{**SECTIONS[i],"score":round(float(score),4)} for i,score in ranked if score>0]
