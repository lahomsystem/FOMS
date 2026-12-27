"""시안의 가상 주문. 오늘은 2026-12-24(목), 12/25 와 1/1 은 쉬는 날이다."""
import sys, json, datetime as d
sys.path.insert(0,'C:/tmp/foms-s-my-tasks-flow'); sys.path.insert(0,'../kit')
from foms.services.common.business_calendar import add_business_days
T=d.date(2026,12,24); K=['measure','drawing','confirm','production','build']; LEAD=dict(measure=4,drawing=3,confirm=2,production=1)
def iso(s): m,dd=map(int,s.split('/')); return d.date(2027 if m<6 else 2026,m,dd).isoformat()
def build(id,name,item,road,due,now,done,note,balance='',act='',who=(),meas=''):
    steps=[]
    for i,k in enumerate(K):
        by='' if not due or k=='build' else add_business_days(d.date.fromisoformat(iso(due)),-LEAD[k]).isoformat()
        st='done' if i<K.index(now) else 'now' if k==now else 'todo'
        day=iso(done[i]) if i<len(done) and done[i] else ''
        if k=='build': day=iso(due) if due else ''
        if k=='measure' and st!='done': day=iso(meas) if meas else ''
        late=max(0,(T-d.date.fromisoformat(by)).days) if st=='now' and by else 0
        steps.append(dict(key=k,state=st,day=day,by=by,late=late,who=who[i] if i<len(who) and st=='done' else '',note=note if st=='now' else ''))
    return dict(id=id,name=name,phone=f'010-0000-{id}',item=item,address=f'서울시 가상구 시험로 {road}',due=iso(due) if due else '',balance=balance,steps=steps,act=act,can_set=not due)
W=('시험영업','시험도면','고객 확인','시험공장')
import ui
b=ui._board('board'); sch={r['id']:r['date'] for r in b['schedule'] if r['kind']=='construction'}
for w in b['waiting']: w.update(kind='construction',due=sch.get(w['id'],''))
key=lambda r:(not r['due'],r['due']); b['waiting'].sort(key=key); b['confirms'].sort(key=key)
b['builds']=[
 build(9055,'안연습','신발장','21','12/24','build',['12/8','12/14','12/17','12/23'],'오늘 시공합니다.',who=W),
 build(9073,'조연습','신발장','33','12/26','production',['12/9','12/15','12/18'],'공장에서 만드는 중입니다.','48만',who=W),
 build(9102,'김가상','붙박이장 외 1','5','12/28','confirm',['12/10','12/18'],'고객에게 보낸 지 6일 됐습니다.',act='confirm',who=W),
 build(9069,'윤표본','주방 싱크대','12','12/29','production',['12/8','12/15','12/21'],'공장에서 만드는 중입니다.','120만',who=W),
 build(9080,'표가상','냉장고장','17','12/29','drawing',['12/15'],'도면팀이 4일째 그리고 있습니다.',who=W),
 build(9133,'신보기','드레스룸','9','12/31','measure',[],'실측일은 12/23(수)이었습니다. [실측 완료]를 아직 안 눌렀습니다.',act='measure',meas='12/23'),
 build(9110,'최보기','붙박이장','40','1/6','confirm',['12/14','12/21'],'도면이 온 지 3일 됐고, 고객에게 아직 안 보냈습니다.',act='confirm',who=W),
 build(9093,'장임시','주방 싱크대','28','1/8','drawing',['12/18'],'도면팀이 4일째 그리고 있습니다.',who=W),
]
due={r['id']:r['due'] for r in b['builds']}
for g_ in ('confirms','payments','waiting'):
    for r in b[g_]:
        if r['id'] in due: r['due']=due[r['id']]
b.setdefault('unowned',[])
b['unbuilt']=[
 build(9115,'정시험','붙박이장','2','','confirm',['12/11','12/21'],'고객에게 보낸 지 3일 됐습니다.',act='confirm',who=W),
 build(9128,'권시험','신발장','19','','measure',[],'CS팀이 아직 실측일을 잡지 않았습니다.'),
]
for r in b['builds']:
    if r['id'] in (9102,): r['steps'][2]['note']='고객에게 보낸 지 6일 됐습니다.'
b['overdue']=b['overdue'][:2]
b['schedule']=[r for r in b['schedule'] if r['id']!=9133]
b['counts']={'todo':len(b['as_drawings'])+len(b['confirms'])+len(b['payments']),'late':sum(c['late'] for c in b['confirms']),'risky':sum(1 for r in b['builds'] if any(s['late'] for s in r['steps']))}
json.dump(b,open('board.json','w',encoding='utf-8'),ensure_ascii=False)
for r in b['builds']: print(r['name'],r['due'],[(s['key'][:4],s['by'][5:],s['late']) for s in r['steps'] if s['state']=='now'])
