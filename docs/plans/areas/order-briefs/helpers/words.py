"""설명글(주석 · 문서 글)에서 고칠 줄을 찾아 앞뒤와 함께 찍는다."""
import sys,re,io,tokenize,pathlib
P=re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+\b|\b20\d\d-\d\d(-\d\d)?\b|정본|등재|물질화|계약|결정|사장님|SSOT|legacy|fail-|위상|표면|노출|배선|§|\b[TPRSH]\d+\b|멱등|원장|봉투|강등|승격|축\b|조각 스왑|게이트|가드|fallback|canonical|drift|byte|noop|no-op|서빙|주입|관측|무회귀|회귀|ADR|B\d\b")
for d in sys.argv[1:]:
  for f in sorted(pathlib.Path(d).rglob("*.py")):
    src=f.read_text(encoding="utf-8"); out=[]
    prev=None
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        if t.type==tokenize.COMMENT or (t.type==tokenize.STRING and t.string.lstrip("rbuf").startswith('"""')):
            if P.search(t.string) and 'noqa' not in t.string: out.append((t.start[0],t.string))
    if out:
        print("##",f)
        for l,s in out: print(f"{l}: {s}")
