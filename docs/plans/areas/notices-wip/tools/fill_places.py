"""기능 목록의 빈 '새 위치' 칸을 옮김 표와 새 파일의 글로 채운다. 여러 번 돌려도 된다."""
import re,json,glob,os,sys,collections
moved={}; byname=collections.defaultdict(set); files=collections.defaultdict(list)
for j in sorted(glob.glob('tools/qa/moves/notices/R8-*.json')):
    if j.endswith('by_hand.json'): continue
    for new,spec in (json.load(open(j,encoding='utf-8')).get('moves') or {}).items():
        for o in spec['from']:
            o,_,nn=o.partition(' as '); of,_,n=o.partition(':')
            moved[of,n]=new+':'+(nn or n) if n else new; byname[n.split('.')[-1]].add(moved[of,n])
            if new not in files[of]: files[of].append(new)
text={}
def T(f):
    if f not in text: text[f]=open(f,encoding='utf-8').read() if os.path.exists(f) else ''
    return text[f]
p='docs/plans/areas/notices.md'; L=open(p,encoding='utf-8').read().split('\n'); sec=''; left=collections.defaultdict(list); n=0
for i,l in enumerate(L):
    if l.startswith('## '): sec=l
    if not l.endswith('|  |  |') or l.startswith(('| 이름','|---')): continue
    c=[x.strip() for x in l[2:-len('|  |  |')].split(' | ')]
    name,old=c[0],c[1]; olds=[re.sub(r':\d+$','',x.strip()) for x in old.split(',')]
    new=None
    if 'DB 칸' in sec or '설정' in sec:
        key=name.split('.')[-1]; cand=[]
        for o in olds: cand+=[f for f in files.get(o,[]) if f not in cand]
        hit=[f for f in cand if re.search(r'\b'+re.escape(key)+r'\b',T(f))]
        new=', '.join(hit)
    elif '빌려' in sec:
        t=name.split(' → ')[-1]
        if '/' in t: new=', '.join(files.get(t,[]))
        else:
            h=byname.get(t.split('.')[-1],set()); new=', '.join(sorted(h)) if len(h)==1 else None
    else:
        lit=name.split(' ',1)[1] if ' ' in name else name
        lit=lit.split('> ',1)[-1] if lit.startswith('<') else lit
        cand=[f for o in olds for f in files.get(o,[])]
        hit=[f for f in cand if lit in T(f)] or [f for f in cand if lit.startswith('data-') and re.sub(r'-(\w)',lambda m:m[1].upper(),lit[5:]) in T(f)] or ([f for f in cand if lit.strip('[]').split('=')[0] in T(f)])
        new=', '.join(dict.fromkeys(hit))
    if new: L[i]=l[:-len('|  |  |')]+f'| {new} |  |'; n+=1
    else: left[sec].append(name+' @ '+','.join(o for o in olds if not files.get(o)) [:80])
if '--write' in sys.argv: open(p,'w',encoding='utf-8').write('\n'.join(L))
print('채움',n)
for s,v in left.items(): print(s,'남음',len(v)); [print('   ',x) for x in v[:int(os.environ.get('N','12'))]]
