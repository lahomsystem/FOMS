# a4b — 급한 호출 보내는 창 (사본 /tmp/a4b, 표 R8-a4-call). alerts_common.md 도 읽는다.
옛 파일: `static/js/foms/urgent-call.js`(297) · `static/js/foms/urgent-call-order.js`(182) · `templates/partials/shared/urgent_call.html`(50).
새 파일: `frontend/alerts/{call,call_people,call_order}.ts` · 시작 파일 `call_main.ts`(주문 고르기 → 창 차례) · `templates/alerts/urgent_call.html`.
- 갈림 줄 자리: `layout_scripts.html` 의 include(85)와 스크립트 두 줄(86 · 87). 창 모양 CSS 는 공용 것이면 그대로 둔다.
- 남길 이름: `window.{fomsUrgentCall,fomsUrgentOrder,__FOMS_URGENT_CALL_BOUND}` 와 그 안의 함수, `#fomsUrgentCallModal`, `data-foms-urgent-*` 모두(다른 화면이 `[data-foms-urgent-open]` · `[data-foms-urgent-call][data-order-id]` 를 누른다).
- 받을 사람 고르기 · 빼기 · 팀 묶음 · 글자 수 · 주문 찾기의 기다리는 시간 · 두 번 누르기 막기 · 429 글 · 보낸 뒤 창 닫기가 옛것과 같은지 견준다. 보내는 값의 열쇠와 차례도 같아야 한다.
- 견줄 장면: behave 의 `urgent_call` · `urgent_call_refused`(세 크기).
