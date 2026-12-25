import os
S=os.path.dirname(os.path.abspath(__file__))
TAIL=open(S+'/briefs/next/g1a.md',encoding='utf-8').read(); TAIL=TAIL[TAIL.index('주의(모두 같음)'):]
J={
'x1a':('opus','x1','order_trash',1_160_001,1_060_001,'service/mobile_delete.py(228) · mobile_delete_guard.py(62) · trash_mirror.py(92) · routes/mobile.py(16)','mobile_delete_order_response(111줄, 복잡도 15) · soft_delete_with_trash_mirror(60줄) · service 의 flask(g · jsonify · request · session · current_app). trash_mirror 의 current_app 은 부르는 쪽 routes 가 넘기는 값으로 바꾸되 부르는 때와 값이 같아야 한다.'),
'x1b':('opus','x1','order_trash',1_170_001,1_070_001,'service/soft_delete.py(292) · trash_rows.py(164) · routes/page.py(188)','_transition(86줄) · delete_order(75줄) · 같은 코드(soft_delete.py 217 과 256) · 넓은 except 네 곳 · 함수 안 import · service 의 flask.flash. x1a 를 옮긴 뒤.'),
'e1a':('opus','e1','order_edit',1_180_001,1_080_001,'service/edit_form.py(408)','_parse_order_options · _apply_edit_to_structured_data · _read_edit_form_values · _collect_edit_changes(복잡도 28) · _describe_order_changes. 500줄 안이라도 하는 일이 셋(폼 읽기 · 바뀐 것 모으기 · 바뀐 것 글로 쓰기)이니 파일을 나눠도 된다. 바뀐 내역 글은 한 글자도 달라지면 안 된다. 폼 값은 빈 글자 · 공백 · 숫자 아닌 글자까지 넣는다.'),
'e1b':('opus','e1','order_edit',1_190_001,1_090_001,'routes/page.py(270) · service/view_context.py(149) · queries/view_context.py(31) · service/bootstrap.py(67) · service/ledger.py(179)','edit_order(175줄, 복잡도 23) · build_order_edit_get_context(116줄, 중첩 7) · _build_erp_order_bootstrap(57줄). enqueue_geocode_order_address 는 foms.core.jobs 에 있다. GET 화면에 넘기는 값의 이름과 수가 옛것과 같은지 render_template 을 붙잡아 견준다. e1a 를 옮긴 뒤.'),
}
P='/tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs'
for n,(m,t,sw,o,u,f,x) in J.items():
    open(f'{S}/briefs/next/{n}.md','w',encoding='utf-8').write(f"""먼저 두 글을 끝까지 읽고 그대로 따른다: {P}/common.md 와 같은 폴더의 work.md.

작업 {n}({m}). 표 tools/qa/moves/order/R20-{t}.json, 스위치 {sw}, 사본 /tmp/order-{n}, 메모 /tmp/order-{n}-memo.md, 시험 tests/areas/{sw}/test_same_{n}.py, 주문 번호 {o}~ · 사람 번호 {u}~.
맡은 파일: foms/areas/{sw}/ 의 {f}. 나머지는 다른 몫이다.
손볼 함수: {x} 그리고 clean_area 가 이 파일들에서 짚은 것.

"""+TAIL)
