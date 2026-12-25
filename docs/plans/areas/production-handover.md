# 생산 구역 인계 글 (2026-12-25, 쉬는 자리)

전체 총괄의 말에 따라 여기서 쉰다. 다시 시작하라는 말이 오면 이 글과 `production-progress.md` 만 읽고 이어 간다. 이 세션의 임시 폴더가 사라져도 이 글로 이어 갈 수 있게 적었다.

## 어디까지 했나

| 묶음 | 서버 코드 | 화면 |
|---|---|---|
| 자재 `production_materials` | 끝. 옛 · 새 서버 답 견주기도 끝(다름은 HTML 의 CSS · JS 링크 줄뿐) | 코드 끝. 브라우저 견주기 남음 |
| 포장 `packing` | 끝 | 코드 끝. 실제 앱 화면으로 견주기 남음 |
| 재제작 `remake` | 끝 | 코드 끝. 브라우저 견주기 남음 |
| 부품 표시 `production_marks` | 끝 | 펜 스크립트(j10) 남음 |
| 제작 단계 `production_steps` | 끝 | 따로 옮길 화면 없음 |
| 현장 `production_floor` | 끝 | 하는 중(아래) |

올리기 전에 돌린 것: `npm run check` 통과, `npx vitest run tests/frontend/production_floor` 804개 통과(작업 시트와 PC 창 초안은 시험이 없어 여기에 들지 않는다). 파이썬 시험은 이번에 다시 돌리지 않았다.

`area_gate.py` 와 검토는 어느 묶음에서도 아직 돌리지 않았다. 그래서 '끝난 덩이'는 아직 없다.

## 현장 화면에서 덜 된 것

1. **`frontend/production_floor/sheet/`(부품 11개)와 `pc/`(부품 8개)는 초안이다.** 읽어 둔 메모를 보고 썼고, 옛 파일과 한 줄씩 맞대 보지 않았다. 옮긴 표 · 까닭 · 시험도 없다. 표가 없으니 `moved_same.py` 가 '모자람 0'이라고 해도 이 둘은 세지 않은 것이다.
   - 옛 파일: `static/js/production/foms-production-sheet-parts.js` · `foms-production-sheet-rework.js` → `sheet/`, `foms-production-pc-sheet.js` · `foms-production-pc-sheet-write.js` → `pc/`.
   - 할 것: 함수마다 맞대 보고 고치기 → 표 `sheet-parts.json` · `pc-sheet.json` 과 `.by_hand.json` → 견주는 시험 → `moved_same` · `npm run check` · `vitest` · `clean_area`.
   - `pc/` 는 옛 전역 `FomsPcSheet`(open · close)를 내놓지 않는다. 옛 파일 둘과 파이썬 시험 둘(`test_production_pc_sheet_screen.py` · `test_production_step_expand_screens.py`)만 쓰는 이름이라, 넣을지는 이어 할 때 정한다.
2. **아직 옮기지 않은 스크립트**: `foms-production-sheet-page` · `-sheet-swipe` · `-sheet-factory` · `-sheet-date`(합쳐 34KB, 둘로 나눠 맡긴다) · `-defects`(9.5KB). 맡길 때는 `production-floor-js-brief.md` 를 그대로 넘긴다.
3. **템플릿 35개(`templates/production_floor/` · `templates/production_base/layout.html`)는 도구로 옮긴 그대로다.** 아직 아무 화면도 부르지 않는다.
   - 설명글 171줄에 날짜 · 정한 사람 · 옛 작업 번호가 남아 `clean_area.py production_floor` 에 걸린다. 까닭이 필요한 것만 쉬운 말로 짧게 다시 쓰고 나머지는 지운다. 빈칸을 지우는 `{#- -#}` 꼴과 줄 자리는 지켜야 그려지는 HTML 이 같다. 설명글 속 사람 이름은 홍길동 · 김철수 · 이영희로 바꾼다.
   - `sheet.html` 의 포장 조각은 아직 옛 `shipment/partials/packing_prod_entry.html` 이다. `packing/production_button.html` 로 바꾸거나 옛 조각의 갈림 줄에 맡긴다.
   - `home_scripts` · `home_styles` · `home_early` 와 `sheet.html` 의 싣는 줄은 새 묶음 이름으로 손으로 다시 짠다. `js/common/inspect-photo-viewer.js` 는 판 묶음 앞에 그대로 싣는다.
   - 새 routes 가 새 템플릿을 그리게 바꾼다: `production_floor/routes/{home,home_steps,sheet}.py`, `production_marks/schemas/part_sheet.py` 의 `PC_MACROS`.
   - `templates/production_materials/{materials,materials_stats}.html` 이 부르는 옛 `production/layout.html` 도 `production_base/layout.html` 로 바꾼다.
   - `move_template.py` 를 `--force` 로 다시 돌리면 손으로 고친 것이 지워진다.
4. **CSS 는 시작하지 않았다.** `static/css/contexts/production/` 의 home · parts · pc · sheet · defects · my-steps · floor-alarm · defect-report 와 `foundation/foms-tablet-production-kanban.css`. 새 이름은 `tools/qa/moves/production_floor/screens.json` 의 `assets` 에 있다. 도구는 `move_css.py`.
5. **`main.ts` 와 `entries.json` 도 없다.** 부르는 차례는 아래와 같다.

## 스크립트를 부르는 차례

