import sys,json,re,collections
from pathlib import Path
sys.path.insert(0,"research_finalization"); import repro_runner as rr
A,B,label=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]
S="/private/tmp/claude-501/-Users-arzu-ColorVisionOpt/72d0678e-f774-483d-a04e-ec77e5ab0847/scratchpad/"
def norm(o):
    if isinstance(o,dict): return {k:norm(v) for k,v in o.items()}
    if isinstance(o,list):
        l=[norm(x) for x in o]
        if l and all(isinstance(x,dict) and "role" in x and "property" in x for x in l): l.sort(key=lambda x:json.dumps(x,sort_keys=True))
        return l
    if isinstance(o,str):
        o=re.sub(r"^.*?/(out17[ab])/","<OUT>/",o); o=re.sub(r"^experiments/phase5a7_(final_release|release_patch)/results/","<OUT>/",o); return o
    return o
fa={p.relative_to(A) for p in A.rglob("*") if p.is_file()}; fb={p.relative_to(B) for p in B.rglob("*") if p.is_file()}
ident=mod=0; diffs=collections.defaultdict(list)
for f in sorted(fa&fb):
    a,b=(A/f).read_bytes(),(B/f).read_bytes()
    if a==b: ident+=1; continue
    if f.suffix==".json":
        x=norm(json.loads(a)); y=norm(json.loads(b)); d=[];i=[]; rr.walk(x,y,"",d,i)
        if not d: mod+=1; continue
        diffs[str(f)]=d[:3]
    elif f.suffix==".csv":
        x=rr.load(a.decode(),"x.csv"); y=rr.load(b.decode(),"x.csv"); d=[];i=[]; rr.walk(x,y,"",d,i)
        if not d: mod+=1; continue
        diffs[str(f)]=d[:3]
    else: diffs[str(f)]=["binary differs"]
print(label,"common files",len(fa&fb),"identical",ident,"equal after normalising path/order/timing",mod,"remaining differences",len(diffs),"; new-only files",len(fb-fa),"accepted-only",len(fa-fb))
for k,v in list(diffs.items())[:10]: print(" ",k,v)
