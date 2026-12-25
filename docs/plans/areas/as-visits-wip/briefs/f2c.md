# f2c — 재접수 시트 · 도면 부탁 창   폴더 /tmp/f2c
먼저 /tmp/briefs/common.md, /tmp/briefs/script.md 를 읽는다. 표 이름 `R16-f2c`.
- `static/js/cs/as-reintake-sheet.js`(342) → `reintake-sheet.ts` 와 필요하면 하나 더 · `static/js/cs/as-dashboard-drawing-request.js`(296) → `drawing-request.ts` 와 필요하면 하나 더.
- 도면 부탁 창은 body 에 붙고(`:244`) 적던 메모와 붙인 사진이 들어 있다. 화면을 옮겨도 옛것처럼 남고, 단추 · 붙여넣기 · 끌어 놓기 · Esc 가 되는지 본다. 돌아와서 다른 줄의 단추를 누르면 옛것처럼 하나만 떠야 한다(`frontend/as_board/availability.ts` 가 같은 문제를 푼 본보기).
- 재접수 시트도 보내는 중에 화면을 옮겼다가 돌아오면 단추가 눌리는지, 두 번 접수되지 않는지 본다.
- 재접수 시트는 접수 전 확인 창(`FomsAsFinishAsk`)을 부른다. 다른 일꾼(f2a)이 옮기는 중이니 `ask('FomsAsFinishAsk')` 로 찾아 쓰고, 이름과 꼴은 옛 파일 `static/js/cs/as-finish-ask.js` 대로 본다.
