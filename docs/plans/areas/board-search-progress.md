# 현황판 · 검색 구역 진행 (R4)

전체 총괄이 이 글만 보고 어디까지 됐는지 안다. 작업이 끝날 때마다 한 줄, 한 시간에 한 번은 커밋하고 올린다.

## 지금

- 가지를 만들고 시험 삼아 옮긴 코드를 넣었다. 총괄은 아직 시작하지 않았다.

## 이미 들어 있는 것 (12-25 전체 총괄이 넣음)

| 무엇 | 어디 | 어디까지 |
|---|---|---|
| 과거 이력 서버 | `foms/areas/history/` · 표 `R4-h1.json` | 다 옮겼다. 함수 9개 가운데 7개는 옛것과 같고 둘(`history_dashboard` · `history_tablet_sheet`)은 나눠 썼다. `tests/domains/test_history_same.py` 가 역할 8가지로 주소 290개쯤의 답 · SQL 을 옛것과 견준다. 스위치 이름은 `history` |
| 과거 이력 시험 표 | `tests/support/history_paths.py` | 이력 시험 셋이 이 표로 옛 자리와 새 자리를 고른다 |
| 과거 이력 휴대폰 스크립트 | `frontend/history/phone.ts` · 표 `R4-h2-script.json` | 옮기기만 했다. 화면에 잇지 않았다(`entries.json` 없음) |
| 통합 검색 스크립트 | `frontend/search/*.ts` · 표 `R4-s2-script.json` | 옮기기만 했다. 잇지 않았다 |
| 휴대폰 목록 스크립트 | `frontend/board/queue/*.ts` · 표 `R4-b4-queue-script.json` | 옮기기만 했다. 잇지 않았다 |

## 넘겨받을 때 알아 둘 것

- 길거나 갈래가 많아 나눠야 하는 `.ts` 함수 다섯: `search/overlay.ts` 의 `navigateToResult`, `search/start.ts` 의 `onClick` · `onKeydown`, `board/queue/more-cards.ts` 의 `watchListEnd`, `board/queue/focus-card.ts` 의 `focusQueueOrderCard`.
- 옛 `search.js` 와 휴대폰 목록 스크립트는 `templates/partials/shared/foms_app_shell.html` 이 모든 휴대폰 화면에 싣는다. 이 파일은 바탕 것이라 고치지 않는다. 새 스크립트로 가르는 줄이 필요하면 `docs/plans/areas/board-search-needs.tsv` 에 적는다. 템플릿에서는 `area_is_new("search")` 로 물을 수 있다.
- 옛 파일 이름을 글자로 찾는 시험이 열 개쯤 있다(`search.js` · `mobile-queue-scroll.js` 따위). 새 코드로 돌릴 때 빨개지면 시험 표로 자리를 고르게 한다.
- `static/js/orders/order-change-history.js` 는 주문 구역이 옮긴다.
- 속도 기준: 옛 코드와 견줘 가운데 값은 10%, 느린 쪽 5%(p95)는 15% 안. SQL 횟수는 늘지 않는다.
- 태블릿 현황판의 옆 창 주소(`/erp/dashboard/tablet-sheet/<id>`)는 옛 코드에서 실패하는 답이 섞여 있다. 어떤 때 실패하는지 찾아 옛 결함으로 적는다. 고치지는 않는다.

## 정한 것과 까닭

## 남은 것
