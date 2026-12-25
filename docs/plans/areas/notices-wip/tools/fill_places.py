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
HAND={'notifications.resolve_notification_recipient_user_ids':'foms/core/notify_people.py:resolve_notification_recipient_user_ids',
 'kakao.kakao_bp':'foms/areas/alimtalk/routes/__init__.py','notices.notices_':'foms/areas/notice_board/routes/__init__.py',
 'notifications.notifications_bp':'foms/areas/alerts/routes/__init__.py','push.push_':'foms/areas/alerts/routes/__init__.py',
 'notification_open.notification_open_bp':'foms/areas/alerts/routes/__init__.py','register_realtime_socketio_handlers':'남의 구역(공용 틀)',
 'notify.proposal_created':'남의 구역(주문 order_inbox)','notification_user_states.last_opened_at':'foms/areas/alerts/service/push_subscriptions.py'}
OTHERS={'orders_drawing.py':'남의 구역(생산)','api/production/orders.py':'남의 구역(생산)','api/remake.py':'남의 구역(생산)','user-notif-choice':'남의 구역(company_admin)','erp-same-customer-notice.js':'남의 구역(주문)','erp_actions/notify.py':'남의 구역(주문 order_inbox)','erp_actions/notice_retry.py':'남의 구역(주문 order_inbox)'}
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
            if not new:   # 이름이 여러 파일에 있거나 모듈을 통째로 부를 때는 모듈 이름으로 고른다
                mod,_,fn=t.partition('.')
                def is_mod(o,m): return o.endswith(('/'+m+'.py','/'+m+'/__init__.py'))
                g={v for (o,n_),v in moved.items() if n_==fn and is_mod(o,mod)}
                g|={v.partition(':')[0]+':'+fn for (o,n_),v in moved.items() if n_=='*' and is_mod(o,mod) and re.search(r'\b'+fn+r'\b',T(v.partition(':')[0]))}
                whole=[f for o in files for f in files[o] if is_mod(o,fn)]
                new=', '.join(sorted(g)) or (', '.join(dict.fromkeys(whole)) if not h else '') or (', '.join(sorted(h)) if h and len(h)<=3 else None)
    else:
        lit=name.split(' ',1)[1] if ' ' in name else name
        lit=lit.split('> ',1)[-1] if lit.startswith('<') else lit
        cand=[f for o in olds for f in files.get(o,[])]
        hit=[f for f in cand if lit in T(f)] or [f for f in cand if lit.startswith('data-') and re.sub(r'-(\w)',lambda m:m[1].upper(),lit[5:]) in T(f)] or ([f for f in cand if lit.strip('[]').split('=')[0] in T(f)])
        if not hit and re.fullmatch(r'[\w:.-]+',lit):   # 바탕의 startScreen 이 대신 듣는 신호, 여러 줄로 나눈 이름
            hit=[f for f in cand if lit.split(':')[-1] in T(f)]
            if not hit and lit in('DOMContentLoaded','foms:main-content-swapped'): hit=[f for f in cand if 'startScreen' in T(f)] or [f for f in cand if f.endswith('_main.ts')]
        m=re.search(r'data-[\w-]+',lit)
        if not hit and m:
            camel=re.sub(r'-(\w)',lambda x:x[1].upper(),m[0][5:]); hit=[f for f in cand if m[0] in T(f) or re.search(r'dataset\.'+camel+r'\b',T(f))]
        if not hit and '/' in lit:   # ${API}/read-all 처럼 앞을 떼어 적은 주소
            tail=[s for s in re.split(r'[/?$]',lit) if re.fullmatch(r'[a-z-]+',s)]
            hit=[f for f in cand if tail and ('/'+tail[-1]) in T(f) and '/api' in T(f)]
        if not hit:   # 표에 없는 시작 파일과 나눠 쓴 이웃 파일
            near=[f for d in dict.fromkeys(os.path.dirname(f) for f in cand if f.startswith('frontend/')) for f in sorted(glob.glob(d+'/*.ts'))]
            tail=[s for s in re.split(r'[/?$]',lit) if re.fullmatch(r'[a-z-]+',s)] if '/' in lit else []
            want=tail[-1] if tail else lit
            hit=[f for f in near if want in T(f)]
        if not hit and lit in('DOMContentLoaded','foms:main-content-swapped'): hit=[f for f in cand+[x for x in near if x.endswith('_main.ts')] if 'startScreen' in T(f)]
        new=', '.join(dict.fromkeys(hit))
    for k,v in HAND.items():
        if not new and k in name: new=v
    if not new:   # 다른 구역이 맡은 옛 파일
        for o in olds:
            for k,v in OTHERS.items():
                if k in o: new=v
    if new: L[i]=l[:-len('|  |  |')]+f'| {new} |  |'; n+=1
    else: left[sec].append(name+' @ '+','.join(o for o in olds if not files.get(o)) [:80])
if '--write' in sys.argv: open(p,'w',encoding='utf-8').write('\n'.join(L))
print('채움',n)
for s,v in left.items(): print(s,'남음',len(v)); [print('   ',x) for x in v[:int(os.environ.get('N','12'))]]
