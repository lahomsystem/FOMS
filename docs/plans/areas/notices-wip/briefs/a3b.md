# a3b — 휴대폰 알림 켜기와 다시 맞추기 (사본 /tmp/a3b, 표 R8-a3-push). alerts_common.md 도 읽는다.
옛 파일: `static/js/foms/mobile-push.js`(662) · `static/js/foms/foms-alert-sync.js`(124).
새 파일: `frontend/alerts/{push_device,push_steps,push_subscribe,push_state,sync}.ts` · 시작 파일 `push_main.ts` · `sync_main.ts`.
- 갈림 줄 자리: `layout_scripts.html` 의 `foms-alert-sync.js`(`data-alert-sync-target` 을 그대로 준다. 옛 코드가 `document.currentScript` 로 읽는다면 `type="module"` 에서는 비어 있으니 id 나 선택자로 찾는다. 이것은 손본 까닭으로 적는다) · `mobile-push.js`. `sync.js`(공용)가 먼저 실려야 한다.
- 남길 이름: `window.{FOMSAlertSync,__FOMS_MOBILE_PUSH_BOUND}`, 배지 구독 이름 `app-icon-badge`, sessionStorage 열쇠, BroadcastChannel 이름, 신호 `foms:alert-ack`, `/erp/api/notifications/push/*` 로 보내는 값의 열쇠.
- **아이폰은 손가락으로 누른 그 순간에만 알림 허락을 물을 수 있다.** 누름 → 허락 묻기 사이에 새로 기다리는 일(await)을 넣지 않는다. 허락을 묻기까지의 차례를 시험으로 옛것과 견준다.
- 기기 · 브라우저 갈래(아이폰 사파리 · 홈 화면에 더한 앱 · 안드로이드 크롬 · 삼성 · 지원 안 됨 · 거절함 · 켜짐)마다 나오는 글이 같은지 표로 견준다.
- 견줄 장면: behave 의 `push_steps`(세 크기).
