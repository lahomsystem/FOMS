"""다른 파일이 부르는 밑줄 이름에서 밑줄을 뗀다. --write 없으면 보기만."""
import ast,collections,glob,io,json,os,re,sys,tokenize
W='--write' in sys.argv
HAND=json.load(open(os.environ['NAMES'])) if os.environ.get('NAMES') else {}
files=glob.glob('foms/areas/**/*.py',recursive=True)+glob.glob('tests/**/*.py',recursive=True)
src={f:open(f,encoding='utf-8',newline='').read() for f in files}
tree={f:ast.parse(s) for f,s in src.items() if 'foms.areas.order_' in s or f.startswith('foms/areas/order_')}
def path(m):
    p=m.replace('.','/')
    return p+'.py' if os.path.exists(p+'.py') else p+'/__init__.py'
need=set()   # (정의 파일, 이름)
binds=collections.defaultdict(list) # 파일 -> [(정의 파일, 이름)]
for f,t in tree.items():
    for n in ast.walk(t):
        if isinstance(n,ast.ImportFrom) and (n.module or '').startswith('foms.areas.order_') and n.level==0:
            for a in n.names:
                if a.name.startswith('_'):
                    d=path(n.module); binds[f].append((d,a.name,a.asname))
                    if f.startswith('foms/'): need.add((d,a.name))
# 정의가 그 파일에 정말 있는지(다시 내보낸 이름이면 원래 자리로)
def defined(d):
    out=set()
    for n in tree[d].body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)): out.add(n.name)
        elif isinstance(n,(ast.Assign,ast.AnnAssign)):
            for x in ast.walk(n):
                if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store): out.add(x.id)
    return out
bad=[x for x in need if x[1] not in defined(x[0])]
print('정의 없음',bad)
def new(d,n): return HAND.get(f'{d}:{n}') or n.lstrip('_')
todo=collections.defaultdict(dict)
for d,n in need:
    if (d,n) not in bad: todo[d][n]=new(d,n)
for f,bs in binds.items():
    for d,n,asn in bs:
        if (d,n) in need and (d,n) not in bad: todo[f][n]=new(d,n)
clash=0
out={}
for f,names in todo.items():
    toks=list(tokenize.generate_tokens(io.StringIO(src[f]).readline))
    have={t.string for i,t in enumerate(toks) if t.type==tokenize.NAME and not (i and toks[i-1].string=='.') }
    for o,n in names.items():
        if n in have: print('부딪힘',f,o,'->',n); clash+=1
    lines=src[f].splitlines(keepends=True)
    for i in range(len(toks)-1,-1,-1):
        t=toks[i]
        if t.type==tokenize.NAME and t.string in names and not (i and toks[i-1].string=='.'):
            r,c=t.start; l=lines[r-1]; lines[r-1]=l[:c]+names[t.string]+l[c+len(t.string):]
    s=''.join(lines)
    if f.startswith('foms/'): s=re.sub(r'(?<![\w.])_\w+',lambda m:names.get(m[0],m[0]),s)
    out[f]=s
# 글자·속성으로 부르는 곳
left=[]
flat=collections.defaultdict(set)
for d,n in need: flat[n].add(d)
for f in src:
    s=out.get(f,src[f])
    if 'order_' not in s: continue
    for ln,line in enumerate(s.splitlines(),1):
        for m in re.findall(r'(?<!\w)_\w+',line):
            if m in flat: left.append((f,ln,m,line.strip()[:150]))
print('남은 글자',len(left))
for l in left: print(*l,sep=' | ')
print('이름',len(need),'파일',len(out),'부딪힘',clash)
tabs=0;miss=[]
for p in glob.glob('tools/qa/moves/order/*.json'):
    if 'by_hand' in p or 'script' in p or p.endswith(('seen.json','borrowed.json')): continue
    raw=open(p,encoding='utf-8').read(); j=json.loads(raw)
    ch=False
    for d,m in (j.get('moves') or {}).items():
        if d not in todo or not isinstance(m,dict): continue
        for i,x in enumerate(m.get('from',[])):
            o,_,nm=x.partition(':'); base,_,al=nm.partition(' as '); cur=al or base
            if cur=='*' : miss.append((p,d,x)); continue
            if (d,cur) in need: m['from'][i]=f'{o}:{base}'+('' if new(d,cur)==base else f' as {new(d,cur)}'); ch=True; tabs+=1
    if ch and W: open(p,'w',encoding='utf-8').write(json.dumps(j,ensure_ascii=False,indent=2 if '\n  "' in raw else 1)+'\n')
print('표',tabs,'별표',miss)
if W:
    for f,s in out.items(): open(f,'w',encoding='utf-8',newline='').write(s)
