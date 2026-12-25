"""쓰기: doc_line.py <plan|progress> "<줄>" — 계획서 8절 끝 / 진행 글의 마지막 '- R20-' 줄 뒤에 한 줄 더한다."""
import sys,re,pathlib
w,l=sys.argv[1:3]
p=pathlib.Path("docs/plans/2026-12-25-r20-order-plan.md" if w=="plan" else "docs/plans/areas/order-progress.md")
L=p.read_text(encoding="utf-8").split("\n")
if w=="plan":
    i=next(i for i,x in enumerate(L) if x.startswith("## 9"))
    while not L[i-1].startswith("- "): i-=1
else:
    i=max(i for i,x in enumerate(L) if re.match(r"- R20-",x))+1
L.insert(i,l); p.write_text("\n".join(L),encoding="utf-8",newline="\n")
