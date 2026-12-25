# f2a — AS 확인 창 넷   폴더 /tmp/f2a
먼저 /tmp/briefs/common.md, /tmp/briefs/script.md 를 읽는다. 표 이름 `R16-f2a`.
- `static/js/cs/as-finish-ask.js`(88) → `finish-ask.ts` · `static/js/cs/as-push-confirm.js`(282) → `push-confirm.ts` · `static/js/orders/erp-as-cancel.js`(164) → `cancel.ts` · `static/js/orders/erp-as-close-no-visit.js`(184) → `close-no-visit.ts`. 넘치면 한두 파일로 더 나눈다. cancel 과 close-no-visit 의 겹친 곳은 함께 쓰는 파일로 뺀다.
- 넷 다 주문의 옛 화면도 싣는다(`templates/orders/partials/erp_order_js.html`). script.md 5번이 가장 중요하다: AS방 보내기가 두 번 나가거나 취소가 두 번 저장되면 안 된다.
- `window.fomsConfirmAndSendAsPush` 와 `window.FomsAsFinishAsk` 는 남의 옛 화면도 부른다. AS 새 화면을 떠난 뒤에도 불릴 수 있으니, 떠난 뒤 부르면 어떻게 되는지 옛것과 견준다. 확인 창 `#asPushConfirmModal`(templates/cs/partials/as_push_confirm_modal.html)은 화면마다 따로 있을 수 있다.
- `window.__erpAsReceiveDraftKey = ''` 처럼 주문 화면의 값을 지우는 줄은 까닭을 읽고 같은 결과가 나게 옮긴다. 할 수 없으면 보고에 적는다.
- AS방으로 진짜 보내지 않는다. 시험의 가짜 서버로만.
