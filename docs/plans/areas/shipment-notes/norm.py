"""남은 자수 막대(span ↔ svg), 진행 막대의 0% ↔ 0px, 앞뒤만 바뀐 GET 을 빼고 두 기록을 견준다."""
import collections, difflib, glob, re, sys
def lines(path): return open(path,encoding="utf-8").read().split("\n")
def bar(x,y):
    x,y=x.strip(),y.strip()
    if x.startswith("SPAN|||모양=") and re.match(r"svg\|aria-hidden=true\|width=[\d.]+%\|\|모양=",y):
        f,g=x.split("모양=")[1].split(";"),y.split("모양=")[1].split(";")
        return all(p==q or i in (7,8) or i==len(f)-1 for i,(p,q) in enumerate(zip(f,g)))
    return ";0%;" in x and x.replace(";0%;",";0px;")==y.replace(";0%;",";0px;") or ";0%;" in y and x==y.replace(";0%;",";0px;")
want=sys.argv[1] if len(sys.argv)>1 else "*"
same=0; total=0
for old in sorted(glob.glob(f"/tmp/brief/acts/{want}/*_old.txt")):
    a,b=lines(old),lines(old.replace("_old.txt","_new.txt")); total+=1
    left=[];gone=collections.Counter();came=collections.Counter()
    for t,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if len(a)<4000 else ops(a,b) if False else difflib.SequenceMatcher(None,a,b,autojunk=True).get_opcodes():
        if t=="equal": continue
        x,y=a[i:j],b[k:l]
        if len(x)==len(y):
            pairs=[(p,q) for p,q in zip(x,y) if p!=q and not bar(p,q)]
            x,y=[p for p,_ in pairs],[q for _,q in pairs]
        left+=[(i,"-"+p) for p in x]+[(k,"+"+q) for q in y]
    gets=collections.Counter()
    for _,x in left:
        if x[1:].startswith("보냄 GET"): gets[x[1:]]+= 1 if x[0]=="+" else -1
    left=[(n,x) for n,x in left if not (x[1:] in gets and gets[x[1:]]==0)]
    same+=not left
    print("같음" if not left else f"다름 {len(left)}줄", old.split("/acts/")[1][:-8])
    for n,x in left[:14]: print("    ",n,x[:240])
print("같은 장면",same,"/",total)
