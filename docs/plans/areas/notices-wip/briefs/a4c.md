# a4c — 관리자 알림 보내기 화면과 현황판의 PC 종 (사본 /tmp/a4c, 표 R8-a4-send). alerts_common.md 도 읽는다.
옛 파일: `templates/admin/notifications_send.html`(209, 안에 든 스크립트 포함) · `static/js/admin/push-subscription-status.js`(114) · `static/js/orders/dashboard-notifications.js`(136) · `static/css/contexts/orders/dashboard-gateway-notifications.css`(159).
새 파일: `templates/alerts/send.html` · `frontend/alerts/{send,send_status,pc_bell}.ts` · `pc_bell.css` · 시작 파일. 내보내는 이름은 `alerts-send`(보내기 화면, 스크립트 둘을 하나로) · `alerts-pc-bell` · `alerts-pc-bell.css`. `shared` 와 `screens` 가운데 무엇인지는 옛것이 셸 안에서 다시 도는지 보고 정한다.
- 갈림 줄 자리: 새 라우트 `foms/areas/alerts/routes/admin_send.py:14` 의 템플릿 이름을 새것으로 바꾼다. PC 종은 `templates/partials/shared/js_chains/erp-dashboard-entry.html:11`(주소 목록이라 스크립트가 차례대로 이어 싣는다: 모듈이 아니라 보통 스크립트로 싣는지 `static/js/orders/erp-dashboard-entry.js` 를 보고, 그러면 iife 로 나오는 `screens` 칸을 쓴다) · `templates/orders/partials/dashboard_main.html:234`.
- PC 종의 뼈대(`#notification-btn` · `#notification-panel` · `#notification-list` · `#notification-badge`)는 현황판 · 시공 · 생산 화면 조각에 있고 우리 것이 아니니 그대로 둔다. 옛 파일이 밖으로 내놓는 이름(함수 선언 포함: 보통 스크립트의 함수는 `window` 에 붙는다)을 다른 스크립트나 `onclick` 이 부르는지 `grep` 하고, 부르면 `window` 에 그대로 붙인다.
- 남길 이름: `window.__FOMS_PUSH_STATUS_TABLE_BOUND`, 배지 구독 이름 `erp-dashboard-page-badge`, `#notifSendForm` 안의 모든 `id`.
- 저장소는 공개다. 화면 글자는 그대로 두되 새로 쓰는 글에 사람 이름을 넣지 않는다.
- 견줄 장면: behave 의 `send_notice`(pc · phone). 화면은 `/admin/notifications` · `/erp/dashboard` 에서 PC 종을 연 모습 · 시공 화면의 종.
