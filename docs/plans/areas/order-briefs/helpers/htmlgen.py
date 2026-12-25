import os
S=os.path.dirname(os.path.abspath(__file__))
J={
'l1h-a':('opus','l1','order_list','templates/order_list/index.html 1~608줄의 style(601줄) · frontend/order_list/page/{list-page,foms-as-cycle-badge}.css',"list-page.css 가 그 style 의 사본인지 먼저 견준다. `!important` 가 일흔 줄이다. 무엇을 이기려던 것인지 자리별로 묶어서 본다. 템플릿에서는 style 덩이만 뺀다(나머지는 l1h-b)."),
'l1h-b':('opus','l1','order_list','templates/order_list/index.html 의 몸(609~1124줄)',"l1h-a 를 옮긴 뒤. 줄 하나 · 거르기 막대 · 휴대폰 카드 · 한꺼번에 바꾸기 창으로 나눈다. 스크립트 덩이는 l1h-c 몫이라 그대로 둔다."),
'l1h-c':('opus','l1','order_list','templates/order_list/index.html 의 script(606줄) → frontend/order_list/page/*.ts',"l1h-b 를 옮긴 뒤. 하는 일대로 셋이나 넷으로 나눈다."),
'd1h':('sonnet','d1','order_detail','templates/order_detail/*.html(약 680줄) · frontend/order_detail/mobile/*.css(760줄)',"order_detail_mobile_v2.html(487줄)을 나눈다. 휴대폰 틀에 새 화면을 넣는 문은 둘이다(틀의 몸 class 와 머리 CSS)."),
'x1h':('sonnet','x1','order_trash','frontend/order_trash/page/foms-mobile-delete.css 와 남은 걸림',"x1w 가 끝나지 않은 것이 있을 때만."),
'n3h':('opus','n3','order_new','templates/order_new/add_order.html(841줄: 몸 380 · script 셋 416 · style 하나) · frontend/order_new/add/foms-product-item.css',"스크립트가 부르는 것이 e3 의 새 묶음에 있으면 다른 구역이라 import 하지 못한다. `ask` 로 찾는다. e3-8 과 n3w 를 옮긴 뒤."),
'n4h':('opus','n4','order_new','templates/order_new/wizard/*.html(460줄) · frontend/order_new/wizard/foms-wizard.css(912줄) · draft/foms-draft-resume.css',"CSS 는 500줄 안쪽으로 나누고, 도구가 걸리는 '같은 코드'를 합친다. wizard_shell.html 안의 script 도 꺼낸다."),
'e1h':('opus','e1','order_edit','templates/order_edit/{edit_order_body,order_detail_split_panel,foms_order_detail_fragment,erp_order_js}.html · frontend/order_edit/page/*.css',"erp_order_js.html 이 옛 스크립트 마흔한 개를 싣는다. 새 묶음 하나로 바꾸는 줄은 보고만 한다(e3-8 뒤에 총괄이 넣는다)."),
'e2h-a':('opus','e2','order_edit','templates/order_edit/edit_order.html 첫 script(29~992줄)의 앞 절반',"하는 일대로 TS 파일로 나눈다. 뒤 절반은 e2h-b 가 잇는다. 어디까지 했는지 줄 번호로 적는다."),
'e2h-b':('opus','e2','order_edit','templates/order_edit/edit_order.html 첫 script 의 뒤 절반과 둘째 script(993줄부터), style= 서른두 곳',"e2h-a 를 옮긴 뒤."),
'e3h-a':('opus','e3','order_edit','templates/order_edit/erp_order_tab.html(828줄)',"자리별 조각으로 나눈다. 새 주문 등록 화면도 이 조각을 끼운다(order_new 는 다른 구역이니 order_rules/shared 로 옮길지 보고한다). PC 글자와 단추를 줄이지 않는다."),
'e3h-b':('opus','e3','order_edit','templates/order_edit/erp_order_tab_mobile.html(787줄)',"e3h-a 를 옮긴 뒤. 같은 자리의 조각을 함께 쓸 수 있으면 쓰되 모양이 다르면 따로 둔다."),
'e7h':('opus','e7','order_edit','templates/order_edit/estimate/estimate_pane.html(823줄)',"회사 이름 · 전화 · 계좌 같은 값 열 곳은 current_company() 에 있는 이름으로 읽고, 없는 값은 고치지 말고 자리와 뜻만 보고한다(값 글자는 보고에 적지 않는다)."),
'e5c':('sonnet','e5','order_edit','frontend/order_edit/items/*.css(1,057줄)',"erp-items-master-detail.css(530줄)를 나눈다."),
'e6c':('sonnet','e6','order_edit','frontend/order_edit/fields/*.css(703줄)',""),
'e8c':('sonnet','e8','order_edit','frontend/order_edit/{panels,autosave}/*.css(789줄) · templates/order_edit/panels/*.html(149줄)',"as_drift_banner.html 안의 script 를 꺼낸다."),
}
for n,(m,t,sw,f,x) in J.items():
    open(f'{S}/briefs/next/{n}.md','w').write(f"""# {n} ({m}) — 템플릿 · CSS 손보기
공통: ../common.md · ../web.md · ../html.md. 사본 /tmp/order-{n}. 메모 /tmp/order-{n}-memo.md.
맡은 것: {f}. 구역 {sw}.
표 tools/qa/moves/order/R20-{t}.json · R20-{t}.script.json. 까닭은 그 옆 .by_hand.json(있으면 줄만 더한다). 시험 tests/areas/{sw}/test_same_{n.replace('-','_')}.py · 스크립트를 꺼냈으면 tests/frontend/{sw}/{n}.test.ts.
{('- '+x) if x else ''}
""")
print(len(J))
