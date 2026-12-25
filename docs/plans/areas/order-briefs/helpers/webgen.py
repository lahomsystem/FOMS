import os
S=os.path.dirname(os.path.abspath(__file__))
# 이름: (모델, 표, 스위치 폴더, 파일, 덧붙일 말)
J={
'd1w':('sonnet','d1','order_detail/mobile','attachments products quest call-log call-filter timeline urgent-call',"call-log.ts 는 300줄 안쪽으로. 옛 노드 모듈 시험이 있으면 함께 돌린다. 급한 전화 단추는 실제로 전화를 건다. 시험에서는 이동을 막고 주소만 본다."),
'd3a':('opus','d3','order_detail/panel','core grid-resize attachment-list gateway attachments drawing-targets',"여덟 구역 화면이 부르는 전역 이름을 하나도 빼지 않는다. detail · start · drawing · quest · entry 는 d3b · d3c 몫이다. 함께 쓸 형은 types.ts 에 둔다."),
'd3b':('opus','d3','order_detail/panel','detail drawing',"d3a 를 옮긴 뒤. detail.ts(535줄)를 300줄 안쪽으로 나눈다."),
'd3c':('opus','d3','order_detail/panel','start quest entry',"d3b 를 옮긴 뒤. start.ts(431줄)를 300줄 안쪽으로 나눈다. 같은 코드로 걸리는 quest.ts 를 본다. 화면이 갈아 끼워질 때 다시 걸리는 것과 한 번만 걸리는 것을 옛것과 같게 둔다."),
'e3-1':('opus','e3','order_edit/shared','words amounts payment-marks names orderer order-id',"이 여섯을 다른 서른 넘는 파일이 부른다. 함께 쓸 형(주문 문서 · 품목 · 작업자 · 입금)은 새 types.ts 에 정하고 메모와 보고에 적는다. orderer.ts 의 회사 이름은 고치지 말고 자리만 보고한다. ORDER_ID 는 getter/setter 로 걸려 있어 옛 erp-order-shared.js 와 함께 실리면 터진다. 새 묶음은 옛 파일 대신 실린다고 보고, 이미 걸려 있을 때 어떻게 할지는 고치지 말고 보고한다."),
'e3-2':('opus','e3','order_edit/shared','workers payment-toggle balance-method notice amount-text amount-fields',"e3-1 이 만든 types.ts 를 쓴다. erpTogglePayment 는 ERP_ORDER_ENABLED 일 때만 걸린다."),
'e3-3':('opus','e3','order_edit/shared','item-rows item-row-parts new-item-row times',"new-item-row.ts(398줄)를 300줄 안쪽으로 나눈다."),
'e3-4':('opus','e3','order_edit/shared','load fill collect save save-once',"보내는 문서의 칸과 차례가 한 칸도 달라지면 안 된다. collect 는 갈래마다 옛것과 JSON 글자까지 견준다. If-Match 머리글과 409 때의 글도 본다."),
'e3-5':('opus','e3','order_edit/shared','as-receive as-receive-workers as-receive-form as-receive-files',"as-receive-form.ts(406줄)를 300줄 안쪽으로 나눈다."),
'e3-6':('opus','e3','order_edit/shared','attachments attachment-rights attachment-tile attachment-list item-attachments',""),
'e3-7':('opus','e3','order_edit/shared','attachment-preview attachment-upload attachment-paste phone-format address-search sections',"USE_DIRECT_UPLOAD 는 window.USE_DIRECT_UPLOAD 로 읽는다(옛 화면이 걸어 둔 값). attachment-upload 는 같은 코드로 여섯 곳이 걸린다."),
'e3-8':('opus','e3','order_edit/shared','message-parts message measure-days mount',"mount.ts(522줄)를 300줄 안쪽으로 나눈다. 앞 일곱 몫을 모두 옮긴 뒤에 한다. main.ts 에 넣을 줄을 e3 묶음 전체로 적는다."),
'e4a':('opus','e4','order_edit/autosave','kept collect save',"저절로 저장이다. save.ts(550줄)를 300줄 안쪽으로 나눈다. 보내는 때(기다리는 시간 · 떠날 때 · 다시 해 보기)와 If-Match 가 같아야 한다. 가짜 시계로 견준다."),
'e4b':('opus','e4','order_edit/autosave','restore cohort detail inline',"e4a 를 옮긴 뒤. detail.ts(367줄)를 나눈다."),
'e5a':('sonnet','e5','order_edit/items','master row-words pick-one pick-many picker-place',""),
'e5b':('sonnet','e5','order_edit/items','catalog options calc view wdc-split',"금액 계산이다. 옵션 · 할인 · 빈 값 · 글자로 된 숫자를 모두 넣어 옛 답과 견준다."),
'e6w':('sonnet','e6','order_edit/fields','date-multi name-chips discounts send-trace',"939줄이라 조금 크다. 창이 요약되면 메모부터 읽는다. 날짜를 여럿 고르는 칸은 바깥 라이브러리(flatpickr)를 쓴다."),
'e7a':('sonnet','e7','order_edit/estimate','words capture sheet',"capture.ts(309줄)를 300줄 안쪽으로."),
'e7b':('opus','e7','order_edit/estimate','preview column-widths columns',"preview.ts(907줄)를 하는 일대로 셋이나 넷으로 나눈다. e7a 를 옮긴 뒤."),
'e8a':('sonnet','e8','order_edit/panels','push-confirm as-receive-draft as-rounds as-drawing',""),
'e8b':('sonnet','e8','order_edit/panels','measure-done construction-done as-drift same-customer construction-only',""),
'n3w':('sonnet','n3','order_new/add','summary product-rows wizard-rows',"add_order.html 안의 스크립트 416줄은 이 몫이 아니다(n3h). summary.ts:20 의 회사 이름은 자리만 보고한다."),
'n4a':('opus','n4','order_new/wizard','collect merge fill check summary amounts',"보내는 문서의 칸과 차례가 옛것과 JSON 글자까지 같아야 한다. 함께 쓸 형은 types.ts 에 둔다."),
'n4b':('opus','n4','order_new/wizard','product-cards steps start',"n4a 를 옮긴 뒤. start.ts(421줄) · product-cards.ts(301줄)를 300줄 안쪽으로."),
'n5a':('sonnet','n5','order_new/send','trace server sheet send',"고객에게 나가는 글을 보내는 창이다. 보내는 요청의 주소 · 몸 · 차례 · 두 번 눌렀을 때를 옛것과 견준다."),
'n5b':('sonnet','n5','order_new/send','attachments enrich same-customer',""),
'n6w':('sonnet','n6','order_new/draft','client submit resume device',"905줄이라 조금 크다. client.ts(349줄)를 300줄 안쪽으로. 쓰다 만 주문이 사라지면 안 된다. 기기에 남기는 열쇠 이름과 값의 꼴이 같아야 한다(옛 화면이 남긴 것을 새 화면이 읽는다). node tests/support/erp_order_new_draft_node_checks.js 도 초록."),
}
for n,(m,t,d,f,x) in J.items():
    sw=d.split('/')[0]
    open(f'{S}/briefs/next/{n}.md','w').write(f"""# {n} ({m}) — 화면 스크립트 손보기
공통: ../common.md · ../web.md. 사본 /tmp/order-{n}. 메모 /tmp/order-{n}-memo.md.
맡은 파일: frontend/{d}/{{{','.join(f.split())}}}.ts. 이 밖의 파일은 읽기만 하고, 부르는 쪽 형을 맞춰야 하면 보고한다.
표 R20-{t}.script.json. 까닭 R20-{t}.script.by_hand.json(이미 있으면 줄만 더한다). 시험 tests/frontend/{sw}/{n}.test.ts.
{('- '+x) if x else ''}
""")
print(len(J))
