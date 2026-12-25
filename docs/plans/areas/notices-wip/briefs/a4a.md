# a4a — 급한 알림 빨간 창과 소리 (사본 /tmp/a4a, 표 R8-a4-urgent). alerts_common.md 도 읽는다.
옛 파일: `static/js/foms/{foms-urgent-alert.js(294),foms-urgent-keytrap.js(51),urgent-sound.js(265)}`.
새 파일: `frontend/alerts/{urgent,urgent_keytrap,urgent_sound,urgent_view}.ts` · 시작 파일 `urgent_main.ts`(소리 → 키 → 창 차례).
- 갈림 줄 자리: `layout_head.html:673-676`(소켓 로더보다 먼저) · `drawing/wizard.html:19,808-810` · `brain/ds/layout.html:28,30-32` · `measurement/map_view.html:1328,1562-1564`. 스크립트 세 줄은 `alerts-urgent.js` 하나가 된다.
- 남길 이름: `window.{FOMSUrgentAlert,FOMSUrgentKeyTrap,FOMSUrgentSound,triggerUrgentBriefingAlert}` 와 그 안의 함수 모두, 신호 `foms:urgent-shown` · `foms:urgent-acked` · `foms:urgent-sound-state`, BroadcastChannel 이름과 `{type:'ack',notification_id}`, 브라우저에 담는 열쇠, `#foms-urgent-alert`.
- **확인을 누르기 전에는 닫히지 않는다.** 404 는 닫고, 다른 실패는 오류 글을 보인다. 여러 개면 줄 서서 하나씩. 다른 탭에서 확인하면 여기서도 닫힌다. 소리는 확인하면 멈추고, 화면을 한 번 누른 뒤에만 난다. 마이크 · 카메라 권한과 상관없다.
- 옛 파일이 스스로 이름을 만들기 전에 다른 defer 스크립트가 부르는지(`layout_head.html:782,815-817`, `foms-floor-alarm.js`, `foms-drawing-alert.js`) 보고 차례를 지킨다.
- 견줄 장면: behave 의 `urgent_shown`(세 크기). 화면은 주문 화면 · 도면 마법사 · 지도 · `/brain`(404 면 뺀다) 에서 빨간 창이 뜬 모습. 지도 줄이 없으면 네 스크래치 목록에 `/map_view` 를 더한다.
- CSS(`foms-urgent-alert.css`)는 총괄이 따로 옮긴다. 이 작업은 스크립트만 맡고 CSS 줄에는 갈림 줄을 넣지 않는다. 새 창의 클래스와 이름표는 옛것과 똑같이 둔다.