- 첫 화면: `startStepPanes` → `startSteps`(공정 탭) → `startDays` → `startLang` → `startStylusTap` → `startHomeActions` → `startRowReturn`. `startSteps` 는 꼭 `startHomeActions` 앞이다.
- 부품 판(`startHome(root, 'board', …)`): 영어 표 → `startViewer` → `startZoom` → `startSwipe` → `startClaim` → `startModal` → `startCancel` → `startCrew` → `startGive` → `startFinish` → (옛 `inspect-photo-viewer.js`) → `startInspectUpload` → `startInspectPhotos` → `startNear` → `startParts` → `startSync` → `startLive` → `startFresh` → `startFlow`. 판이 없는 탭은 `startFlow` 만.
  `startCancel` · `startFinish` · `startInspectPhotos` 는 `startModal` 이 내놓은 객체를 고치니 그 뒤라야 한다.
- 그 밖: 날짜 탭은 `startAsDone`, 도면 요청이 되는 판은 옛 펜 주인 스크립트 뒤에 `startRequestImage`, 불량 창이 있는 화면은 작업 시트 부품 뒤에 `startDefectReport`, PC 는 `startEdit(뿌리)`(화면이 갈아 끼워질 때마다 다시 부른다).
- 작업 시트: `startSheetParts` → (sheet-page) → `startRowReturn` → `startLang` → `startStylusTap` → (sheet-swipe) → `startSheetRework` → (sheet-factory · sheet-date) → PC 창 → `startEdit` → `startDefectReport`.
- PC 창: 옛 화면은 `pc-sheet` 다음에 `pc-sheet-write` 를 실었다. 창을 자동으로 열 때 저장 쪽이 먼저 있어야 하는지 보고 차례를 정한다.
- 옛 스크립트와 새 스크립트를 한 화면에 함께 싣지 않는다.

## 화면을 다 옮긴 뒤 할 것

1. 견줄 준비물: 기능 스위치를 끈 목록(`tools/qa/urls/…_off.txt`), `tools/qa/profiles/production_floor.py` 와 현장 화면 목록. 제작 단계 · 부품 표시는 서버만 바뀌어 화면에 새 표시가 없으니 `switch_moment` · `side_by_side` 를 어떻게 볼지 정한다.
2. 구역마다 `compare_area.py <스위치> . all --here 3 --out <폴더>`(`--here` 를 빼면 공개 저장소에 임시 가지가 올라간다), 이어서 `side_by_side` · `same_styles` · `switch_moment` · `open_tabs` · `wrong_copies` · `feature_seen` / `feature_match`.
3. 진짜 브라우저로 볼 것: 확인 창 안에서만 도는 Tab, 닫은 뒤 초점, 불량 사진 올리기, 요청 창 그림, 펜 찍기, 새 코드끼리 모두 이어 돌린 부품 판.
4. 장부: `in_step.py seen production --area "생산"` 과 화면 표 폴더마다. 나눈 표에는 `after` 를 적는다.
5. 구역마다 `area_gate.py <스위치>` 와 검토. 돈 · 저장 · 권한은 한 번 더.
6. 날짜 되풀이 고침을 현장 화면 전체로 한 번 더 센다.
7. 글 정리: `production-tasks.json` · 계획서 · `production-boundary.tsv` 에 남은 옛 이름 `production_screen`, 답이 온 `production-needs.tsv` 줄. 계획서 8절에 옛 결함 목록(부품마다 `.by_hand.json` 과 시험에 까닭이 있다).
8. `tests/postgres/test_production_floor_alarm_pg.py` 는 고친 뒤 아직 돌리지 않았다.

## 새로 안 다른 점 (진행 글의 '일부러 다른 점'에 더할 것)

- 화면을 떠나면 그 화면이 붙인 문서 듣기 · 되풀이 시계 · 지켜보기를 모두 뗀다. 옛것은 계속 듣고 있었다.
- 두 번 도는 것을 막던 옛 표시(`__FOMS_PROD_HOME` · `__FOMS_PROD_EDIT` · `__FOMS_PROD_STEPS_BOUND` · `data-foms-…-bound`)는 세우지 않고 `data-started-<이름>` 을 쓴다.
- 가려진 동안 온 신호를 화면이 다시 보일 때 바로 받는다. 옛것은 길면 30초 늦었다(코드를 읽어 안 것이고 시험은 없다).
- 재제작 갈림 줄: `templates/construction/dashboard.html` 12줄, `construction/partials/dashboard_fragment.html` 8줄, `construction/partials/remake_report_sheet.html`, `shipment/partials/remake_board.html`.

## 새로 안 옛 결함 (새 코드도 똑같이 둠)

- 내 공정 화면에서 완료나 완료 취소를 누르고 답이 오기 전에 다른 화면으로 가면, 답이 온 뒤 내 공정 화면으로 끌려온다(코드를 읽어 찾음).
- 주문 문서가 글자로 저장된 옛 주문에서 포장 · AS 생산 완료를 저장하면 문서의 나머지 내용이 사라진다. 운영에 그런 주문이 있는지는 확인하지 않았다. 완료 취소 · 보류 · 출고 상태는 500 이 난다.
- 공정 칸을 같은 되풀이 막는 번호로 다시 보내면 500 이 난다.
- 불량 알림은 담당 이름이 맞는 사람이 없으면 아무도 못 받을 수 있다.
- 불량 창에서 초점이 창 밖일 때 Shift+Tab 이 엉뚱하게 움직이고, 큰 그림 대체 글과 요청 창 글은 영어로 바뀌지 않는다.
