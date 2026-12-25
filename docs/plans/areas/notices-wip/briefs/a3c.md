# a3c — 알림 짚어 주기와 알림 창 모양 (사본 /tmp/a3c, 표 R8-a3-focus). alerts_common.md 도 읽는다.
옛 파일: `static/js/foms/mobile-notification-focus.js`(127) · `static/css/components/foms-notification-center.css`(420).
새 파일: `frontend/alerts/focus.ts` · 시작 파일 `focus_main.ts` · `frontend/alerts/panel.css`(500줄 안).
- 갈림 줄 자리: `layout_scripts.html` 의 `mobile-notification-focus.js`(84), `layout_head.html:386`. CSS 는 모든 화면에 늘 실리니 머리에 그대로 두고 선택자의 힘과 차례를 바꾸지 않는다. 옛 스크립트가 그린 창과 새 스크립트가 그린 창 모두에 맞아야 한다.
- 남길 이름: `window.__FOMS_NOTIF_FOCUS_BOUND`, `window.FOMSNotificationCenter`(부르기만), 신호 `foms:notif-list-rendered` · `foms:main-content-swapped`, 주소 값 `open_notif`(지우는 때도 그대로).
- 기다리는 시간(다시 해 보기 · 목록 기다리기 · 짚은 표시)을 가짜 시계로 옛것과 견준다.
- 견줄 장면: behave 의 `bell_focus`(세 크기), 화면은 창을 연 모습(빈 목록 포함) · 긴 목록 · 급한 줄 · 어두운 화면.
