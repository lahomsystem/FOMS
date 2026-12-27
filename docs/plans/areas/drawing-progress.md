# 도면(drawing) 진행 글

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/drawing` 하나다.

## 여기까지 했고 다음은 이것

**지금 하는 것**(12-27 다시 시작): 많이 쓰는 덩이부터 하나씩 통째로 끝낸다. 차례는 작업실 목록(`drawing_workbench`) → 마법사(`drawing_wizard`) → 상세(`drawing_detail`) → 전달 · 확인 · 고치기 · 펜 · AS 다. 주간 한도의 60%에 가까워지면 올리고 쉬었다가 토요일(1월 2일)에 잇는다.

- **작업실 덩이 끝**(아래에 결과와 함께 받을 파일을 적었다).
- **마법사(`drawing_wizard`) 스크립트 나누기**: 끝난 조각 w5a · w5b · w5g · w8a · w9a · w9b · w5c · w10b · w8b · w10a · w5d · w11b(CSS) · w5e · w5f · w5h. **스크립트는 모두 끝났고 새 묶음 하나로 v1 · v2 · AS 가 돈다.** 템플릿(w11a)도 끝나 스위치를 켜면 마법사가 통째로 새것으로 뜬다(크로미움에서 v1 · v2 · AS 의 첫 화면 · 그리기 · 저장 요청이 같음). 이제 견주기와 관문을 한다. 함께 누르는 장면(`behave/drawing_wizard.py`)을 쓰고 있다.
- **상세(`drawing_detail`)**: 스크립트는 템플릿 안에 적힌 것까지 모두 옮겼다(d3a). 본문 템플릿과 `<style>` 889줄도 옮겼다(d3c). 도는 것은 d3b(작은 템플릿 8개 · CSS 둘)이고, **그것이 들어와야 새 상세 화면이 열린다**(지금 켜면 없는 템플릿 때문에 500). d3c 의 확인은 옛 글자를 빌려 놓고 잰 것이라 d3b 뒤에 한 번 더 돌린다. 그때 폭 84화면 · 요소 55,680개의 모양이 옛것과 같았다.
- 마법사 CSS: 겹치는 선언 여덟 곳은 선택자를 묶거나 값에 이름을 붙여 하나로 만들었다. 옮긴 그대로는 크로미움이 읽은 규칙이 옛것과 차례까지 같았고(613 · 251 · 20 · 42개), 묶은 뒤에는 폭 다섯 · 마우스와 손가락에서 요소 19,920개의 계산된 모양을 견줘 다름 0 이다.
- 끝난 덩이는 `drawing_agent` · `drawing_workbench` 둘이다. 켠 스위치는 없다. 서버는 아홉 덩이 모두 나눴다.

다음에 할 것:

1. 마법사: 견주기(화면 · API · 누르기) → 기능 목록 → 관문.
2. 상세: d3b → 두 갈래 시험 다시 → 누르는 장면 `behave/drawing_detail.py` → 견주기 → 관문.
3. handoff · confirm · fix · pen · as: 견주기 다시, 기능 목록, 관문. fix 의 틀린 사본은 838곳 가운데 238곳까지 봤다.
4. 구역 마무리(작업 번호 · 어려운 말 · 사람 이름).

## 덩이마다 어디까지 왔나

### 덩이 drawing_agent 끝

- `area_gate.py drawing_agent --skip smoke`: 통과 11 · 실패 1. 실패는 `test_clean_area.py::test_our_new_code_is_clean` 하나로, 아직 손보지 않은 다른 도면 덩이 때문이다. 그 덩이들이 끝나면 풀린다.
- `compare_area.py drawing_agent . all`: 갈래 6 · 같음 3 · 다름 3 · 못 돎 0. 다름 셋(14 · 14 · 4)은 모두 새 화면의 HTML 이 옛것과 다르게 적힌 것이고, PC · 태블릿 · 휴대폰 화면 견주기 셋은 같다.
- `wrong_copies.py`: 틀리게 바꾼 277곳 가운데 275곳을 시험이 잡았다. 남은 둘은 바꿔도 결과가 같은 자리다(`routes/agent.py:74` 팀이 없는 사람의 기본 글자, `:78` 주소에서 온 번호는 비지 않음).
- 검토(Opus): 켜는 것을 막을 다름 없음. 시험의 빈틈 둘은 메웠다.
- 전체 smoke 는 도면 덩이를 모두 끝낸 뒤 한 번 더 돌린다.

### 덩이 drawing_workbench 끝

- 눌러 보는 장면 `behave/drawing_workbench.py`(보드 · 목록 · 요청 서랍 · 태블릿 · 휴대폰)와 화면 30장(PC · 태블릿 · 휴대폰 열 장씩)이 옛것과 같다. 화면에서 다른 것은 CSS 를 싣는 파일뿐이고, 요소의 모양 값은 모두 같다. API 답이 다른 줄은 모두 화면 HTML 이고, 그 HTML 은 `test_same_r3e_html.py` · `test_same_r3f_html.py` · `test_same_tablet_sheet.py` 가 일부러 바꾼 태그만 걷어 내고 한 글자씩 견준다.
- 견주다 고친 것 셋: ① 현황판에 다녀오면 단계 칸 여백이 줄던 것(옛 `!important` 일곱 개를 되살림) ② 작업실 주소를 바로 연 뒤 주문을 누르면 상세의 카드 오른쪽 여백이 8px 로 줄던 것(옛것은 20px). 바로 열 때만 싣는 `after-first-open.css` 를 두었다. 셸로 들어온 작업실에서는 옛것도 남지 않는다. ③ 목록 CSS 를 본문에 실어 셸이 한 번 더 받고 기다리던 것. 옛것처럼 바로 열 때는 문서 머리에, 셸로 올 때는 조각에 싣는다.
- `area_gate.py drawing_workbench`: 통과 9 · 실패 3. 작업실 몫으로 걸린 옛 시험 셋(옛 파일 이름을 찾던 것)은 고쳐서 두 갈래 모두 통과했다. 남은 실패는 아직 나누는 중인 마법사와 다른 덩이 때문이다: `in_step`(마법사 장부), `npm_test`(그리기 조각의 중간 모습 1개, 컴퓨터가 바빠 시간이 넘은 것 2개), `test_our_new_code_is_clean`. 구역 시험은 새 갈래 3099개, 옛 갈래 3102개가 통과했다.
- 먼저 받을 때 함께 받을 새 코드(모두 나누기와 견주기가 끝난 서버 파일이고, 안 끝난 화면 코드에는 기대지 않는다):
  - `drawing_base` 폴더 통째(서버 · 화면).
  - `drawing_as`: `queries/{__init__,order,records}` · `service/{__init__,drawing,drawing_drafts,drawing_notify,drawing_run,drawing_sent,drawing_sheets,drawing_steps,drawing_views}`
  - `drawing_fix`: `queries/{__init__,people,records,transfer}` · `service/{__init__,marks,progress,requests,transfer}`
  - `drawing_confirm`: `service/{__init__,customer_send,handover_view,revision_files,revision_source}`
  - `drawing_wizard`: `queries/{__init__,common}` · `service/{__init__,common,defaults,pending_versions}`
  - `drawing_handoff`: `service/{__init__,transfer_plan}`
- 미리 데울 템플릿은 따로 등록하지 않는다. 앱이 켠 구역의 `templates/<스위치>/` 를 저절로 미리 읽는다.

### 덩이 drawing_wizard (막바지: 관문과 기능 목록이 남음)

- 눌러 보는 장면은 예전 화면 · 새 화면 · AS 화면에서 그리기 · 장 넘기기 · 사람 · 저장 · 사진과 AI 판정 · 칸 정리까지 모두 옛것과 같다. AI 판정 장면이 다르게 나오던 것은 사진을 한꺼번에 올려 판정이 끝나는 차례만 갈린 도구 탓이었고, 한 장씩 차례로 올리게 하니 다름 0 이다.
- API 답은 모두 같다. 다른 줄은 화면 HTML 24개와 쿼리 수가 달라진 2개뿐이고 까닭을 안다. 화면 12장은 요소 다름 0. 두 갈래 시험은 1,788개씩 통과.
- 먼저 받을 때 함께 받을 새 코드(화면 코드는 `drawing_base` 와 셸에만 기댄다):
  - `drawing_base` 폴더 통째(서버 · 화면).
  - `drawing_as`: `queries/{__init__,order,records}` · `service/{__init__,drawing,drawing_drafts,drawing_notify,drawing_run,drawing_sheets,drawing_steps,drawing_views}`
  - `drawing_confirm`: `service/{__init__,remove_one}`
  - `drawing_fix`: `queries/{__init__,orders,records,transfer}` · `service/{__init__,factory_view,hotfix_factory,progress,sheet_factory,transfer}`
  - `drawing_handoff`: `queries/{__init__,draftsman,transfer}` · `service/{__init__,assignee_write,transfer,transfer_after,transfer_check,transfer_hotfix,transfer_job,transfer_marks,transfer_notice,transfer_plan}`
  - `drawing_pen`: `service/{__init__,final_pen_save}`

나머지 덩이는 아직이다. 켜는 차례는 `drawing_agent · drawing_pen · drawing_as · drawing_fix · drawing_wizard · drawing_handoff · drawing_confirm · drawing_workbench · drawing_detail` 이고, `drawing_base` 는 스위치가 없는 바탕이다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R19-a1 경계 | 됨 | 전체 총괄이 `tools/qa/areas.py` 를 고쳤다 |
| R19-c0 빈 틀 | 됨 | 파이썬 폴더 열 개와 스위치 아홉. 화면 틀은 화면 작업마다 넣는다 |
| R19-m0 파이썬 옮기기 | 됨 | 새 파일 145개. 주소 62개가 모두 새 함수와 이어졌다 |
| R19-n1 그림 판 서버 | 됨 | 저장 함수를 다섯으로 나눴다. 견주기 여섯 갈래 다름 0. 검토와 틀린 사본이 남았다 |
| R19-b1 · b2 · b3 바닥 서버 | 됨 | `drawing_base` |
| R19-g1 · g2 AI 도면팀원 | 됨 | 서버와 화면. 견주기와 검토 끝. 켜는 것을 막을 다름은 없었다. 틀린 사본도 끝 |
| R19-s1 AS 도면 서버 | 됨 | 견주기 여섯 갈래 다름 0. 틀린 사본 끝(남은 일곱은 바꿔도 결과가 같은 자리). 검토가 남았다 |
| R19-f1 도면 고치기 서버 | 됨 | 견주기 여섯 갈래 다름 0. 검토와 틀린 사본이 남았다 |
| R19-x1 · x3 · x4 바닥 화면 | 됨 | x3 는 표 둘(`R19-x3a` · `R19-x3b`)로 나눴다 |
| R19-x2 요청 서랍 화면 | 됨 | 아직 옛 템플릿이 옛 스크립트를 싣는다. 바꿀 자리는 아래에 적었다 |
| R19-w3 마법사 규칙 · 기억 · 양식 | 됨 | |
| R19-k1 · k2 수정 요청 · 고객 전송 · 제품 취소 | 됨 | 화면 견주기 · 틀린 사본 · 검토가 남았다 |
| R19-w1 · w2 마법사 저장 · 임시본 · 그림 · 문구 | 됨 | w2 의 틀린 사본 130곳 가운데 85곳이 남았다 |
| R19-h2 전달 취소 · 담당 지정 | 됨 | 견주는 시험까지 698개가 두 갈래에서 통과, 틀린 사본 931개를 돌려 남은 것은 바꿔도 결과가 같은 자리뿐 |
| R19-p1 준비물 | 됨 | 주문 43개. 새 주문은 맨 뒤에 넣는다 |
| R19-p2 시험 표 | 여섯 됨 | agent · pen · as · fix · confirm · handoff. wizard · workbench · detail 이 남았다 |
| R19-r2 작업실의 요청 서랍 · 읽기 모델 · 태블릿 창 | 됨 | 견주는 시험 703개와 옛 시험이 두 갈래 모두 통과. 틀린 사본에서 남은 자리는 바꿔도 결과가 같다 |
| R19-r3a 작업실 보드 스크립트 넷 | 됨 | 화면 시험 117개. 틀린 사본 74곳 가운데 73곳을 잡았고 하나는 바꿔도 같은 자리 |
| R19-d2a 확정 도면 펜 · 도면과 제품 잇기 화면 | 됨 | 화면 시험 120개. 틀린 사본에서 남은 넷은 눌러서는 닿지 못하는 자리 |
| R19-r3b 작업실 목록 스크립트 | 됨 | 작업실 화면 시험 211개. 틀린 사본 128곳에서 남은 것 없음. 목록을 열 때마다 스크립트가 하나씩 더 붙는 것까지 옛것과 같다 |
| R19-d2b 상세의 AS 카드 · 주문 변경 띠 · 미전달 파일 화면 | 됨 | 상세 화면 시험 239개. 틀린 사본 149곳 가운데 148곳을 잡았고 하나는 뜻이 같은 자리 |
| R19-h1 · r1 도면 전달 · 작업실 목록과 보드 서버 | 됨 | 두 갈래 2278개 통과 |
| R19-d1 상세 화면 서버 | 됨 | 두 갈래 232개와 목록 1913개 통과. 틀린 사본 840곳에서 남은 55곳은 바꿔도 결과가 같은 자리 |
| R19-r3c 작업실 태블릿 갤러리 | 됨 | 작업실 화면 시험 308개. 틀린 사본 146곳을 모두 잡았다. 진짜 크로미움에서 손가락 누르기도 견줬다 |
| R19-r3d 작업실 태블릿 넘겨 보기 | 됨 | 판정 · 넘기기 · 화면 갈아 끼우기를 옛것과 견줬다. 크로미움 손가락 누르기 같음. 틀린 사본 139곳에서 남은 일곱은 바꿔도 결과가 같은 자리 |
| R19-d2c 상세의 전달 고치기 · 전달 창 · 취소 알림 · 도면 고치기 | 됨 | 작업실과 상세 화면 시험 768개 통과 |
| R19-r3f 작업실 휴대폰 · 태블릿 템플릿 | 됨 | 담당 단추는 문서에서 한 번만 듣는다. 누르기 장면 `behave/drawing_workbench.py` 를 옛것끼리 돌려 모두 같음 |
| R19-r3e 작업실 PC 목록 · 날짜 판 템플릿과 CSS | 됨 | 화면 시험 399개, 서버 시험 1331개 통과 |
| R19-w5a 마법사 바닥(상태 · 타입 · 저장 모양 · 되돌리기) | 됨 | 옛 스크립트를 실제로 돌려 견주는 도우미 `tests/frontend/drawing_wizard/old-wizard.ts`. 틀린 사본에서 남은 넷은 바꿔도 결과가 같은 자리 |
| R19-w5b 마법사 양식과 그림 판 | 됨 | 틀린 사본 85곳 가운데 다섯이 남았고 넷은 바꿔도 결과가 같다 |
| R19-w9a 마법사 그림 종류(AI · 딱지 · 기억 · 짝 · 상태) | 됨 | 시험 57개. 진짜 브라우저의 AI 실행기는 화면이 생긴 뒤 본다 |
| R19-w9b 마법사 자동 배치 · 나누기 · 글자 크기 · 빈 장 | 됨 | 틀린 사본 77곳 가운데 남은 둘은 바꿔도 답이 같은 자리 |
| 나머지 | 아직 | w5~w11 · r3 의 나머지 · d2 · d3(화면), e1, z1~z4 |

## 정한 것과 까닭

- `owners.md` 를 따라 도면 한 장 주소(`erp_orders_blueprint.py` · `blueprint_projection.py`)는 `drawing_detail` 에, 여백 자르기(`image_margin_trim.py`)는 `drawing_wizard` 에 넣었다.
- 화면마다 값을 넣는 등록 둘(`drawing_final_pen_on` · `drawing_request_drawer_on`)과 수령 확인 명령 등록은 옮기지 않고 옛 등록을 쓴다. 두 번 등록하면 앱이 구역을 달지 못한다. **옛 코드를 지울 때 새 자리로 옮겨야 한다.**
- 주문을 쓰는 새 파일 가운데 옛 파일이 명단에 있는 것은 같은 갈래로 저장 길 명단에 올렸다. 옛 자리도 명단에 없던 다섯은 올리지 않고 `test_rev_99.py` 의 기준값을 바탕의 39에서 44로 올렸다. **합칠 때는 바탕의 수에 도면의 다섯을 더한다.**
- `tests/domains/test_new_areas.py` 의 고침은 상담 AI 가지(`clean/assistant`)의 것과 글자까지 같다. 요청 횟수 제한이 스위치를 감싼 주소가 있어서 필요하다.
- `as_drawing.py` 와 `final_drawing_gate.py` 의 `__all__` 에서 남의 이름 하나씩(`as_drawing_keys` · `DRAWING_통과 9 · 실패 3. 작업실 몫으로 걸린 옛 시험 셋(옛 파일 이름을 찾던 것)은 고쳐서 두 갈래 모두 통과했다. 남은 실패는 아직 나누는 중인 마법사와 다른 덩이 때문이다: `in_step`(마법사 장부), `npm_test`(그리기 조각의 중간 모습 1개, 컴퓨터가 바빠 시간이 넘은 것 2개), `test_our_new_code_is_clean`. 구역 시험은 새 갈래 3099개, 옛 갈래 3102개가 통과했다.D_COMMANDS`)을 뺐다. `same_code.py` 의 상수 '다름 2'가 이것이다. 새 코드는 그 이름을 주인 파일에서 바로 부른다.

- `templates/drawing/layout.html` 은 옮기지 않는다. 틀 구역이 옮길 것이다. 새 도면 템플릿은 이 파일을 물려받는다.
- 마법사 화면(`wizard.js`)은 가장 어려워 맨 나중에 한다. 작은 덩이부터 끝낸다.

## 갈림 줄을 넣은 곳

없고, 더 넣을 곳도 없다. 도면은 모두 주소(`NEW_VIEWS`)로 갈아 끼우고, 새 화면은 제 템플릿에서 새 묶음을 싣는다. 다른 구역이 부르는 옛 함수는 그대로 옛 코드로 돈다.

## 옛 코드를 지울 때 할 일

- 단계 쓰기 고리 `STAGE_WRITE_HOOKS` 는 생산 구역도 함께 쓰는 목록이라 새 코드가 옛 모듈의 것을 그대로 쓴다. 생산 구역과 함께 옮긴다.
- 밤 작업 `tools/cron/drawing_agent_note.py` 는 옛 `foms.services.drawing_agent_notes` 를 부른다. 스위치를 켜도 옛 코드로 돈다.

- `foms/services/drawing_agent_changes.json` 은 새 코드도 그 자리에서 읽는다. 옛 코드를 지울 때 새 폴더로 옮기고 길을 고친다.
- `tests/domains/test_production_back_sheet_no_tag_1202.py` 는 옛 자리를 글자로 바꿔 끼운다. `drawing_fix` 를 켤 때 함께 고친다.

- 조각 기억의 `_INDEX` · `DEFAULT_POLICY` 는 옛 `foms/services/drawing_wizard_part_memory.py` 에서 빌린다. 프로세스마다 한 벌만 있어야 해서다. 옛 코드를 지울 때 `_HumanIndex` 클래스째 `drawing_wizard/service/part_memory.py` 로 옮긴다.
- `tests/domains/test_drawing_wizard_v2_paper_ux.py` 는 옛 마법사 파일의 글자(`else "-"`)를 본다. 그 파일을 지울 때 함께 고친다.

## 화면을 켤 때 바꿀 자리

- 요청 서랍은 `templates/drawing/partials/workbench_dashboard_body.html` 과 `workbench_detail_body.html` 이 싣는다. 둘 다 `drawing_request_drawer_on` 이 켜졌을 때만이고, 이 조건을 그대로 지킨다.
- 내 할 일도 서랍을 쓴다. `templates/my_tasks/shell.html` 이 옛 서랍 CSS 를 싣고, `frontend/my_tasks/desk/` 가 `dwrd-` 클래스와 전역 `FOMSRequestDrawer` 의 `isOpen` · `close` 를 쓴다. 옛 파일을 지우기 전에 새 이름으로 돌려야 한다.
- 전역에서 뺀 이름(`esc` · `finished` · `dueLabel` · `byDue` · `visible` · `groups` · `counts` · `listHtml` · `boot`, `FOMSRequestDrawerAS`)은 옛 화면 시험만 쓴다.
- 작업실 보드: `templates/drawing/partials/workbench_board_b4.html` 56~59줄(스크립트 넷)을 `<script type="module" src="{{ asset_url('dist/drawing-workbench-board.js') }}"></script>` 한 줄로.
- 확정 도면 펜: `templates/drawing/partials/workbench_final_pen.html:58` 을 `dist/drawing-detail-final-pen.js`(`type="module"`)로 바꾸고 같은 파일 16~17줄의 `data-js-zoom` · `data-js-note` 를 지운다. `tests/support/drawing_pen_paths.py` 의 스크립트 셋도 이때 새 자리를 적는다.
- 도면과 제품 잇기: `workbench_detail_body.html:1979` 를 `dist/drawing-detail-item-link.js`(`type="module"`)로. 같은 템플릿의 인라인 코드가 `window.FomsItemLink` 를 부르므로 그 이름은 남겨 두었다.
- 작업실 목록: `templates/drawing/partials/workbench_dashboard_body.html:483` 을 `<script src="{{ asset_url('dist/drawing-workbench-dashboard.js') }}" defer></script>` 로. `data-foms-run-once` 는 붙이지 않고, 옛 태그는 남기지 않는다(남아 있으면 새것이 쉰다).
- 상세의 AS 카드 등(모두 `type="module"`): `workbench_detail_body.html` 3544줄 → `dist/drawing-detail-order-change.js`, 3552줄 → `drawing-detail-stray-files.js`, 3554줄 → `drawing-detail-as.js`, `workbench_as_card.html:79` → `drawing-detail-as-files.js`. 도면방 보내기(3553줄)도 함께 바꾼다.
- 상세의 공장 요청 · 재시공 · 장 공장(모두 `type="module"`): `workbench_fix_requests.html:50` → `drawing-detail-factory-request.js`, `workbench_remake_card.html:47` → `drawing-detail-remake.js`, `workbench_detail_body.html:3556` → `drawing-base-sheet-factory.js`, `:3557` → `drawing-detail-sheet-factory.js`. 옛 이름을 찾는 시험: `test_drawing_sheet_factory_screens.py:156,350` · `test_drawing_fix_reject_api.py:282` · `test_remake_drawing_screen.py:122`.
- 태블릿 갤러리: `templates/drawing/partials/tablet_gallery_body.html:181` → `dist/drawing-workbench-tablet-gallery.js`(module), `:180` → `dist/drawing-base-fix-send.js`. 태그 차례는 그대로. 이때 `tests/domains/test_tablet_drawing_workshop_contract.py:124-128` 도 새 자리를 보게 한다.
- 상세의 전달 고치기 · 도면 고치기 · 취소 알림 스크립트는 문서마다 한 번(`shared`), 전달 창 스크립트는 화면을 갈아 끼울 때마다(`screens`) 돈다.

## 화면을 갈아 끼울 때 값과 창이 남는지 본 것

찾는 법: `window.__…_BOUND` 와 `data-foms-run-once`. 도면 템플릿에는 `data-foms-run-once` 가 없고, 한 번만 묶는 옛 스크립트는 28개다.

- 고객 보내기 · 고객 확인 · 확정 범위 · 수정 요청 고치기 · 긴급 호출 · 제품 취소 · 한 장 빼기: 봤고 같다. 새 묶음도 문서마다 한 번만 도는 `shared` 라 값이 첫 실행부터 이어진다.
- 한 장 빼기 창과 고객 보내기 알림은 `body` 에 붙어 남는다. 듣기가 문서와 창 자신에 있어 화면을 옮긴 뒤에도 눌린다. 봤고 같다.
- 요청 서랍: 봤고 같다. 화면마다 다시 도는 묶음이지만 듣기는 한 번만 묶고 첫 실행의 값을 쓰며, 전역은 빈 새것으로 바뀐다. 옛것도 그렇다. 시험은 `request-drawer-live.test.ts` 의 '스크립트가 다시 돌면'이다.
- 공장 고르기 · 도면 장의 공장 옮기기 · 바꿀 도면 고르기 · 고쳐 보내기 · 도면방 보내기: 봤고 같다. 문서마다 한 번만 도는 `shared` 다.
- AI 도면팀원 노트: 봤고 같다. 모듈에 두는 값이 없고 듣기는 화면 뿌리에만 있다.
- 아직 옮기지 않은 것 16개(마법사 셋, 상세 카드 열, 작업실 목록 셋): 옮기는 작업에서 옛것과 견준다. `body` 에 창을 붙이는 것은 `workbench-drawing-fix.js` · `workbench-factory-request.js` · `tablet-drawing-gallery.js` · `review-card.js` · `wizard-as.js` 다.

## 구역을 마무리할 때 할 일

- 새 코드 설명글의 옛 작업 번호를 지우고, 영어 설명글과 '정본 · 등재 · 물질화 · SSOT' 같은 말을 쉬운 말로 고친다.
- 코드 · 시험 · 준비물 · 설명글의 사람 이름을 지어낸 이름으로 바꾼다.
- 프로그램 자체를 돌보는 화면은 `operator_required` 로 막는다. 도면에는 아직 해당하는 화면이 보이지 않는다.

## 옛 코드에서 본 것(고치지 않음)

- AI 도면팀원 노트가 주소로 받는 시각에 `+09:00` 이 붙어 있으면 떼기만 해서 아홉 시간 어긋난다. 인터넷이 끊긴 채 답하면 영어 글 'Failed to fetch' 가 그대로 뜬다.
- 작업실 조각이 다시 들어오면 요청 서랍의 목록을 새로 받을 때까지 [확인]이 듣지 않는다. 실시간 신호로 목록을 받는 동안 서랍이 닫혀 보일 수 있다.
- AI 도면팀원 노트에 두 사람이 한꺼번에 답하면 나중 것이 앞의 답을 덮을 수 있다. 읽고 저장하는 사이에 잠금이 없다.
- 공장 지정과 AS 도면 명령은 `If-Match` 머리글에 `²` 같은 위첨자 숫자가 오면 500을 낸다.
- 마법사에서 AS 도면을 보낸 요청이 같은 열쇠로 다시 오면 답에 "AS 도면 0장을 보냈어요"라고 적힌다. 두 번 보내지는 않는다.
- 도면을 모두 바꿔 보내다 막히면 안내 글 뒤에 빈칸이 하나 붙는다. 보내는 중에 인터넷이 끊기면 안내가 뜨지 않고, 되묻는 창을 닫아도 안내 없이 끝난다.

- `foms.api.drawing.as_drawing` 만 먼저 불러오면 `foms.services.channel_send` 와 서로 물고 돌아 넘어진다. 앱으로 띄우면 괜찮다. 옮긴 새 파일 셋도 똑같다.
- 수정 요청 주소는 DB 를 열기 전에 오류가 나면 되돌릴 `db` 가 없어 다른 오류로 넘어진다. 새 코드도 답이 같게 두었다.

- 수령 확인: 지운 주문도 200 이다. 판 번호를 보지 않는다. 같은 열쇠로 다시 보내면 400 이다. `drawing_confirmed_at` 만 서버의 현지 시각으로 적는다.
- 본문이 목록 · 글자 · 숫자면 500 이 나는 곳: 수령 확인, 제품 취소 · 한 장 빼기, 마법사 문구 저장과 실측 사진 가져오기, 임시본. 주문 문서가 글자면 마법사 읽기 · 저장도 500 이다.
- 마법사 시트 그림은 저장에 실패해도 올린 그림이 저장소에 남는다.
- 수정 요청은 빈 글도 받는다. 고객 전송은 `final_upload` 를 셈에서 빼지 않는다.
- 제품 취소 · 한 장 빼기: 커밋 뒤 신호가 넘어지면 저장됐는데 500 이다. 지운 주문도 200 이다. 같은 열쇠로 다시 보내면 채널톡 보내기를 빈 글로 다시 부른다(실제로 나가는지는 보지 못했다).
- 전달 취소와 담당 지정은 지운 주문인지 보지 않는다. 취소 뒤 전달됨 · 확정으로 돌아가도 답은 '작업중 상태' 라고 한다. 전달 이력이 None 이면 취소가 500 이다. 담당 지정은 주문을 잠그지 않고 판 번호도 올리지 않으며, 한 건 지정은 실패해도 되돌리지 않는다.

- 담당 지정은 주문을 잠그지 않아 두 사람이 한꺼번에 저장하면 서로 덮을 수 있다. 전달 취소는 `drawing_transfer_history` 가 null 이면 500 이고, 저장한 뒤의 신호가 넘어지면 저장됐는데도 500 이다.
- 담당 지정에 숫자가 아닌 글자를 보내면 Postgres 에서는 500 이 난다.
- 도면 전달은 `If-Match` 와 `Idempotency-Key` 를 보지 않아 같은 요청을 두 번 보내면 두 번 전달된다. AS 로 보내는 길만 본다.
- 주문 문서의 `drawing_wizard` 가 글자로 깨져 있으면 작업실 목록의 줄을 만들다 넘어진다. 주문 하나 때문에 목록 전체가 안 열릴 수 있다(함수에서만 확인).
- 주문 문서가 묶음이 아니라 글자로 저장돼 있으면 태블릿 도면 창이 500 을 낸다.
- 작업실 보드에서 다음 주 토 · 일에 놓인 주문은 '주말' 칸과 '다음 주 뒤' 칸에서 두 번 센다.
- 작업실 보드의 '저장해 둔 검색어로 바로 찾기'는 돌지 않는다. 검색어를 저장하지 않고, 판이 켜질 때 찾는 칸을 비운다.
- 확정 도면 펜 화면을 연 채 다른 화면으로 갔다가 돌아오면 [펜으로 확인하고 저장]이 열리지 않는다.
- 펜 스크립트를 하나라도 받지 못하면 화면을 새로 읽을 때까지 다시 눌러도 계속 실패한다.
- 펜을 저장하는 사이 다른 화면으로 가면, 답이 왔을 때 보고 있던 화면이 새로 읽힌다(남은 장이 없을 때).
- 생산 화면을 먼저 본 탭에서는 도면 펜의 확대가 켜지지 않는다(`FomsPartsZoom` 이름이 겹친다).
- 펜 저장이 거절된 까닭을 서버가 묶음(`{code, message}`)으로 보내면 그 글 대신 공용 실패 글만 보인다.
- **작업실 목록에서 담당을 저장하면 다른 주문의 담당까지 바뀔 수 있다.** 1번 주문의 담당 창을 열었다 닫고, 다른 화면에 갔다가 새로 고치지 않고 목록으로 돌아와 2번 주문의 담당을 저장하면 같은 담당이 1번 주문에도 저장된다. 목록을 다시 열 때마다 `workbench-dashboard.js` 가 한 번 더 돌고, 먼저 돌던 것도 제가 기억하던 주문 번호로 저장 단추에 붙기 때문이다. 코드로 보고 크로미움에서 요청 두 개가 나가는 것까지 확인했다. 새 코드도 아직 똑같다.
- 작업실 목록을 새로 고치지 않고 여러 번 열면 일괄 지정의 묻는 창과 요청도 연 횟수만큼 나온다.
- 담당 지정이 끝나기 전에 다른 화면으로 가면 저장됐다는 알림 뒤에 '저장 중 오류가 발생했습니다.'가 또 뜬다. 그 사이 목록으로 돌아오면 아무 알림도 없다.
- 담당 저장을 두 번 누르면 요청도 두 번 나간다. 일괄 저장이 까닭 없이 거절되면 '오류: undefined'가 뜬다.
- 도면팀이 비었다는 답을 한 번 받으면 목록을 새로 열 때까지 사람을 다시 받지 않는다.
- AS 도면을 시작하는 사이 다른 화면으로 옮기면 접수는 됐는데 고른 사진과 채널톡 접수가 안내 없이 빠진다. 다른 주문의 작업실로 옮기면 남은 사진과 채널톡 접수가 그 주문 번호로 나갈 수 있다(코드로만 봤다).
- AS 도면 파일을 빼는 사이 다른 화면에 갔다 오면 새로 고칠 때까지 [빼기]와 [도면 파일 올리기]가 눌리지 않는다.
- AS 카드의 단추는 저장이 끝나면 이미 옮겨 간 다른 화면까지 새로 읽는다([AS 도면 보내기]만 빼고).
- 미전달 파일 지우기와 주문 변경 확인은 서버가 까닭을 `error` 칸에만 적으면 보여 주지 않는다. 주문 변경 확인은 인터넷이 끊기면 영어 글이 그대로 뜬다.
- 주문 문서의 꼴이 깨져 있으면 상세 화면이 500 을 낸다(`parties` · `assignments` 나 `target_drawing_number` 가 글자일 때, `by_user_id` 가 `²` 같은 위첨자 숫자일 때).
- 그림 판 저장에 큰 글을 양식 칸으로 보내면 413 대신 500 이 난다.
- 태블릿 갤러리: 생산으로 넘어간 주문의 [시트 전달]을 두 번 누르면 두 번 묻고 두 번 보낸다. 길게 누르는 사이 태블릿을 세로로 돌려도 고르기가 켜진다. 전달 답이 오기 전에 다른 화면으로 가면 그 화면이 새로 읽혀 적던 글이 사라질 수 있다.
- 마법사 새 종이: 자재표 · 특이 사항을 고치고 0.45초 안에 다른 시트로 옮기면, 고친 시트가 아니라 새로 연 시트가 다시 배치된다.
- 마법사: 자동 저장이 멈춘 뒤 [일괄 저장]이 성공해도 자동 저장이 다시 켜지지 않는다. [저장]만 다시 켠다.
- 마법사: [일괄 저장]은 이름표를 그림 종류 기억에 맞추지 않는다. [저장]은 맞춘다.
- 마법사: 폴더를 쓰지 않는 일괄 내려받기는 실패한 시트의 이름을 알리지 않고 개수만 보인다.
- 마법사 [저장] 창의 바뀐 도면 미리 보기는 늦게 온 앞 답이 새 답을 덮을 수 있다. 발송 없이 저장만 할 때 저장이 예외로 끝나면 아무 말이 없다.
- 마법사: 시트가 없을 때 `recordUndo()` 가 넘어진다. 양식 템플릿에 없는 `data-dws-check` 칸을 찾는 코드가 남아 있다.
- 작업실을 바로 열었을 때와 셸로 들어왔을 때, 이어서 연 상세 화면의 카드 오른쪽 여백이 다르다(20px · 8px). 작업실의 넓은 CSS 규칙이 문서에 남기 때문이다. 새 코드도 똑같다.
- 마법사 자재 셈: 무몰딩 문 높이의 '천장까지(천장 − 45)'는 고정된 글이라 규칙에서 45 를 바꿔도 45 로 보인다.
- 마법사 자재 셈: 저장은 EP 4장 · 서랍 6단 · 문 4짝 · 옷봉 3개까지 받지만 고르는 칸은 2 · 4 · 2 · 2 까지라, 더 큰 값이면 칸이 비어 보인다.
- 마법사: 문구(프리셋)를 받거나 저장할 때 인터넷이 끊기면 화면에 아무 알림이 없다.
- 마법사: 실측 사진을 끌어 놓다가 실패한 뒤 [다시 시도]를 누르면 놓은 자리가 아니라 도면 가운데에 들어간다.
- 마법사: 브라우저에 남긴 백업의 시트 목록에 빈 값이 섞여 있으면 [되살리기]가 넘어진다. 되살릴 때 그 사이 다른 사람이 저장했는지 묻지 않는다(백업에 적은 때를 쓰지 않는다).
- 마법사: '저장된 도면 N' 의 N 은 그리지 않는 항목까지 센다.
- 상세: 생산 · 시공 단계의 전달 창에서 보낼 시트 체크를 한 번이라도 바꾸면, 2공장 시트까지 1공장으로 세어 '보낼 도면 …' 줄이 사라진다.
- 상세: 재시공 저장에 실패한 뒤 다시 누르면 답이 올 때까지 앞의 빨간 글이 남는다. 공장 요청 · 재시공을 저장하는 사이 다른 화면으로 옮겨도, 저장이 끝나면 옮겨 간 화면이 새로 읽히거나 앞 주문의 마법사로 넘어간다.
- **상세: 전달 대기 도면의 빨간 X 는 탭에서 처음 연 주문의 번호로 지우기를 보낸다.** 다른 주문으로 옮겨 가서 눌러도 그렇다. 새 코드도 같다. 옛것은 `workbench_detail_body.html` 의 `__DW_PENDING_DEL_BOUND`, 새것은 `frontend/drawing_detail/screen/` 의 같은 표시를 쓰는 곳이다.
- 상세: 수정 요청 창의 큰 그림 누르기는 탭에서 처음 연 상세의 것이 계속 듣는다. 값 복사 듣기는 상세를 열 때마다 쌓여 복사와 안내가 되풀이된다.
- 상세: 참고 파일을 올리지 못해도 알리지 않고 그 파일만 뺀 채 수정 요청이 나간다. 올리기 줄 세우는 스크립트가 없으면 파일을 하나도 올리지 않고 그대로 보낸다.
- 상세: 전달 올리기가 실패하면 진행 막대가 남고, 연결이 끊기면 영어 글이 뜬다. 미리보기 그림의 주소를 놓아주지 않는다.
- 상세: 확인 창이 떠 있는 동안 [전달하기]를 또 누를 수 있고, [수정 요청]은 두 번 누르면 두 번 나간다. 담당자를 저장하는 사이 화면을 옮기면 저장됐는데도 오류 안내가 뜬다.
- 마법사: Ctrl+S · Z · Y 는 글자만 보고 자판 자리를 보지 않아, 브라우저가 한글 글자로 알려 주면 먹지 않는다.
- 상세: 손님 칸(`parties`)이 비어 있는(null) 주문은 옛 화면도 새 화면도 500 이다. 본문 끝에 짝이 없는 `</div></div>` 가 있다. 둘 다 그대로 두었다.
- 마법사: 저장 직후 시트를 그림으로 옮길 때, 치운 대기함 그림을 다시 달라고 해 404 가 가끔 난다. 여러 장을 한꺼번에 올리면 고른 차례가 아니라 먼저 온 답의 차례로 겹쳐 놓인다.
- 마법사 자재 셈: 저장본의 계산 입력에 `sr_l` · `sr_r` 이 없으면 '나눠 넣기'가 나오지 않는다(그런 저장본이 실제로 있는지는 보지 못했다).

## 전체 총괄에게 부탁

- 스테이징과 미리 합쳐 본 가드 네 가지(12-27)를 고쳤다. 화면을 열 때마다 쌓이는 듣기는 줄마다 까닭을 적었다. 두 줄(`screen/copy-value.ts` · `list/dashboard-main.ts` 의 화면 바뀜 듣기)은 옛 화면에서도 정말로 쌓여, 옛것과 같게 두려고 떼지 않았다. `shell_to_order` 는 작업실 표에 넣었다. 다른 구역이 만든 전역 이름은 모두 그 파일 안의 `page` 로 읽는다.
- 다른 구역 검토에서 나온 셋(12-27)도 봤다. ① 부트스트랩 창과 알림은 옛 코드도 누를 때 만들고 새 코드도 같은 때 만든다(봤고 같다). 저장하는 중에 떠나는 장면은 작업실 `list_leave_while_saving` · 마법사 `leave_while_saving` 으로 더했고 둘 다 옛것과 같다(다름 0). 상세는 쓰는 중이다. ② 팀 메뉴 설정을 30초마다 다시 읽는 것은 화면을 여는 도면 시험 폴더에서 멈췄다(`tests/support/menu_clock.py`). ③ 이름이 긴 시험에는 짧은 이름을 붙였다(`tests/support/short_ids.py`).

- **지금 운영에도 있는 결함이다.** 작업실 목록에서 담당을 저장할 때 앞서 창을 열어 본 다른 주문의 담당까지 바뀔 수 있다(위 '옛 코드에서 본 것' 끝의 굵은 줄). 전체 총괄이 코드에서 확인했고, 옛 코드를 고칠지 사장님께 여쭙는 중이다. 답이 올 때까지 새 코드도 옛것과 같게 둔다.
  - 고칠 자리(스크립트가 문서마다 한 번만 듣게 하는 곳): 옛 코드는 `static/js/drawing/workbench-dashboard.js` 의 시작 줄, 새 코드는 `frontend/drawing_workbench/list/dashboard-main.ts` 의 시작 줄과 `frontend/drawing_workbench/list/press.ts` 의 문서 듣기.
- 스타일은 옛 화면이 싣던 자리에 싣는다(전체 총괄이 정함, 셸은 고치지 않는다). 옛 화면이 머리에서 싣던 것은 바로 열 때 머리에, 셸로 열 때 조각 맨 위에 싣고, 본문에서 싣던 것은 본문에 둔다. 작업실은 이미 그렇게 되어 있다. 마법사와 상세도 이대로 한다.

- 전체 총괄이 알려 준 두 가지를 이미 옮긴 덩이에서 봤고 같다: 문서에 건 듣기를 화면을 떠날 때 떼는 곳은 없다(옛것처럼 그대로 둔다). 정상 거절은 `return` 으로 답해 넓은 `except` 의 고장 기록으로 가지 않는다. 마법사는 다 나눈 뒤 한 번 더 본다.

## 새 코드가 옛 코드와 일부러 다른 것

- 마법사: 그리는 도구(Konva)를 못 받은 화면에서는 열릴 일이 없는 저장 창 · 자르기 창에 듣기를 걸지 않는다. 옛 인터넷 익스플로러용 붙여넣기 줄은 뺐다.
- 상세의 본문 스크립트는 `defer` 로 실려, 실리기 전에 누른 것은 듣지 않는다. 담당자 창이 이미 닫혔을 때 개발자 도구에 찍히는 글이 다르다. 화면 글은 같다.
- 상세의 공장 요청 · 재시공 · 장 공장이 거절된 까닭을 서버가 묶음으로 보내면 `[object Object]` 대신 그 글을 보인다. 공장 요청을 보내다 인터넷이 끊겼을 때 개발자 도구에 남기던 한 줄은 없앴다. 화면 글은 같다.
- 마법사 자재 규칙 저장이 거절되고 까닭이 `{message}` 꼴로 오면, 옛것은 "[object Object]" 를 보이고 새것은 그 글을 보인다. 글로 오면 같다.
- 예외를 삼키던 여섯 곳에 기록 한 줄을 더했다(주고받기 다섯 · 그림 판 하나). 기록 없는 예외를 더 늘리지 못하게 막는 시험 때문이다. 답과 저장은 그대로다.

- 설정 줄이 아직 없을 때 두 사람이 똑같은 순간에 처음 저장하면, 옛 코드는 500이 날 수 있고 새 코드는 '그 사이 바뀌었다'(409)고 답한다. 양식 묶음 · 자재표 규칙 · 노트가 그렇다. 코드를 읽어 판단한 것이고, 두 사람이 겹치는 일은 만들어 보지 않았다.
- 노트에 동시에 답했을 때 설정 줄의 판 번호가 옛 코드는 4, 새 코드는 5가 된다. 그 번호를 읽는 곳은 없다.
- 펜 저장과 제품 잇기의 요청에 공용 `send` 가 `Idempotency-Key` 머리글을 더 붙인다. 이 주소의 서버는 읽지 않는다.
- 담당 지정이 거절된 까닭을 서버가 묶음(`{code, message}`)으로 보내면 옛 화면은 `[object Object]` 를, 새 화면은 그 안의 글을 보여 준다. 지금 두 저장 주소는 늘 글로 답한다.
- AS 카드도 서버의 까닭이 묶음으로 오면 `[object Object]` 대신 그 안의 글을 보여 준다.

- 태블릿 갤러리: 서버가 까닭을 `{code, message}` 묶음으로 주면 옛것은 `[object Object]` 를 보였고 새것은 그 글을 보인다.
- 마법사에서 전달 · 자르기 올리기가 막힌 까닭이 `{code, message}` 묶음으로 오면, 옛것은 "[object Object]" 를 보였고 새것은 그 안의 글을 보인다(까닭 글은 `reasonText` 로 읽는 저장소 규칙).
- 도면 전달에서 파일 올리기가 넘어지면 새 코드는 서버 기록에 한 줄을 더 남긴다. 화면과 답은 같다.

## 확인 결과

- 도면 시험 표에 든 `tests/postgres` 시험 63개: 옛 갈래와 도면 스위치 아홉을 모두 켠 새 갈래에서 모두 통과. 마법사 셋은 바꿔 끼우는 자리가 옛 모듈로 남아 있어 새 갈래에서 빨갰고, 자리표(`drawing_wizard_paths.py`)로 맞췄다. **시험용 Postgres(5439)가 꺼져 있으면 이 시험들은 ERROR 로 나온다.** 관문을 돌리기 전에 켜져 있는지 본다.
- 덩이 관문(`clean_area` · `same_code` · `same_script` · `area_tests`, 화면은 아직): as · fix · confirm · handoff · workbench 는 두 갈래 시험이 모두 통과했다(as 는 그대로, fix 는 옮기던 스크립트의 설명글 한 줄을 고친 뒤, confirm · handoff · workbench 는 시험용 Postgres 를 켜고 `tests/postgres` 를 다시 돌린 뒤). pen 은 발맞춤 장부만 남았다.

- `drawing_wizard` API 견주기: 113줄의 답이 SQLite 와 Postgres 에서 모두 같다. SQL 횟수만 문구 양식 · 자재 규칙을 저장할 때 늘었다(SQLite 2번, Postgres 2~6번). 바탕의 설정 문이 잠그고 쓰기를 따로 해서 생기며, 상담 AI · 협력사 구역과 같은 까닭이다.
- `drawing_wizard` 를 통째로 옮긴 뒤 다시 견줌: API 113줄 가운데 다른 것은 화면 HTML 24줄(일부러 바꾼 태그. `test_same_w11_html.py` 가 한 글자씩 견준다)과 위의 SQL 횟수 2줄뿐. 화면 12장(PC · 태블릿 여섯 장씩)은 요소의 모양이 모두 같고, 다른 것은 묶어 적은 CSS 규칙의 글자뿐이다.
- `drawing_detail` API 견주기(아직 나누기 전 코드): 143줄의 답이 두 DB 에서 모두 같다.

- 전달(h1)과 작업실 목록(r1)을 합친 코드: 바뀐 시험 파일 34개가 옛 갈래와 새 갈래에서 2,278개씩 모두 통과했다. `clean_area.py` 는 `drawing_handoff` · `drawing_workbench` 모두 지킴.
- 마법사 그림 · 문구 틀린 사본: 놓친 네 자리(저장된 자리 값이 글자가 아닐 때, 사진 이름, 투명도와 모서리 색의 경계)를 시험으로 메웠다. 나머지는 바꿔도 결과가 같은 자리다.
- `drawing_handoff` 다시 견주기(전달까지 나눈 코드): SQLite 115줄 · 막은 때 12줄 · PC · 태블릿 · 휴대폰 화면이 모두 같다. Postgres 갈래의 다름은 담당자와 주문이 나오는 차례뿐이다. 옛 질의가 차례를 정하지 않아 옛것끼리 견줘도 같은 자리가 다르다.
- 작업실 목록 · 보드(r1): 구역 시험 1,215개, 옛 시험 1,516개가 두 갈래에서 통과했고, 주소 171줄의 답이 같다. 틀린 사본 846곳에서 남은 것은 결과가 같은 자리다. 재시공 주문은 견줄 자료에 없어 `test_same_board.py` 로만 견줬다.
- 도면 전달(h1): 430줄 함수를 나눴다. `drawing_handoff` 시험 목록 995개가 옛것 · 새것(Postgres 24개는 따로)에서 통과했고, 틀린 사본 1,388곳에서 남은 것은 결과가 같은 자리다.
- `drawing_confirm` 화면 견주기: PC 21 · 태블릿 21 · 휴대폰 10 장면이 모두 같다.
- `drawing_confirm` API 견주기: 101줄이 SQLite 에서 모두 같고 막은 때 16줄도 같다. Postgres 에서 다른 둘은 생산 첫 화면의 같은 시공일 카드 차례이고, 옛것끼리 견줘도 똑같이 다르다.
- `drawing_handoff` 견주기: 갈래 6 · 같음 6(Postgres 갈래에 있던 한 줄은 바란 번호가 틀린 줄이라 표에서 뺐다). 전달을 나눈 뒤 한 번 더 돌린다.
- `drawing_workbench` API 견주기(요청 서랍까지 나눈 코드): 167줄을 SQLite 와 Postgres 에서 견줘 답이 다른 곳이 없다. 날짜 판이 준비물에서 꺼져 있던 것을 켰다. 화면 갈래는 작업실을 다 나눈 뒤 돌린다.
- `drawing_pen` 틀린 사본: 남은 자리는 바꿔도 결과가 같은 자리다. 읽을 때 행을 잠그지 않는 것(`lock=False`)은 SQLite 에서 드러나지 않는다.
- 서버가 준 까닭이 글이 아니라 묶음으로 올 때 `[object Object]` 가 보이던 자리를 `reasonText` 로 감쌌다(고객에게 보내기 · 요청 서랍 · 제품 취소 · 공장 옮기기 · 고쳐 보내기). 옛것과 일부러 다르게 둔 한 가지다.

- `drawing_confirm` 화면 견주기: 갈래 3 · 같음 3. API 는 앞서 본 두 줄(시공일이 같은 카드의 차례)만 남았다.
- `drawing_handoff` API 견주기(전달을 나누기 전 코드): 116줄 모두 같다. 한 줄은 바란 번호가 틀려 표에서 뺐다.
- `drawing_pen` 틀린 사본: 놓친 168곳을 새 시험으로 다시 돌려 52곳이 남았고, 장면 열둘을 더 넣어 그 52곳을 다시 돌리는 중이다.

- `same_code.py R19-m0.json`: 옛 함수 · 클래스 999개 가운데 같음 718 · 주석만 다름 173 · 표대로만 다름 42 · 부르는 것이 다름 53 · 다름 13. 상수 573개 가운데 같음 522 · 주석만 다름 48 · 다름 2 · 없어짐 1(`STAGE_WRITE_HOOKS`, 위에 적었다)
  - '부르는 것이 다름'의 뿌리는 `logger` 하나다. 바뀌는 것은 기록에 찍히는 모듈 이름뿐이다.
  - '다름' 13은 함수 안의 import 를 파일 위로 올린 것, 위에 적은 기록 한 줄, 환경 값을 `env_text` 로 읽게 한 것 하나, 나눈 저장 함수 하나다.
- `in_step.py`: 옛 코드와 새 코드가 맞습니다
- `clean_area.py` 에 걸린 줄: base 0 · agent 0 · pen 0 · as 0 · fix 0. 나머지는 손보는 작업에서 없앤다
- `drawing_agent` 견주기: API 세 갈래에서 다른 것은 화면 HTML 뿐이고, 화면 세 갈래(PC · 태블릿 · 휴대폰)는 모두 같다
- `drawing_pen` · `drawing_as` · `drawing_fix` 견주기: 셋 다 여섯 갈래(API · Postgres API · 막힌 주소 · PC · 태블릿 · 휴대폰)에서 다른 것 0, 못 돈 것 0. 알림 줄 코드를 `queries` 로 내린 뒤에는 as · fix 를 한 번 더 견준다
- `ruff check .`: All checks passed / `import app`: APP_OK
- `smoke_select.py --run`: 14 failed, 14058 passed, 146 skipped. 실패를 하나씩 살폈다.
  - 바탕에서도 똑같이 나는 것 5: `test_settlement_channel_export_scope.py::test_stopping_partway_closes_the_database_cursor`, `test_mockup_compare_fill.py::test_outside_lets_only_look_files_through` 넷
  - 고쳐서 이제 지나가는 것 4: 알림 종류 명단, AS 기록 명단, 기록 없는 예외, 도면 알림 규칙의 자리. 앞의 둘과 마지막은 명단에 새 자리 한 줄씩을 더했다
  - 다시 돌리니 지나가는 것 2: `test_new_areas.py` · `test_drawing_workbench_production_tab.py`
  - 아직 빨간 것 3: 깨끗한 코드 기준, 100줄 넘는 함수 14개, 500줄 넘는 파일 4개. 손보는 작업(h1 · h2 · k1 · w1 · w2 · b3 · r1 · d1)에서 나누면 없어진다. 기준선은 올리지 않는다
