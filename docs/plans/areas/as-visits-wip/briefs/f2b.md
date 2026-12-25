# f2b — 사진 차례 · 열 너비 · 사진기 단추 · 태블릿 대조   폴더 /tmp/f2b
먼저 /tmp/briefs/common.md, /tmp/briefs/script.md 를 읽는다. 표 이름 `R16-f2b`.
- `static/js/cs/as-attachment-order.js`(147) → `attachment-order.ts` · `static/js/cs/as-dashboard-columns.js`(183) → `columns.ts` · `static/js/foms/as-camera-bar.js`(40) → `camera-bar.ts` · `static/js/foms/tablet-as-compare.js`(159) → `tablet-compare.ts`.
- `window.fomsAsAttachmentOrder` 는 주문(`erp-order-shared.js`)과 협력사 옛 화면도 부른다. `frontend/as_board/file-order.ts` · `outside.ts` 의 `fileOrderMaker()` 가 이것을 쓴다.
- 열 너비는 `localStorage` 에 남는다. 이름과 꼴을 바꾸지 않는다. `foms:erp-shell-fragment-swapped` · `foms:as-pc-table-loaded` 신호가 스크립트보다 먼저 와도 놓치지 않는지 본다.
- 태블릿 대조는 휴대폰 v2 를 쓰는 사람에게만 실린다(`as_dashboard_body.html` 의 `erp_mobile_v2_enabled`). 그 조건이 아닌 화면에서 새 코드가 움직이지 않게 하는 길을 정하고(화면에 그 단추가 없으면 저절로 안 움직이는지 확인) 보고에 적는다.
- `camera-bar` 는 `window.FOMSPhotoCapture`(공용 옛 도구)를 쓴다. `ask` 로 찾는다.
