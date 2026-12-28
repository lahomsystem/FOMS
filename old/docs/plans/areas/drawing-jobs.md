# 도면 구역 — 서브에이전트마다 준 작업 글

공통 지시는 `drawing-worker-notes.md` 끝에 있다. 끝난 작업의 글은 지운다.

## 일: 기능 목록에 남은 빈칸 109줄 채우기 (찾기만 한다, 코드는 고치지 않는다)

- 목록은 `/tmp/blank.txt`. 한 줄은 탭으로 나눈 `줄 번호 · 갈래 · 이름 · 옛 위치 · 새 위치 · 확인`. 온전한 줄은 `/home/user/FOMS/docs/plans/areas/drawing.md` 의 그 줄 번호에 있다(`sed -n '715p'`). 이 파일은 고치지 않는다.
- 줄마다 옛 위치를 열어 무엇인지 보고, 같은 일을 하는 새 자리를 `frontend/drawing_*/` · `templates/drawing_*/` · `foms/areas/drawing_*/` 에서 찾는다. 옛 → 새 표 `tools/qa/moves/drawing/*.json` 에 옛 파일 이름으로 먼저 찾으면 빠르다.
- 이미 채워진 새 위치는 맞는지 한 번 보고 그대로 둔다. 틀렸으면 고쳐 적고 메모에 남긴다.
- 확인 칸에는 그 요소 · 움직임을 정말로 만들거나 누르는 시험을 적는다. 꼴은 `시험 tests/frontend/drawing_wizard/bom-panel.test.ts`. 시험을 열어 그 자리를 지나가는 단언이 있는지 보고 적는다. 이름만 비슷한 시험을 적지 않는다. 견주기 장면(`tools/qa/behave/drawing_*.py`)이 누르면 `눌러 봄 drawing_detail behave-<장면>` 꼴로, 템플릿 요소가 `test_same_detail_html` 처럼 HTML 을 통째로 견주는 시험으로 나오면 그 시험 파일을 적는다(그 요소가 나오는 준비 주문이 그 시험에 있는지 본다).
- 확인할 시험이 정말 없으면 지어내지 말고 확인 칸에 `없음` 이라고 적는다. 총괄이 시험을 더한다.
- 넘기는 꼴:
  - 주석 글에서 잘못 뽑힌 줄(`<dialog> class= (맨 위 층)…` 따위, 옛 위치의 그 줄이 주석이면): 새 위치 `뺌: 주석에서 뽑힌 글`, 확인 `볼 것 없음`.
  - 옛 코드가 이 구역 것이 아니라 새로 옮기지 않은 것(뒤에서 도는 일 가운데 네이버 · HEIC · 생산 자동 넘김 같은 것, 출고 화면이 넘기는 값, 갤러리 템플릿이 고객 공유 · 협력사에서 쓰는 몫): `뺌: 이 구역의 몫이 아님(<어느> 구역으로 넘긴다)`, 확인 `옛 자리 그대로`. 새 코드가 있는지 먼저 찾아보고 정한다.
- 결과는 `/tmp/blank-done.tsv` 에 `줄 번호<탭>이름<탭>새 위치<탭>확인` 으로 적는다. 20줄 할 때마다 저장한다. 새 위치는 `파일 (그 파일에 있는 이름)` 꼴이고, 파일이 있는지와 이름이 그 파일에 있는지 끝에 스크립트로 한 번 확인한다. 이름에 `|` 를 쓰지 않는다.
- 끝나면 채운 수 · `없음` 줄 번호 · 헷갈린 줄만 짧게 보고한다.

## 일꾼 메모 d2d

코드 세 벌과 entries.json 씀. 남은 것: 시험 · 표 · by_hand · 틀린 사본
시험 77개 통과. 남은 것: 표 · by_hand · 틀린 사본 · build · 전체 상세 시험
표와 by_hand 씀. 틀린 사본 목록 /tmp/r19-d2d-wrong-*.json. 남은 것: 틀린 사본 돌리기 · build · 전체 상세 시험
끝남. 보고만 남음

## 작업 d2d — 작업실 상세의 공장 요청 · 재시공 · 장마다 공장 고르기 옮기기(화면)
사본: 이미 만들어 둔 `/tmp/r19-d2d`(node_modules 이어 둠. npm ci 금지).
대상: (340줄) `static/js/drawing/{workbench-factory-request,workbench-remake,workbench-sheet-factory}.js` → `frontend/drawing_detail/cards/{factory-request,remake,sheet-factory}.ts`(300줄을 넘거나 덩어리가 크면 더 나눈다. 시작 파일은 `…-main.ts`). 표는 `tools/qa/moves/drawing/R19-d2.json` 에서 이 파일 몫만 떼어 `R19-d2d.json` 으로 만들고, `R19-d2.json` 에는 나머지가 있으면 남기고, 없으면 파일을 지운다. `about` 은 쉬운 한글로 적는다.
- `frontend/drawing_detail/entries.json` 은 이미 있으니 덮지 말고 줄을 더한다. 본보기는 같은 폴더의 이미 옮긴 파일과 `tests/frontend/drawing_detail/` 의 시험 도우미다. 함께 쓸 것이 `frontend/drawing_base/` 와 `frontend/shell/` 에 이미 있으면 그것을 쓴다.
- `window.FomsFactoryRequest`(`askReject` · `post`)를 부르는 곳이 정말 없는지 템플릿 · 마법사 · 생산 화면까지 `grep` 으로 본다. 없으면 내놓지 않고 까닭을 적는다.
- `FomsSheetFactory` 는 `frontend/drawing_base/fix/sheet-factory.ts` 가 내놓는다. `[1공장]` · `[2공장]` 이름은 옛 코드가 글자로 가른다. 글자까지 같게 두되 회사마다 다를 수 있는 값이면 보고에 적는다.
- `workbench_fix_requests.html` 과 `workbench_remake_card.html` 은 작업실 상세 말고 다른 화면(마법사 · 태블릿 · 내 할 일)에도 실리는지 확인한다. 실리면 그 화면에서도 같은지 본다.
- 재시공 창은 준비물에 주문이 없으니 지어낸 HTML 로 견준다.
- 화면을 갈아 끼울 때 옛것이 실제로 몇 번 도는지(태그의 `defer`, 셸이 조각의 스크립트를 다시 돌리는지, `_BOUND` 표시) 먼저 확인하고 `shared` 인지 `screens` 인지 정한다. 어느 쪽이든 한 번 눌렀을 때 요청과 창이 옛것과 같은 수만큼 나와야 한다. 옛 스크립트와 새 스크립트가 한 탭에 함께 있어도 두 번 일하지 않게 옛 표시를 지킨다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 견준다.
- 저장 · 전달이 끝나기 전에 다른 화면으로 갔다가 돌아오는 장면, 두 번 누르는 장면을 견준다. 문서 `body` 에 붙는 창의 듣기는 창 자신에 묶는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 주소 · 보내는 값 · 화면 글 · 확인 창 글은 글자까지 같게 둔다.
- 템플릿과 CSS 는 고치지 않는다. 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 시험: `tests/frontend/drawing_detail/{factory-request,remake,sheet-factory}.test.ts`. 옛 스크립트와 새 스크립트를 같은 화면(옛 템플릿에서 뽑은 꼴)에서 눌러 남은 HTML · 보낸 요청 · 안내 글 · 저장한 값을 견준다. 성공 · 거절(까닭이 글자일 때와 묶음일 때) · 인터넷 끊김 · 두 번 누름 · 빈 값 · 확인 창에서 그만두기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_detail`, `npm run build`, `clean_area.py drawing_detail`, `moved_same.py drawing_detail --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-d2d.by_hand.json`, indent 1), 틀린 사본(저장 · 요청이 걸린 함수에만, 40곳 안쪽, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-d2d-memo.md` 에 한 것과 남은 것을 그때그때 적는다(20분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 일꾼 메모 d3a

d3a 끝. 화면 코드 24개(screen/), 시험 3개 + 도우미, 표 R19-d3a(.by_hand).json. tsc · vitest · clean_area · build 초록, moved_same 모자란 것 0, 틀린 사본 40곳 모두 잡음.
표시 이름과 옛 결함은 총괄 보고에 있다.

## d3a: 주문 하나의 도면 화면(상세) 템플릿 안에 적힌 스크립트
몫: `templates/drawing/partials/workbench_detail_body.html` 의 `<script>` 1,299줄(2245~3543)과 그 위 설정 JSON(2243). 새 자리 `frontend/drawing_detail/screen/`(시작 파일 `screen/detail-main.ts`), `entries.json` 에 줄을 더한다. 화면 글이 있는 HTML(템플릿)은 고치지 않는다(d3c 몫). d3c 가 새 템플릿에서 바꿀 줄을 보고와 메모에 자리까지 적는다.
- 뜻대로 나눈다(파일 300줄 · 함수 50줄 · 갈래 10 · 깊이 3 안쪽). 보기: 큰 그림 열기 · 카드 고르기 · 파일 고르기와 미리보기 · 끌어 놓기와 붙여넣기 · 안내 글과 복사 · 올리기 · 전달 · 수정 요청 · 전달 취소 · 도면방 보내기 · 확인 표시 · 도면 담당 지정 창.
- **이 스크립트는 감싸지 않은 채 `<script>` 안에 있다.** 셸이 화면을 갈아 끼울 때 몇 번 도는지, `const` 가 다시 선언될 때 어떻게 되는지, `window.__DW_…_BOUND` 로 한 번만 묶는 것은 무엇인지 먼저 확인해 옛것과 같게 `shared` 인지 `screens` 인지 정한다. 옛 듣기가 붙들고 있는 값(첫 화면의 주문 번호 · 설정)이 어느 것인지까지 옛것과 같아야 한다(옛 결함이면 그대로 두고 적는다). 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 견준다.
- `on…=` 으로 불리는 전역(`openDrawingGatewayImageViewer` · `toggleDrawingTargetCard` · `selectAllTargetCards` · `toggleAllPendingCards` · `toggleRevisionTargetCard` · `selectAllRevisionCards` · `toggleTransferTargetCards` · `handleTransferFilesChange` · `handleRevisionFilesChange` · `removeFileFromPreview` · `openDetailAssignModal`)은 `data-dw-act="…"` 같은 표시와 듣기 하나로 바꾼다. 표시 이름을 정해 표로 적어 둔다(d3c 가 템플릿에 넣는다). 눌리는 차례(요소의 `onclick` 이 문서 듣기보다 먼저 돌던 것, 안쪽 단추가 바깥 카드까지 누르던 것)가 바뀌어 결과가 달라지는 곳이 없는지 하나씩 본다.
- 옛 템플릿이 스위치를 켠 뒤에도 다른 스크립트(옛것이든 새것이든)가 부르는 전역 이름은 부르는 곳을 먼저 세고(`grep` 으로 static · templates · frontend), 있으면 `hub.offer`/`forOldScript` 로 내놓는다. 이미 새로 옮긴 `frontend/drawing_detail/cards/*` · `drawing_base/*` 가 `ask` 로 찾는 이름(`fomsDrawingUploadRevisionFiles` · `openDrawingGatewayImageViewer` · `fomsDrawingRevisionExtras` · `fomsDrawingCancelWarn` 등)과 맞춘다.
- 저장 · 전달 · 올리기 요청은 주소 · 보내는 값 · 키 차례 · 머리글까지 같게. 올리기 줄 세우기(`fomsPrepareUploadFiles` · `fomsRunLimitedQueue` · `fomsGetUploadQueuePolicy`)는 `frontend/shell/` 에 이미 있는 다리가 있으면 그것을, 없으면 `ask` 로. 확인 창 · 안내 글은 글자까지 같게.
- 본보기: 같은 폴더의 `cards/transfer-fix*.ts` · `cards/server.ts` · `cards/start-once.ts`, 시험 도우미 `tests/frontend/drawing_detail/transfer-screen.ts`.
- 안의 스크립트는 옮길 표의 도구가 모를 수 있다. `tools/qa/same_script.mjs` 가 템플릿 안 스크립트를 읽는지 보고, 읽지 못하면 표를 만들지 말고 옛 이름 → 새 파일 대조표를 메모에 남긴다.
- 시험은 옛 템플릿에서 스크립트 글자를 떼어 실제로 돌려 새것과 견준다(남은 HTML · 보낸 요청 · 확인 창과 안내 글 · 저장한 값 · 옮겨 간 주소). 성공 · 거절(글자 · 묶음) · 인터넷 끊김 · 두 번 누름 · 파일이 너무 많음 · 확인 창에서 그만두기 · 저장하는 사이 다른 화면으로 갔다 오기.
- 끝 기준: `npx tsc --noEmit` · 제 vitest · `clean_area.py drawing_detail` · `npm run build` 초록. 틀린 사본은 전달 · 수정 요청 · 취소 · 올리기 함수에만 40곳 안쪽, 뜻있게 놓친 것만 시험을 더한다.

## 일꾼 메모 d3b

- 템플릿 8개+모바일 조각 5개 생성(templates/drawing_detail/), 표 R19-d3b.json 작성, 스크립트 태그 type=module 손봄. 다음 CSS 2개
- CSS 2개 · entries styles · 주석 정리 · by_hand · 비교 도구 통과. 다음 build · 시험
- 상세 시험에 data-js-zoom/note 걷기 + 작은 조각 · 취소 경고 장면 추가, CSS 시험 추가. 다음 paths/옛 글 읽는 시험
- TS 시험 549 · 파이썬 옛 781 · 새 5192(실패 3 = 올리기 목록 시험, 내 파일 아님) 통과. 크롬 비교 돌리는 중(/tmp/r19-d3b-shot.py)

## d3b: 상세 화면의 작은 템플릿 8개와 CSS
몫: `templates/drawing/partials/` 의 `sheet_factory_macros` · `workbench_{as_card,confirm_result,final_pen,fix_progress,fix_requests,mobile_handoff,remake_card}.html`(952줄) → `templates/drawing_detail/` 같은 이름. CSS `static/css/contexts/drawing/drawing-item-link.css` · `workbench-stray-files.css` → `frontend/drawing_detail/css/`, 묶음 이름은 `dist/drawing-detail-<item-link|stray-files>.css`(`entries.json` 의 `styles`).
- `templates/drawing_detail/` 에 같은 이름의 파일이 이미 있으면 d3c 가 돌려 보려고 둔 옛 글자 그대로의 임시본이다. `move_template.py` 로 제대로 만들어 덮는다. d3c 가 만든 본문 조각(`workbench_detail_body` · `*_modal` · `file_macros` 등)은 부르는 이름이 어긋날 때만 고친다.
- 먼저 볼 글: `jobs/r3-tpl.md` 의 '정한 것'과 '끝 기준', `docs/plans/areas/drawing-progress.md` 의 '화면을 켤 때 바꿀 자리', d3c 메모 `/tmp/r19-d3c-memo.md`. 본보기는 d3c 가 만든 `templates/drawing_detail/` · `tests/areas/drawing_detail/test_same_detail_html.py` · css 시험.
- 스크립트 태그(옛 파일 줄): `final_pen:58` → `drawing-detail-final-pen` · `as_card:79` → `drawing-detail-as-files` · `fix_requests:50` → `drawing-detail-factory-request` · `remake_card:47` → `drawing-detail-remake` · `fix_progress:59` → `drawing-detail-fix` · `mobile_handoff:518` → `drawing-detail-cancel-warn-mobile`. 모두 `shared` 이니 `<script type="module" src="{{ asset_url('dist/….js') }}">`. `workbench-{fix,as,remake}.css` → 이미 있는 `dist/drawing-base-workbench-{fix,as,remake}.css`. 모바일 화면이 부르는 확인 결과 조각은 `drawing_detail/workbench_confirm_result.html` 로 바꾼다. 다른 구역 것(`foms-factory-chip.css` · 생산 `parts.css` · `pen-record.css` · `partials/shared/…`)은 옛 이름 그대로.
- 스타일은 옛것이 싣던 자리에 둔다. 화면 글 · `data-*` · id · class · 태그 차례는 그대로. `!important` 는 확실하지 않으면 `/* noqa: FOMS1 — 까닭 */` 으로 남긴다.
- 시험: `test_same_detail_html.py` 가 옛 · 새 HTML 을 견준다. 이 조각들이 그려지는 장면(AS · 재시공 · 수정 요청 · 고치는 중 · 확정 펜 · 확인 결과 · 휴대폰 화면)이 빠져 있으면 더하고, 바꾼 태그만 걷는 명단을 맞춘다. 옛 조각을 글자로 읽는 시험(`grep -rlE` 로 찾는다. `tests/visual` · `tests/domains` · `tests/frontend/drawing_detail/{card,pen}-screen.ts` · `tests/support/drawing_pen_paths.py`)은 `tests/support/drawing_detail_paths.py` 를 거쳐 새 갈래에서 새 파일을 읽게 한다. 확인은 빼지 않는다. `foms/services/drawing_fix_requests_view.py` 는 옛 코드이니 고치지 않는다.
- 표 `R19-d3b.json` · 까닭 `R19-d3b.by_hand.json`(CSS 키는 `"옛.css:줄-줄"`).
- 끝 기준: `same_template.py` · `same_css.py` · `moved_same.py drawing_detail --tables tools/qa/moves/drawing --kind html` 과 `--kind css` 에 모자란 것 0 · `clean_area.py drawing_detail` · `npm run build` · 닿는 pytest 두 갈래(새 갈래 `FOMS_NEW_AREAS=drawing_detail FOMS_NEW_AREAS_PARTIAL=1`) · 크로미움에서 `FOMS_NEW_AREAS=drawing_detail` 로 띄워 PC · 휴대폰 상세가 콘솔 오류 없이 뜨고 옛것과 요소마다 계산된 모양이 같은지(전환 효과는 끄고 잰다).
- (d3c 가 넘김) 지금 사본에서 새 상세 화면은 500 이다. 네 템플릿 8개와 CSS 2개가 들어와야 열린다(오류 줄은 `KeyError: 'sql'` 로 찍히지만 뿌리는 `TemplateNotFound`). `workbench_fix_requests` 가 쓰는 `dw_target_chips` · `render_gateway_file_gallery` 는 `drawing_detail/file_macros.html` 에서 `with context` 로 가져온다. 셸은 CSS 링크를 머리에 남기니, 다른 화면도 쓰는 클래스에 거는 규칙은 새지 않는지 본다. **템플릿 8개를 가장 먼저 만들어** 화면이 열리게 한 뒤 다듬는다.
- d3c 의 초록 결과는 옛 글자 대역을 두고 잰 것이다. 네 것이 들어온 뒤 `tests/areas/drawing_detail` 전부와 d3c 가 고친 `tests/domains` 시험을 두 갈래로 한 번씩 다시 돌려 원문을 보고한다. 폭 390 에서 상세를 눌러 볼 때 `erp/measurement` 요청 수가 옛것과 같은지도 한 번 본다.

## 일꾼 메모 d3c
글 다 읽음. 다음: templates/drawing_detail/ 만들기(본문을 조각으로), CSS(frontend/drawing_detail/css/), 표 R19-d3c.json, 시험.
정함: 옛 <style> 은 본문 같은 자리의 <link>. 셸이 link 를 머리에 남기므로(옛 style 은 나가면 사라짐) 넓은 규칙은 이 화면에만 먹게 가둔다.
작은 템플릿 8개는 만들 동안 옛 이름, 끝낼 때 새 이름으로 바꾼다.
템플릿 · CSS 만듦(clean_area · build 초록). 다음: 시험 test_same_detail_html.py, 표/까닭, paths, 크로미움. 작은 템플릿과 stray-files/item-link CSS 는 아직 옛 이름.
HTML 시험 초록(45개). 다음: css 시험, paths, by_hand, 크로미움
css 시험 · by_hand · paths 끝. 남음: 두 갈래 pytest(two.sh 도는 중), 크로미움, 이름 바꾸기
이름을 새 이름으로 바꿈. 확인하는 동안만 임시 조각을 /tmp/r19-d3c-dbg/standin.sh on 으로 두고 끝나면 off
모양 견주기(부트스트랩 포함) 84화면 다름 0, 새지 않음 확인. 두 갈래 마지막 확인 중(two3). 끝나면 standin off · 보고
대역 지움(off). 구역 시험은 대역이 있으면 모두 통과, 없으면 46개 실패(d3b 의 조각이 없어서). 보고만 남음.

## d3c: 상세 화면의 본문 템플릿
몫: `templates/drawing/workbench_detail.html` · `workbench_detail_fragment.html` · `partials/workbench_detail_body.html`(3,565줄. 스크립트 1,299줄은 이미 옮겼고, `<style>` 889줄은 이 일에서 CSS 로 뺀다) → `templates/drawing_detail/`. **`<style>` 만 네 몫이고** 작은 템플릿 9개(`sheet_factory_macros` · `workbench_{as_card,confirm_result,final_pen,fix_progress,fix_requests,mobile_handoff,remake_card}` 등)와 CSS 파일 둘은 d3b 가 같은 이름으로 `templates/drawing_detail/` 에 만든다. d3b 가 만들기 전에는 없는 이름이니, 네 사본에서 돌려 볼 때만 옛 이름을 부르고 끝낼 때 새 이름을 적는다(보고에 적는다).
- 먼저 볼 글: `jobs/r3-tpl.md` 의 '정한 것'과 '끝 기준'(작업실에 쓴 약속. 이름만 `drawing_detail` 로 바꿔 그대로 지킨다. 단 CSS 싣는 자리는 아래가 먼저다), `docs/plans/areas/tool-templates.md` 앞 60줄, `jobs/d3a-memo.md` 와 아래 표. 끝난 본보기: `templates/drawing_workbench/` · `tests/areas/drawing_workbench/`(moved_html.py · test_same_*_html.py) · `docs/plans/areas/drawing-progress.md` 의 '화면을 켤 때 바꿀 자리'.
- 본문은 뜻대로 나눈다(한 파일 500줄 안쪽. 보기: 머리와 담당 · 제품 카드 · 도면 묶음 · 확인과 확정 · 전달 창 · 수정 요청 창 · 이력 · 설정 JSON). 매크로는 매크로 파일로. 나눠도 나오는 HTML 은 빈칸까지 같게(빈칸만 달라지면 견주는 시험에서 걷어 내지 말고 먼저 맞춘다).
- `on…=` 을 아래 표시로 바꾼다(줄은 옛 본문 기준). `#erp-drawing-workbench-config` JSON · `.dw-legacy-detail` · `#dwTransferModal` · `#dwRevisionModal` 와 모든 `data-*` 는 그대로. 표시를 단 요소를 이 세 뿌리 밖으로 빼지 않는다.
  9 · 87 · 1176 · 1362 · 1437 `open-picture` / 1035 · 1080 `open-assign` / 1927 `toggle-all-pending` / 2006 `choose-mode` / 2033 `toggle-target` / 2051 `toggle-all-targets` / 2101 `choose-transfer-files` / 2158 `toggle-revision-target` / 2176 `toggle-all-revision-targets` / 2195 `choose-revision-files` — 모두 `data-dw-act="…"`.
- 스크립트 태그: 2245~3543 의 `<script>` 자리에 `<script src="{{ asset_url('dist/drawing-detail.js') }}" defer></script>`(order-change-banner 보다 앞). 나머지 옛 스크립트는 진행 글의 '화면을 켤 때 바꿀 자리'와 `frontend/{drawing_detail,drawing_base}/entries.json` 을 보고 새 묶음으로 바꾼다. `shared` 는 `type="module"`, `screens` 는 `defer`. 차례는 옛것 그대로. 새 묶음이 없는 것(주문 · 계산기 등 다른 구역)은 옛것 그대로 부른다.
- CSS 싣는 자리: 옛 화면이 싣던 자리에 싣는다. 옛것이 본문에서 싣던 것(`<style>` 포함)은 본문의 같은 자리에, 머리에서 싣던 것은 바로 열 때 머리에 · 셸로 열 때 조각 맨 위에. 규칙의 차례가 곧 우선순위다. `<style>` 안에 Jinja 값이 섞였으면 `data-*` 나 클래스로 넘긴다. `!important` 는 다녀온 화면의 CSS 와 겨루는 것이 많으니 확실하지 않으면 `/* noqa: FOMS1 — 까닭 */` 으로 남긴다. 선언이 겹치면(‘같은 코드’) 선택자를 묶는다(본보기 `frontend/drawing_wizard/css/` 와 `tests/areas/drawing_wizard/test_same_css.py`).
- `style="…"` 18곳은 클래스나 `hidden` 으로. 스크립트가 그 요소의 `style.display` 를 만지면 함께 본다.
- 새 서버 `foms/areas/drawing_detail/routes/` 의 상세 화면 함수가 새 템플릿을 부르게 바꾼다. 스위치가 꺼진 옛 함수는 그대로.
- 시험: 앱으로 옛 view 와 새 view 의 HTML 을 여러 주문(준비물의 단계 · 확인 · 확정 · 취소 제품 · 공장 둘 · AS · 수정 요청 · 재시공이 있는 것)과 계정(도면 · 영업 · 생산 · 관리자 · 보기만)과 틀(PC · 휴대폰 · 태블릿 · 조각)로 그려, 일부러 바꾼 태그만 걷고 글자까지 견주는 `tests/areas/drawing_detail/test_same_detail_html.py`. 옛 템플릿을 글자로 읽는 시험은 `tests/support/drawing_detail_paths.py` 를 거쳐 새 갈래에서 새 파일을 읽게 한다(확인을 빼지 않는다).
- 표 `R19-d3c.json` · 까닭 `R19-d3c.by_hand.json`.
- 끝 기준: 위 시험 · `same_template.py` · `same_css.py` 에 까닭 없는 다름 0 · `clean_area.py drawing_detail` · `npm run build` · 닿는 pytest 두 갈래(새 갈래 `FOMS_NEW_AREAS=drawing_detail FOMS_NEW_AREAS_PARTIAL=1`) · 크로미움에서 옛 · 새를 띄워 요소마다 계산된 모양이 같은지(폭 셋).

## 일꾼 메모 dbehave

- 시작: 자료 없는 갈래 길 찾기, 재시공은 장면 모듈에서 스위치를 켜는 길로
- desk 와 첫 묶음(담당·크게 보기) 옛것끼리 같음
- 보내기·요청·고객·펜·AS·휴대폰·셸 장면 초안 씀. 돌리며 고치는 중(/tmp/dt-b/run.sh)
- 보내기/요청/고객 묶음 대부분 같음. 고객 링크 토큰은 정해 둔 답으로, item_cancel·ok_part 고치는 중
- profiles 에 묶음 여섯 더함
- 새로 뜬 화면을 기다리는 손 고침. 다음: customer_ok_part, pen, look, shell 돌리기
- 총괄 추가 요청: shell_leave_saving(저장하는 중에 떠나기) 씀. look 묶음 끝나면 함께 돌림. 끝에 tests/harness/test_area_tools.py
- look 묶음 1차: 이음줄 고르기(새 창 링크를 눌렀음) · PDF 칸 · 파일 올리는 차례 · pen_save 지문 고침. 다시 돌림(rest)
- 고유 번호(crypto.randomUUID)도 차례대로 주게 함(생산 넘기기 지문). rest2: pen_save·customer_ok_part·as·remake·phone·tablet 도는 중
- 휴대폰 고객 발송 경고 창은 준비물에 보낸 기록이 없어 못 누름(장면 없앰, 보고). 재시공 공장으로(factory_remake) 따로 뗌. rest3 도는 중(지문 답을 진짜로 바꿔 보는 중, 원래 것 /tmp/dt-b/keep)
- 전달(공장 · 제품 나눔)은 정해 둔 답 없이 진짜 저장으로 바꿈. ask_first 만 정해 둔 답. AS 기록 번호 가림. rest4 도는 중
- 묶음 여섯을 처음부터 한 번씩 돌리는 중(/tmp/dt-b/z-*.short)
- test_area_tools: 도면 상세는 통과, 남은 실패는 drawing_workbench shell_to_order 하나(다른 구역)
- 끝: 묶음 여섯 모두 못 누름 0 · 다름 0, 틀린 값 잡힘 확인, ruff 통과. 보고함

## dbehave: 상세 화면을 눌러 보는 장면 `tools/qa/behave/drawing_detail.py`
주문 하나의 도면 화면(`/erp/drawing-workbench/<번호>`)을 옛것과 새것에서 같은 차례로 누르고 화면 · 요청 · 저장된 값을 견주는 장면을 쓴다. 새 템플릿은 다른 일꾼(d3b)이 마무리 중이니 **지금은 옛것끼리** 돌려 `못 누름 0 · 다름 0` 까지 한다. 새것과 견주는 것은 총괄이 뒤에 한다.
- 본보기: `tools/qa/behave/drawing_workbench.py`(꼴) · 방금 끝난 `tools/qa/behave/drawing_wizard*.py`(나누는 법 · 멈추는 글). 도구 `tools/qa/same_actions.py` 맨 위 글, 준비물 `tools/qa/fixtures/` 의 drawing 묶음, 주문 번호 `tools/qa/profiles/drawing_detail.py` 와 `tools/qa/urls/drawing_detail_screens*.txt`.
- 돌리는 법: 옛 폴더 · 새 폴더 모두 네 사본 `/tmp/r19-dbehave`(먼저 `npm run build` 한 번), 스위치 없이. 결과는 `/tmp/dt-b/`.
  `python tools/qa/same_actions.py drawing_detail --data drawing --clock 2026-12-16T14:00:00+09:00 --old . --new . --only '<장면>' --dump /tmp/dt-b/<묶음> > /tmp/dt-b/<묶음>.txt 2>&1`
- 주문: 1 확정 펜 없음 · 2 펜 기록 · 3 · 4 옛/깨진 펜 · 5 PDF · 10~12 도면 대기 · 14 전달 · 15 전달 취소 · 16~18 수정 요청 · 19 한 장 빠짐 · 20 · 21 확인 · 확정 · 22 취소 제품 · 23 공장 둘 · 24~26 고치기 · 27~30 AS 도면 · 35~39 AS · 40 작업중 · 41 한공장끝 · 42 시공대기 · 43 마법사생산 · 44 확정둘. 계정: `drawing`(도면) · `sales`(영업) · `production` · `admin` · `viewer` · `foreman`(저장되는 생산. `production` · `installer` 는 저장이 CSRF 로 막힘).
- 누를 것(PC): 담당 지정 창(고르기 · 저장) → 도면 크게 보기 · 넘기기 · PDF → 전달 창(방식 고르기 · 대상 제품 고르기와 모두 고르기 · 파일 고르기와 줄여 올리기 · 메모 · 보내기 · 공장 고르기 · 고친 내용 묶음) → 전달 대기 도면(모두 고르기 · 빨간 X 로 지우기 · 묻는 창의 예와 아니오) → 전달 취소 → 수정 요청 창(대상 · 파일 · 글 · 보내기) → 요청사항의 공장 요청(받기 · 반려) · 고치는 중(시작 · 취소 · 끝) → 고객 확인 보내기 창 · 확인 결과 · 확정과 확정 취소 → 확정 펜(열기 · 긋기 · 저장) → AS 도면 카드(시작 창 · 사진 올리기 · 파일 · 보내기) → 재시공 카드 → 장마다 공장 고르기 → 도면을 제품에 잇기 · 제품 정하기 → 주문이 바뀌었다는 띠 · 남은 도면 치우기 → 제품 취소 창 → 요청 서랍 → 이력 펼치기. 휴대폰: 도면 목록 · 전달/수정 창 · 아래 단추 줄 · 확인 결과 · 취소 제품 경고. 태블릿은 PC 와 다르게 그려지는 것만.
- 못 고치는 사람(`viewer`)과 영업(`sales`)이 보는 단추도 한 장면씩. 상세에서 작업실로 갔다가 다시 다른 주문을 여는 장면(셸이 화면을 갈아 끼울 때 창 · 듣기 · 스타일이 옛것과 같은지)을 꼭 넣는다.
- 요청 본문은 글자 그대로 견주고, 올린 파일은 크기와 지문으로 적는다. 저장된 DB 도 견줘진다. 외부(채널톡 · 알림톡)는 이 컴퓨터에서 막혀 있으니 가짜 답이 필요하면 장면 안에서 준다.
- 장면은 옛 화면의 id · class · data-* 로 누른다. 새 화면은 `onclick="…"` 이 `data-dw-act="…"` 로 바뀌었으니 onclick 글자로 찾지 않는다. 일부러 다른 속성은 `Screen(unseen=…)` 에 까닭과 함께 적는다: 옛것의 `onclick` 류 · 새것의 `data-dw-act` · 옛 `style=` 이 클래스로 바뀐 곳.
- 시각 · 무작위 번호처럼 늘 달라지는 값은 도구의 방법(`--clock` 등)과 멈추는 글로 멈춘다. 새 묶음은 경로가 `/static/dist/drawing-…` 이고 함수 이름이 줄어 있으니, 멈추는 글이 옛 파일 이름이나 함수 이름에 기대지 않게 한다. 가려야만 하면 무엇을 왜 가렸는지 적는다.
- 한 장면은 1분 안쪽, 이름은 하는 일로. 파일은 300줄 안팎, 넘으면 `drawing_detail_<뜻>.py` 로 나눈다. `tools/qa/profiles/drawing_detail.py` 에 `behave=(BehaveRun(…), …)` 을 묶음 다섯 안팎으로 더한다(본보기 `profiles/drawing_wizard.py`). 새 주문이 꼭 필요하면 준비물 맨 뒤에만 더하고 보고한다.
- 끝 기준: 모든 장면이 옛것끼리 `못 누름 0 · 다름 0`, `ruff check` 깨끗, 일부러 틀리게 한 값이 잡히는지 한 장면에서 확인.

## 일꾼 메모 miss1

사본 /tmp/r19-miss1. 새 시험 파일 네 개 계획: test_same_requests.py, test_same_requests_view.py, test_same_words.py(factory_view·progress·marks), test_same_transfer.py(+hotfix·read plan 오류).
test_same_requests/_view/words + same_call.py 끝(325 통과). 남은 것: test_same_transfer.py, sheet_factory 96(커밋 뒤 주문 사라짐), hotfix 81-84, read 52
안 지나간 줄 0. ruff·clean_area 깨끗. 남은 것: wrong_copies(목록 scratch 아래 miss1-*.json), 스위치 없이 전체 한 번
test_same_request_writes.py 더함(놓침 메움). wrong_copies 결과 /tmp/r19-miss1-wrong1.txt, wrong2.txt 도는 중(task bx539shk2)

## 조각 miss1: 구역 시험이 지나가지 않은 줄을 옛것과 견주는 시험으로 메우기

사본: `/tmp/r19-miss1`. 만드는 것은 `tests/areas/drawing_fix` 아래 시험뿐이다. 제품 코드는 고치지 않는다.

지나가지 않은 줄의 목록: `/tmp/lc/miss-fix.txt` (파일 · 줄 번호 · 그 줄의 글). 옛 시험(`tests/domains`)은 이 줄을 지나가지만, 옛 함수와 새 함수에 같은 것을 넣어 답이 같은지 보는 시험이 없다.

할 일:
1. 목록의 함수마다 옛 이름을 찾는다(`tools/qa/moves/drawing/R19-*.json` 의 표). 같은 폴더의 `test_same_*.py` 가 쓰는 방식 그대로, 옛 함수와 새 함수에 같은 입력을 넣고 답 · 바뀐 JSON · DB 줄이 같은지 본다. 이미 있는 준비물과 도우미를 다시 쓴다.
2. 입력은 뜻이 있는 갈래를 모두 지나가게 고른다. 비어 있음 · 모양이 깨진 값 · 경계(딱 한도, 한도 하나 넘음) · 권한(관리자 · 도면 · 생산 · 영업 · 없음) · 공장 둘. 경우가 많으면 `parametrize` 나 조합으로 짧게 쓴다. 긴 글을 넣는 `parametrize` 에는 `ids=short`(`tests/support/short_ids.py`)를 준다.
3. 옛것과 새것이 다르게 답하는 자리를 찾으면 고치지 말고 보고에 입력과 두 답을 적는다.
4. 시험 파일 하나는 300줄 안쪽, 함수 50줄 안쪽. 설명글은 쉬운 우리말. 사람 이름은 홍길동 · 김철수 · 이영희만.

다 되면 줄 세기를 다시 돌려 남은 줄을 본다(메모리와 CPU 를 아끼려고 한 번에 하나만):
`cd /tmp/r19-miss1; . /tmp/foms-env.sh; LC_DIR=foms/areas/<구역> LC_OUT=/tmp/lc/miss1-<짧은 이름>.json PYTHONPATH=/tmp/lc FOMS_NEW_AREAS=<구역> FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -p linecov -p no:cacheprovider tests/areas/<구역>; python /tmp/lc/miss.py miss1-<짧은 이름>`
마지막에 스위치 없이도 새 시험이 통과하는지, ruff(`--line-length 120`)와 `tools/qa/clean_area.py` 가 깨끗한지 본다. 지나갈 수 없는 줄은 까닭과 함께 보고한다.

## 일꾼 메모 miss2

# miss2 메모
만들 파일: drawing_as/test_same_views.py(읽기 규칙) · test_same_files.py(파일 주소 · 저장소 탈) / drawing_confirm/test_same_revision_rules.py · test_same_write_edges.py
시험 4개 다 씀, 마지막 확인 bash /tmp/lc/m2all.sh > /tmp/lc/m2all.log
끝냄: 남은 줄 0 · 0, 틀린 사본 16/16 잡음. 보고만 남음

## 조각 miss2: 구역 시험이 지나가지 않은 줄을 옛것과 견주는 시험으로 메우기

사본: `/tmp/r19-miss2`. 만드는 것은 `tests/areas/drawing_as · drawing_confirm` 아래 시험뿐이다. 제품 코드는 고치지 않는다.

지나가지 않은 줄의 목록: `/tmp/lc/miss-as.txt` · `/tmp/lc/miss-confirm.txt` (파일 · 줄 번호 · 그 줄의 글). 옛 시험(`tests/domains`)은 이 줄을 지나가지만, 옛 함수와 새 함수에 같은 것을 넣어 답이 같은지 보는 시험이 없다.

할 일:
1. 목록의 함수마다 옛 이름을 찾는다(`tools/qa/moves/drawing/R19-*.json` 의 표). 같은 폴더의 `test_same_*.py` 가 쓰는 방식 그대로, 옛 함수와 새 함수에 같은 입력을 넣고 답 · 바뀐 JSON · DB 줄이 같은지 본다. 이미 있는 준비물과 도우미를 다시 쓴다.
2. 입력은 뜻이 있는 갈래를 모두 지나가게 고른다. 비어 있음 · 모양이 깨진 값 · 경계(딱 한도, 한도 하나 넘음) · 권한(관리자 · 도면 · 생산 · 영업 · 없음) · 공장 둘. 경우가 많으면 `parametrize` 나 조합으로 짧게 쓴다. 긴 글을 넣는 `parametrize` 에는 `ids=short`(`tests/support/short_ids.py`)를 준다.
3. 옛것과 새것이 다르게 답하는 자리를 찾으면 고치지 말고 보고에 입력과 두 답을 적는다.
4. 시험 파일 하나는 300줄 안쪽, 함수 50줄 안쪽. 설명글은 쉬운 우리말. 사람 이름은 홍길동 · 김철수 · 이영희만.

다 되면 줄 세기를 다시 돌려 남은 줄을 본다(메모리와 CPU 를 아끼려고 한 번에 하나만):
`cd /tmp/r19-miss2; . /tmp/foms-env.sh; LC_DIR=foms/areas/<구역> LC_OUT=/tmp/lc/miss2-<짧은 이름>.json PYTHONPATH=/tmp/lc FOMS_NEW_AREAS=<구역> FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -p linecov -p no:cacheprovider tests/areas/<구역>; python /tmp/lc/miss.py miss2-<짧은 이름>`
마지막에 스위치 없이도 새 시험이 통과하는지, ruff(`--line-length 120`)와 `tools/qa/clean_area.py` 가 깨끗한지 본다. 지나갈 수 없는 줄은 까닭과 함께 보고한다.

## 작업실 목록의 템플릿 · CSS (r3e · r3f 가 함께 보는 글)

옛 화면: `foms/web/drawing/workbench.py`(목록) · `tablet_sheet.py`. 새 서버(`foms/areas/drawing_workbench/routes/{list_page,tablet_sheet}.py`)와 스크립트(`frontend/drawing_workbench/`)는 끝났고 옛 템플릿을 부르고 있다. 스위치를 켜면 view 가 통째로 새것으로 가므로 옛 템플릿에 갈림 줄은 넣지 않는다.
도구 쓰는 법은 `docs/plans/areas/tool-templates.md`(앞 60줄이면 된다). 템플릿 먼저, CSS 나중. 표는 `tools/qa/moves/drawing/R19-<작업>.json`, 까닭은 `R19-<작업>.by_hand.json`(둘 다 indent 1). 끝난 본보기: 표 `R19-x2.json` · `templates/drawing_base/workbench_request_drawer.html` · `frontend/drawing_base/entries.json` 의 `styles`.

정한 것
- 새 템플릿은 `templates/drawing_workbench/` 에 옛 파일 이름 그대로 둔다(앞의 밑줄도 그대로). 서로 부르는 이름은 모두 새 이름으로 적는다(다른 일꾼이 만드는 것이라도).
- 새 CSS 는 `frontend/drawing_workbench/css/<이름>.css`, `entries.json` 의 `styles` 에 `"drawing-workbench-<이름>.css"` 로 적고 템플릿에서는 `asset_url('dist/drawing-workbench-<이름>.css')`.
- 스크립트 태그: 보드 네 개 → `dist/drawing-workbench-board.js`(type=module), 목록 → `dist/drawing-workbench-dashboard.js`(defer, `data-foms-run-once` 없이), 태블릿 갤러리 → `dist/drawing-base-fix-send.js` · `dist/drawing-workbench-tablet-gallery.js` · `dist/drawing-workbench-tablet-review.js`(module, 이 차례), `workbench-fix.css` → `dist/drawing-base-workbench-fix.css`, `workbench-remake.css` → `dist/drawing-base-workbench-remake.css`, 요청 서랍 include → `drawing_base/workbench_request_drawer.html`. `foms-factory-chip.css` 와 `partials/shared/*` 는 옛것 그대로 부른다.
- 화면 글 · data-* · id · class · 태그 차례는 한 글자도 바꾸지 않는다. `style="…"` 과 `on…=` 과 `!important` 만 걷어 낸다. `style=` 은 클래스나 `hidden` 으로, `on…=` 은 `data-*` + 제 묶음의 듣기로 바꾼다(듣기는 문서에 한 번. 목록은 스스로 새로 받아 뿌리를 갈아 끼우니 요소에 직접 걸지 않는다. 셸이 화면을 바꿔 묶음이 다시 돌아도 두 번 눌리지 않아야 한다). `!important` 를 떼면 이기던 규칙이 계속 이기는지 선택자 무게로 확인한다.
- 셸이 갈아 끼우는 화면의 CSS 는 본문 템플릿에서만 싣고 규칙마다 뿌리 클래스를 붙인다. 뿌리를 붙여 무게가 달라지면 이기고 지는 차례가 그대로인지 본다.
- 설명글(Jinja 주석)의 작업 번호 · 날짜 · 사람 · 어려운 말은 지우고 까닭만 쉬운 말로 남긴다.
- 템플릿 글을 옛 자리에서 읽는 시험은 `tests/support/drawing_workbench_paths.py` 를 거쳐 새 갈래에서는 새 파일을 읽게 한다. 확인을 빼거나 느슨하게 하지 않는다.

끝 기준
1. `same_template.py` · `same_css.py` 에 까닭 없는 '다름 · 없어짐' 0.
2. 앱으로 그려 견준다: `tests/areas/drawing_workbench/` 의 있는 준비물로 옛 view 와 새 view 의 HTML 을 여러 갈래(PC 표 · 보드 · 휴대폰 틀 · 태블릿 · 조각 · 빈 목록 · 컨펌 포함)로 그려, 일부러 바꾼 것(싣는 태그 · style · on…)만 지우고 글자까지 같은지 보는 시험 `tests/areas/drawing_workbench/test_same_<작업>_html.py`.
3. `clean_area.py drawing_workbench` 지킴, `npm run build`, 닿는 vitest · pytest(두 갈래. 새 갈래는 `FOMS_NEW_AREAS=drawing_workbench FOMS_NEW_AREAS_PARTIAL=1`).
4. 크로미움(설치돼 있음, deviceScaleFactor 1)으로 옛 · 새를 띄워 걷어 낸 style · !important 자리의 보이는 모양이 같은지 짧게 본다. 전체 그림 견주기는 총괄이 한다.
틀린 사본은 새 듣기 코드에만 만든다.

## 일꾼 메모 r3e

1. 지시 글 셋 읽음
2. 옛 파일 다 읽음. 계획: 듣기는 frontend/drawing_workbench/list/press.ts 하나(document, bindOnce, 멈춤은 capture 단계에서 stopPropagation → 옛 td/details onclick 과 같은 결과), 값은 ask(이름)으로 최신 것 부름
3. npm ci 끝. 정함: HTML 300줄 제한 → body 를 body/process_map/filters/table/pages/assign_modals 로 나눔. CSS 뿌리는 이미 있는 클래스(.erp-drawing-dashboard-desktop-card, .dw-*, .erp-drawing-*) 씀. style= 4곳은 새 클래스 없이 기존 이름으로 CSS 규칙. 안 쓰는 규칙(.erp-pro-card.mb-3, erp-drawing-mobile-card__*)은 leave
4. 확인은 크로미움 computed style 전수 견주기 스크립트로
5. move_template/move_css --write 끝(표 R19-r3e.json). 다음: 손 고침(주석 · on= · style= · 새 이름)
6. 템플릿 10개 · CSS(dashboard*, board-b4) 만듦(생성기 scratchpad/r3e_make.py, r3e_css.py — 이제부터는 파일을 직접 고침)
7. press.ts · dashboard-main · vitest 틀 바꿈, 작업실 vitest 391 통과. 다음: 시험 셋 더함 → test_same_r3e_html.py → 옛 시험 경로 → 크로미움 → by_hand.json → clean_area
8. moved_html.py + board_sides.py 바꿈. 임시 복사본(보고 전 삭제): templates/drawing_workbench/{workbench_mobile_queue*,drawing_mobile_controls,_mobile_filter_drawer,tablet_gallery_body}.html
9. test_same_r3e_html.py 씀(25/37 통과, 환경 이름 맞추는 중)
10. HTML 견주기 37 통과. 다음: 크로미움 computed style 견주기(임시 시험 tests/areas/drawing_workbench/test_tmp_dump.py — 지울 것)
11. pytest tests/areas/drawing_workbench 1252 통과. 다음: vitest 1개 고침(structured 응답 둠) → 자리표 files → 크로미움
12. vitest 393 통과. 자리표 하는 중
13. 자리표 files · 옛 시험 17개 연결(scratchpad/r3e_wire.py 다시 돌리지 않음), import 넣고 두 갈래 확인 중
14. 총괄 지시: /tmp/r19-r3f 것을 내 사본에 합친다(임시 복사본을 새것으로, 겹치는 파일 양쪽 줄, 담당 단추 하나로, t0:752 · t2:723 자리표). 뒤에 vitest · 작업실 pytest 두 갈래 → same_* · by_hand · clean_area · 크로미움 · wrong_copies → 보고
15. r3f 합침 끝(press.ts 하나로, data-dw-assign-order). 확인 돌리는 중: r3e_m_{vt,o,n}.txt
16. 합친 뒤 vitest 399 · 작업실 pytest 1331 통과. 새 갈래 pc_dashboard 2개 고치는 중. 다음 same_* · by_hand · clean_area · 크로미움 · wrong_copies
17. by_hand 씀, clean_area 지킴. 크로미움(임시 tests/areas/drawing_workbench/test_tmp_dump.py 지울 것, scratchpad/r3e_px)
18. 크로미움 앞쪽 13화면 computed 0 다름, 남은 화면 · 그림 다른 자리 확인 중. wrong 11/12, 놓친 1개(아무 칸이나 바뀌면) 시험 더하는 중(dashboard-pick.test.ts)
19. 크로미움 끝(그림 차이는 옛것끼리도 남), wrong 12/12. 마지막 두 갈래 확인 뒤 보고
20. 끝, 보고

## r3e: PC 목록 · 보드 템플릿과 CSS
`jobs/r3-tpl.md` 를 먼저 읽는다. 몫(옛 → 새): `workbench_dashboard.html`(7줄) · partials `workbench_dashboard_{body(484),fragment,macros,styles(425)}.html` · `workbench_board_b4.html`(59) · `static/css/contexts/drawing/workbench-board-b4.css`(212).
- `workbench_dashboard_styles.html` 의 `<style>` 425줄은 `frontend/drawing_workbench/css/dashboard.css` 로 옮긴다(300줄이 넘으면 뜻대로 둘로 나눠 @import. 본보기 `frontend/drawing_base/css/workbench-fix.css`). 도구가 `<style>` 안을 읽지 못하면 손으로 옮기고, 크로미움이 펼친 규칙(cssText)이 옛것과 같은 차례로 같은지 보는 시험이나 스크립트 결과를 남긴다. 새 템플릿에서는 styles 조각이 필요 없으면 만들지 않고 까닭을 적는다.
- `routes/list_page.py` 가 새 템플릿을 부르게 바꾼다. `on…=` 7곳 · `style=` 4곳은 모두 이 몫이다.
- `workbench_mobile_queue` · `drawing_mobile_controls` · `tablet_gallery_body` · `handover-badge` 는 r3f 가 만든다. 새 이름으로 부르기만 하고, 확인할 때는 제 사본에 옛 파일을 임시로 복사해 쓰되 보고 전에 지운다(`entries.json` 과 자리표는 제 줄만 더한다).

## 일꾼 메모 w10a

07:31 시작, 글 읽음
07:31 코드 다 읽음, 옛것 · 시험 본 살피는 중
07:36 calc.ts 고침(e1.py). 다음 rules·results·form·panel·dialog·review → 시험
07:38 코드 여덟 + saved-shape 단언 걷음. 시험 셋(bom-calc · bom-panel · review-memo) 씀
07:39 시험 17/19, 시험 쪽 두 곳 고치는 중. 다음 틀린 사본 · by_hand · table
07:41 calc→compare.ts 나눔, clean 0. 틀린 사본 돌림(wrong.json)
07:49 틀린 사본 70 가운데 놓침 18(같은 뜻 5) → 시험 더함, 다시 볼 것만 --only
07:51 틀린 사본 끝. by_hand 다듬고 build · 관련 vitest · 보고

## w10a: 자재 셈
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/bom/{calc,form,panel,results,rules-dialog,rules}.ts` 와 `review/{card,memo}.ts`. 셈은 자료를 많이 만들어 숫자까지, 규칙 저장 요청은 본문의 키 차례까지 옛것과 견준다.

## 일꾼 메모 w10b

시작
읽기 끝. 창구는 init…(core) 로 받기로 함(core.ts 에 core 객체가 아직 없음)
save/ 씀. 다음 frame/ · crop
- 10개 파일 타입 달기 끝, tsc · 재기 돌림
- as · factory · ui-switch · alert-bridge 시험 씀
- 상태 · 알림 · 막대 · 저장 창 · 자르기 시험 씀
- by_hand · 표 몫 씀, 틀린 사본 도는 중(/tmp/r19-w10b-wrong.txt)
- 전체 시험 · 빌드 끝, 보고만 남음

## w10b: 저장 상태 · 틀 · 자르기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/save/{send,status}.ts`, `frame/{alert-bridge,appbar,as,chrome,factory,toast,ui-switch}.ts`, `image/crop.ts`. 저장 줄 세우기 · 다시 보내기 · 떠날 때 묻기 · 띠의 차례와 시간은 가짜 시계로 옛것과 견준다. 저장 요청 본문은 키 차례까지 같아야 한다.
- (w5g 가 넘김) `save/send.ts` 가 읽히자마자 `#dws-root` · `#dws-savesend` 를 찾는다. `core/save.ts` 가 이 파일을 import 하므로 시작 함수로 미룬다(옛것과 듣기 차례가 같게). 다른 파일도 읽히자마자 도는 줄은 `init…()` 으로 내놓는다.

#시작: 글 다 읽음(common, w11a, r3-tpl, 옛 wizard.html). 다음: 표 쓰고 move_template → 다듬기 → page.py → 시험 → 크로미움
표에 템플릿 줄 넣고 새 템플릿 19개 만듦. 다음: 다듬기(주석 → Jinja, 스크립트), page.py
템플릿 주석 다듬음, page.py 바꿈. 다음: main.ts connect 를 DOMContentLoaded 뒤로(옛 차례와 같게), 시험(moved_html, test_same_w11_html, tests/domains 32파일 paths)
main.ts 고침+vitest 시험. 다음: tests/support/drawing_wizard_paths.py 에 page_text/asset 도우미 → tests/domains 갈아 끼우기
tests/domains 갈아 끼움(paths 도우미). 남은 것: urgent_alert 차례, csrf, as_workbench, 새 HTML 시험

## w11a: 마법사 템플릿
몫(옛 → 새): `templates/drawing/wizard.html`(813줄) · `templates/drawing/partials/wizard_v2_{left,canvas,right,form}.html` → `templates/drawing_wizard/`. 먼저 `jobs/r3-tpl.md` 의 '정한 것'과 '끝 기준'을 읽고 구역 이름만 바꿔 그대로 따른다. 표 `R19-w11.json` · 까닭 `R19-w11.by_hand.json`(w11b 가 CSS 몫을 이미 적었다).
- 새 `wizard.html` 은 뜻대로 나눠 include 한다(머리 줄 · 왼쪽 · 가운데 종이 · 오른쪽 · 창들). 스크립트 61개는 `dist/drawing-wizard.js` 하나(`type=module`)로, 그 앞에 함께 싣던 남의 스크립트(konva · 알림 · AS 방 · fix-send …)는 옛 차례를 지킨다. 바꿀 자리는 진행 글 '화면을 켤 때 바꿀 자리'에 있다.
- `#dws-root` 에 `data-head-url="{{ asset_url('js/drawing/part-head.json') }}"` 을 넣는다.
- `foms/areas/drawing_wizard/routes/page.py` 가 새 템플릿을 부르게 한다.
- 화면 글 · data-* · id · class · 태그 차례는 한 글자도 바꾸지 않는다.
- 끝 기준에 더해: v1 · v2 · AS 도면 · 재시공 · 읽기만 되는 사람 · 공장 켬과 끔의 HTML 을 옛 view 와 글자까지 견주는 시험 `tests/areas/drawing_wizard/test_same_w11_html.py`. 크로미움으로 새 마법사를 열어 콘솔 오류 0, 그리기 하나 · 글 하나 · 저장까지 옛것과 같은 요청을 보내는지 본다.
- 스타일은 옛 화면이 싣던 자리에 싣는다: 옛것이 머리에서 싣던 것은 바로 열 때 머리 블록, 셸 조각이면 조각 맨 위. 옛것이 본문에서 싣던 것은 본문.
- (w11b 가 넘김) `templates/drawing/wizard.html` 머리에서 싣는 CSS(옛 차례 그대로): ① `dist/drawing-wizard.css` ② v2 면 `dist/drawing-wizard-v2.css` ③ `wizard_config.as_drawing` 이면 `dist/drawing-wizard-as.css` ④ `wizard_config.factory` 면 `css/components/foms-factory-chip.css` 다음 `dist/drawing-base-sheet-factory.css` ⑤ `save_send.hotfix_stage` 면 `dist/drawing-base-workbench-fix.css` ⑥ 그리고 `can_set_factory` 면 ④를 안 실었을 때 ④의 두 줄 먼저, 그다음 `dist/drawing-base-hotfix-factory-pick.css` ⑦ `foms-drawing-alert.css` · `foms-urgent-alert.css` 는 그대로. 옛 링크 글자를 보는 시험: `test_drawing_review_memo.py`, `test_drawing_wizard_v2_{paper_ux,right_ux,size,ui}.py`.
- (w5h 가 넘김) 싣는 스크립트: ① `vendor/konva.min.js` 는 지금처럼 `defer` 로 먼저. ② `<script type="module">` 로 **`drawing-wizard` 보다 앞에**: `dist/drawing-base-as-room-push.js`(`as_drawing`) · `dist/drawing-base-sheet-factory.js`(`factory.can_set`) · `dist/drawing-base-fix-send.js`(`save_send.hotfix_stage`) · `dist/drawing-base-hotfix-factory-pick.js`(`hotfix_stage` 이고 `can_set_factory`. 뒤에 실으면 저장 창이 닫힐 수 있다). ③ `dist/drawing-wizard.js` 는 늘. 옛 `part-ai.js` 부터 `v2-shell.js` 까지와 `wizard-alert-bridge.js` 를 대신한다. socket.io 와 `js/foms/` 알림 스크립트는 그대로. ④ `data-head-url`(`part-head.json` 주소)은 새 스크립트 태그에 꼭 남긴다. 새 묶음이 옛 요소에서 이 값을 어떻게 찾는지(`frontend/drawing_wizard/part/ai.ts`) 보고 맞춘다.
- v2 조각 템플릿이 v1 에서는 실리지 않는지, 스크립트가 찾는 id 가 새 템플릿에 모두 있는지 `frontend/drawing_wizard` 의 `byId`/`getElementById` 이름으로 한 번 센다.

## 일꾼 메모 w11b

w11b: 표·분할·CSS 생성 끝(R19-w11.json, scratchpad/w11b_table.py). 다음: 설명글 다듬기(w11b_dump.py → edit), !important noqa, entries.json, same_css, clean_area, 빌드, 크로미움, 시험
시험 연결 끝(281 passed 옛/새). 남은 일: 보고

## w11b: 마법사 CSS
몫(옛 → 새): `static/css/contexts/drawing/{wizard(3,020줄),wizard-v2(870),wizard-as(143),sheet-factory(165)}.css` → `frontend/drawing_wizard/css/`. 옮기는 도구 `tools/qa/move_css.py` · 견주는 도구 `same_css.py`(쓰는 법 `docs/plans/areas/tool-templates.md` 와 도구 맨 위 글). 표 `tools/qa/moves/drawing/R19-w11.json`(w11a 도 함께 쓰는 표라 `css` 몫만 적는다), 까닭 `R19-w11.by_hand.json`. 끝난 본보기: 표 `R19-x2.json`, `frontend/drawing_base/css/workbench-fix.css`(@import 로 나눈 것).
- 파일 하나 300줄 안쪽으로 뜻대로 나눠 `css/wizard.css` 가 @import 로 옛 차례 그대로 부른다. **규칙의 차례 · 선택자 · 선언을 바꾸지 않는다**(차례가 곧 우선순위다). 화면이 넓은 규칙과 좁은 규칙(@media)이 섞여 있으면 옛 자리에 그대로 둔다. 파일 이름은 하는 일로(`appbar.css` · `tabs.css` · `stage.css` …). `wizard-v2.css` · `wizard-as.css` · `sheet-factory.css` 도 각각 한 묶음(`drawing-wizard-v2.css` · `drawing-wizard-as.css` · `drawing-wizard-sheet-factory.css`)이고 기본은 `drawing-wizard.css` 다.
- `sheet-factory.css` 는 상세 화면도 쓴다. 상세는 아직 옛 파일을 부르니 그대로 두고, 둘이 함께 쓸 것이면 `frontend/drawing_base/css/sheet-factory.css`(`drawing-base-sheet-factory.css`)에 두는 것이 맞는지 grep 으로 보고 정해 까닭을 적는다.
- `!important` 넷은 마법사 문서에서 셸이 돌지 않으면(문서를 따로 연다) 떼도 되는지 선택자 무게로 확인하고, 이기고 지는 것이 달라질 수 있으면 `/* noqa: FOMS1 — 까닭 */` 으로 남긴다.
- 설명글의 날짜 · 작업 번호 · 사람 · 어려운 말은 지우고, 왜 그런지만 쉬운 말로 짧게 남긴다.
- `frontend/drawing_wizard/entries.json` 의 `styles` 에 적는다(파일이 없으면 만든다. `shared` · `screens` 는 w5h 가 넣는다).
- 끝 기준: `same_css.py` 에 까닭 없는 다름 · 없어짐 · 차례만 다름 0, `clean_area.py drawing_wizard` 에 CSS 걸림 0, `npm run build`, 크로미움이 읽은 펼친 규칙(cssText)이 옛 파일과 차례까지 같은지 보는 확인 한 번(결과 원문을 보고에).
- 옛 CSS 파일을 글자로 읽는 시험은 `tests/support/drawing_wizard_paths.py` 를 거쳐 새 갈래에서 새 파일을 읽게 한다(확인을 느슨하게 하지 않는다). 새 갈래로는 템플릿이 바뀐 뒤에야 다 돌 수 있으니, 글자만 읽는 시험부터 한다.
- 스타일은 옛 화면이 싣던 자리에 싣는다: 옛것이 머리에서 싣던 것은 바로 열 때 머리 블록, 셸 조각이면 조각 맨 위. 옛것이 본문에서 싣던 것은 본문.

## 일꾼 메모 w5a

시작: 사본 88532918b 확인
types.ts · konva.d.ts 씀, 아직 tsc 전
config state rules els 고침(파이썬 치환), 남은 것 text-runs saved-shape history, 도우미 old-wizard.ts
일곱 파일 모두 고침(+raw-types.ts). tsc 와 견주기 시험 · old-wizard.ts 남음
도우미 · 타입 됨: tests/frontend/drawing_wizard/old-wizard.ts(+fake-brush.ts · page-html.ts), core/types.ts · raw-types.ts · konva.d.ts · els.ts. tsc 깨끗, 도우미 시험 7개 통과. 남음: 견주기 시험 · 틀린 사본 · clean_area · build
견주기 시험 다섯 개(core-*.test.ts) 씀. 돌려 보고 고치는 중
견주기 시험 26개 통과. 틀린 사본 · clean_area · build 돌리는 중
모두 끝. 보고만 남음

## w5a: 바닥 — 설정 · 상태 · 타입 · 저장 모양
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `core/{config,state,rules,els,text-runs,saved-shape,history}.ts`(780줄 안팎)와 새로 쓰는 둘:
- `core/types.ts`: 다른 묶음이 모두 쓰는 타입. 시트 · 물체 여섯 종류(글 · 그림 · 네모 · 원 · 화살표 · 선 · 펜) · 양식 · 표 자리 · 설정(`CONFIG`) · 고른 것 · 되돌리기 한 칸. 옛 코드와 서버(`foms/areas/drawing_wizard/schemas` · `service`)가 실제로 쓰는 칸만 적는다. Konva 타입 선언(`core/konva.d.ts`)은 몸통 전체(`grep -rhoE "Konva\.[A-Z]\w+" frontend/drawing_wizard`)와 노드에 부르는 함수를 훑어 쓰는 것만 적는다(`tsconfig.json` 은 못 고친다. `static/vendor/konva.min.js` 가 전역 `Konva` 를 준다).
- `tests/frontend/drawing_wizard/old-wizard.ts`: 옛 `static/js/drawing/wizard.js` 를 글로 읽어, 감싼 함수가 끝나기 바로 앞에 '이름으로 안쪽 함수와 변수를 꺼내고 넣는' 한 줄을 끼워 돌리는 도우미. 옛 파일은 고치지 않는다. 화면 뼈대(`templates/drawing/wizard.html` 이 그리는 것에서 필요한 요소)와 Konva(진짜 `static/vendor/konva.min.js` 가 happy-dom 에서 도는지 먼저 보고, 안 되면 2d 붓만 가짜로)와 서버 답을 준비한다. 다른 일꾼 여덟이 모두 쓰니 **이것과 types.ts 를 먼저 끝내고 메모에 '도우미 · 타입 됨' 이라고 적는다.** 쓰는 법은 파일 맨 위에 다섯 줄로.
`root` 가 없을 때(`#dws-root` 없음) 옛 코드는 바로 끝났다. 새 코드도 오류 없이 끝나야 한다: `config.ts` 는 멈추지 않고, 시작하지 않는 것은 `main.ts` 가 정한다.
`els.ts` 의 `cacheDom` 은 82줄이라 나눈다. 저장 모양 함수는 이 파일 안에서만 나누고 칸 차례와 빼는 조건을 바꾸지 않는다.

## 일꾼 메모 w5b

stage 됨 (konvaStage · konvaLayer · transformer 는 | null, 새로 내놓은 것: watchShift · syncAltCopyCursor)
일곱 파일 타입 · 나누기 됨, divider-move.ts 새로. 다음: 시험(core-form/logo/table/new-sheet/nodes/stage .test.ts) → 틀린 사본 → build → by_hand
시험 both-wizards · core-form · logo · table · new-sheet · nodes 씀. 남은 것 core-stage.test.ts
시험 여섯 초록. 틀린 사본 목록 /tmp/r19-w5b-wrong.json → 결과 /tmp/r19-w5b-wrong.txt, 다음 build · by_hand
by_hand 씀. 남은 것: 틀린 사본 결과 · 전체 시험 · build · 보고
틀린 사본 끝(남은 놓침은 결과가 같은 것뿐). 남은 것: 전체 시험 · build · 보고
모두 끝, 보고만 남음

## w5b: 양식과 그림 판
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| b 양식과 그림 판 | form 174 · logo 78 · form-layout 283 · new-sheet 132 · nodes 213 · stage 244 · node-size 92 | passthroughToForm(24/11) · commitDividerMove(22/12) · moveBomRowTop(23/11) · bomObjBox(12/15) · flippedImageSource(15/15) · wireNode 안쪽(8/11) · commitNode(60/14) |

- `stage.ts` 를 가장 먼저 고친다: `konvaStage` · `konvaLayer` · `transformer` 를 `Konva.Stage | null` 꼴로 적는다(다른 조각의 Konva 오류가 거의 여기서 나온다). 끝나면 메모에 "stage 됨" 이라고 적는다.

## 일꾼 메모 w5c

사고: 첫 명령에서 npm ci 가 /home/user/FOMS 에서 돌았다(06:41:36 무렵, node_modules 새로 깔림, 그때 그곳 vitest 12471 이 돌고 있었음). 보고할 것
w8a/w5g wrong_copies 가 주 폴더 node_modules 를 씀: 06:41:36~38 결과는 가짜 '잡음'일 수 있음(보고). 사본 node_modules 는 주 폴더 링크 -> 여기서 npm ci 절대 금지
읽기 끝. 여섯 파일 타입 달고 고쳐 쓰는 중(selection·align·mini-toolbar·object-actions·clipboard·menus). 다음: tsc·measure(/tmp/r19-w9b-measure.mjs)·시험 core-select/core-edit.test.ts·틀린 사본·build·by_hand
여섯 파일 타입·나누기 됨(tsc 0, measure 0, clean 0). both-wizards 에 파일 다섯 더함. 시험 core-select.test.ts · core-edit.test.ts 쓰는 중
시험 둘 씀. 다음: 틀린 사본 /tmp/r19-w5c-wrong.json → 결과 /tmp/r19-w5c-wrong.txt, build, by_hand, 보고
틀린 사본 둘째 판 /tmp/r19-w5c-wrong2.txt 도는 중(첫 판에서 놓친 것 시험 더함)
by_hand·build·clean 됨. 남은 것 보고

## w5c: 고르기와 고치기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| c 고르기와 고치기 | selection 226 · align 144 · mini-toolbar 109 · object-actions 172 · clipboard 151 · menus 102 | applySelection(48/14) · startMarqueeSelect(57/3) · syncImageToolbar(22/14) · reorderSelected(29/17) |
- `armEyedrop` 을 내보낸다. 시험 도우미 `tests/frontend/drawing_wizard/both-wizards.ts`(옛것과 새것을 함께 띄움)를 쓴다. 바닥 판 · 노드 · 양식(`stage` `nodes` `form` `form-layout` `node-size`)은 타입이 달렸다.

## 일꾼 메모 w5d

07:06 시작, 글 읽음
07:08 아홉 파일 다 읽음. 지금부터 타입 달며 다시 씀(measure=/tmp/r19-w9b-measure.mjs)
07:11 아홉 파일 다시 씀 + clipboard·sheet-png 단언 걷음. 다음 tsc·measure·시험(core-draw/core-text/core-image .test.ts)
07:12 tsc·measure·clean 0. 시험 쓰는 중: both-wizards 에 파일 더함
07:13 draw-kit.ts·draw-shape.test.ts 씀(16/17). 다음 draw-text, draw-image
글·그림 시험 다 씀(draw- 37개 통과). 다음 틀린 사본 1회
까닭 · 표 만듦. 틀린 사본 돌리는 중(shape→text→image)
놓친 것 시험 더함(42개 통과). 마무리 확인 중
끝. 보고만 남음

## w5d: 그리기 · 글 · 그림 넣기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| d 그리기 · 글 · 그림 넣기 | tool-mode 105 · pointer 75 · shape-draw 111 · pen-draw 171 · text-edit 222 · edit-toolbar 106 · preset-menu 130 · image-add 199 · image-trim 84 | onStageMouseDown(45/23) · onStagePointerDown(17/17) · startPenStroke(60/5) · startEditText(110/12, 안의 commit 39/11) · bindCanvasDnd(55/2) · applyImageCrop(21/11) · image-trim 55줄 안쪽(25/18) |
- `armEyedrop` 을 내보낸다. 시험 도우미 `tests/frontend/drawing_wizard/both-wizards.ts`(옛것과 새것을 함께 띄움)를 쓴다. 바닥 판 · 노드 · 양식(`stage` `nodes` `form` `form-layout` `node-size`)은 타입이 달렸다.
- (w5g 가 넘김) `commitActiveEdit` 에 타입이 달리면 `sheet-png.ts` 의 `finishTyping` 단언을 뗀다.
- (w5c 가 넘김) `text-edit.ts` 의 `editCtx` 에 타입이 달리면 `clipboard.ts` 의 `(editCtx as { area: HTMLElement } | null)!` 을 걷어 낸다.

## 일꾼 메모 w5e

w5e: 읽기 끝. 일곱 파일(part-label·memory·pick·arrange·split·calc-panel·side-lists) 새로 쓰는 중. 다음: tsc → measure(/tmp/r19-w9b-measure.mjs) → clean → 시험 side-*.test.ts → by_hand/table → 틀린 사본 → build
part-arrange·split 새로 씀. 다음 calc-panel·side-lists
일곱 다 씀. tsc 한 줄·재기 셋 고치는 중
tsc·재기·clean 깨끗. 이웃 시험 돌리는 중
이웃 시험: save-kit.ts 에 labelsChanged 한 줄 더함. draw-image 2개는 window 비우기 탓(FomsV2Slots 빼기·/static/ 요청 거르기 제안). save-save '자동 저장…때' 1개 보는 중
/tmp/r19-w5e-draw-image.patch = w5d 시험 고칠 것(확인함, 적용은 안 함). save-save '자동 저장…때' 는 startDrawShape 인자 바뀐 탓(w5d), 내 것 아님. 다음: side-kit.ts+side-*.test.ts 쓰기
side-kit.ts·side-lists.test.ts 씀(돌리는 중), both-wizards newFiles 에 다섯 더함
side-lists.test 통과 확인 뒤 side-names(종류·기억·숫자키)·side-arrange·side-split·side-calc 쓰기
side-names.test 씀. 다음 side-arrange·side-split·side-calc
side-arrange·side-calc 통과. 다음: 틀린 사본 → by_hand/table → same_script → build → clean
틀린 사본 도는 중(/tmp/r19-w5e-w{l,n,a}.txt). 그동안 by_hand/table
by_hand·table 씀. 남은 것: 틀린 사본 결과, build, clean, 마지막 시험, 보고
tsc·재기·clean·build 깨끗. 틀린 사본 결과만 기다린 뒤 전체 시험 1번 → 보고
놓친 것 시험 더함(27개 통과). 놓친 것만 다시 확인 중 → 전체 시험 → 보고

## w5e: 그림 종류 · 자동 배치 · 왼쪽 목록
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| e 그림 종류 · 자동 배치 · 왼쪽 목록 | part-label 150 · part-memory 125 · part-pick 200 · part-arrange 187 · part-split 125 · calc-panel 57 · side-lists 251 | finishPartBatch(15/11) · partProgress(17/18) · part-label 119줄 안쪽(15/15) · latePartName(13/12) · part-arrange 71줄 안쪽(9/13) · autoArrangeImages(16/13) · onBomPanelOpenChange(22/13) |
- (w5c 가 넘김) `core/part-label.ts` 의 `partHint` 를 아무도 안 부르면 지운다.
- (w8b 가 넘김) `core/part-arrange.ts` 186줄: `import { MOVE_TOL } from '../v2/slots'` 뒤 `tol = UI === 'v2' ? MOVE_TOL : 1`.
- (w10a 가 넘김) `core/calc-panel.ts`: `import { init, roomPlan } from '../bom/panel'`, `host && init({…})` 그대로. 시작은 `initBomPanel` 이 부른다.

## 일꾼 메모 w5f

시작: 세 글 읽음, 코드 쓰는 중(9파일 한꺼번에)
코드 9파일 씀, tsc 0 · clean 0(끝 확인). 다음: save-kit nameNewFiles 지우기, 새 시험 sheet-tabs/pending/status(tests/frontend/drawing_wizard/tabs-*.test.ts), by_hand
도우미 정리 끝, 기존 시험 539/540(step17만 빨강). 새 시험 sheet-tabs · sheet-pending · sheet-status 쓰는 중
새 시험 셋 고침(sheet-status: 45초 넘지 않게). 다음: 틀린 사본, by_hand, 길이 재기, build
by_hand 씀. 틀린 사본 71개 도는 중(/tmp/r19-w5f-wrong.txt)
틀린 사본 끝, 놓친 것 살피는 중
틀린 사본 다시: 9/9 잡음(남은 8곳은 결과가 같은 자리). 남음: clean_area, tsc, build, 구역 시험 전체, 보고
끝. 보고만 남음

## w5f: 시트와 저장 상태
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| f 시트와 저장 상태 | tabs 217 · tab-delete 106 · pending 180 · toast 74 · save-status 73 · server 60 · backup 100 · core-events 18 · review 81 | renderPending(55/8) · deletePending 안쪽(16/11) · reviewLook(17/14) |
- (w5g 가 넘김) `toast.ts` · `save-status.ts` · `pending.ts` 의 `window.FomsSaveStatus` / `FomsWizardToast` 를 import 로 바꾼다. 그 뒤 시험 도우미 `save-kit.ts` 의 `nameNewFiles` 를 지우고, `toast` 의 둘째 인자는 선택으로 해서 `, undefined` 를 뗀다. 서버 답 타입은 `core/answer.ts`, 창 여닫기는 `core/dialog.ts`.
- (w5c 가 넘김) `emitCore` 의 둘째 값도 선택으로 하고 `, undefined` 를 뺀다. `both-wizards.ts` 가 싣는 옛 `wizard-toast.js` 줄도 지운다.
- (w10b 가 넘김) import 로 바꿀 자리: `core/pending.ts`(89-92, 135, 154), `core/save-status.ts`(32, 36), `core/toast.ts`(15, 16, 32), `core/tabs.ts`(27)의 `window.FomsSaveStatus` · `FomsWizardToast` · `FomsWizardChrome`. `core/konva.d.ts` 의 `Stage` 에 `container(): HTMLElement;` 를 넣고 `image/crop.ts` `placeBar` 의 덧댄 타입을 지운다.
- (w10a 가 넘김) `core/review.ts`: `bom: { parseBom, compare }` 는 `../bom/compare`, `check`·`note`·`off` 는 `../review/memo`, `show`·`hide` 는 `../review/card`, `toggle` 은 `../bom/panel`. 타입 `ReviewContext`·`ReviewMemo`·`ReviewGroup`.

## 일꾼 메모 w5g

시작: 세 글 읽음
계획: 새 파일 core/answer.ts(답 타입+savedAnswer) core/dialog.ts(창 열고 닫기). save/status·blank·ids·send·frame/toast 는 import. toast(글, undefined) 관례 유지.
코드 7파일 + answer.ts · dialog.ts 다 씀, tsc 0 · 재기 0 · clean 0. 남은 일: 시험(tests/frontend/drawing_wizard/save-kit.ts + save-*.test.ts) · 틀린 사본 · by_hand.json · build · 보고
save-kit · save-load · save-save 시험 통과(20). 다음 save-export · save-versions · save-room
시험 55 통과. 틀린 사본 /tmp/r19-w5g-wrong-*.json 돌리는 중, 결과 /tmp/r19-w5g-wrong.txt

## w5g: 불러오기 · 저장 · 내보내기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| g 불러오기 · 저장 · 내보내기 | load 153 · save 255 · sheet-png 201 · export 102 · export-folder 162 · versions 119 · room-push 123 | load(86/2, 안쪽 82/20) · save(102/16, 안쪽 61/14) · tickAutosave(9/14) · saveAll(68/10, 안쪽 38/11) · restoreVersion 안쪽(24/12) · pushDrawingRoom(51/3) |

- `load.ts` · `save.ts` 의 `window.FomsSheetIds` 는 `sheet/ids.ts` 의 `splitDupIds` 를 import 하는 것으로 바꾼다. `core/saved-shape.ts` 의 좁은 단언 세 곳도 타입이 달렸으면 뗀다.

## 일꾼 메모 w5h

시작: 글 세 개 읽음, 옛 wireStatic · 새 이름 파악함. 다음: core/* 7파일 다시 쓰기 → main.ts → entries → 시험 wire-*.test.ts → 크로미움
코드 다 씀: autofill core wire-keys wire-paste wire-view wire-buttons wire-minibar(새) start main(새) entries. 남은 일: 시험(wire-*.test.ts, runNew→main), 크로미움, by_hand/table json
runNew 를 main 으로 바꾸니 37개 빨강(고치는 중), tests listeners.ts wire-listeners.test.ts wire-kit.ts 씀
듣기 수 시험 통과(8). sameInBoth/save-kit 의 runOld 는 rest:true 로. 남은 빨강 5파일(core-stage draw-image save-export side-lists side-names) 고치는 중; 가짜를 새 코드에서 다시 켜던 줄이 까닭
빨간 다섯 파일 다 고침(가짜는 main 전에 끼움). 다음: wire-listeners hotfix 갈래 · CNT 지우기 → 견주기 시험 → 크로미움 → json
wire-keys.test.ts 씀(12 중 11 초록). wire-kit: sameWork/watcher/reset. 다음 wire-work.test.ts(단추 · 붙이기 · 끌기 · 자동채움 · 창구), wire-start.test.ts
wire-buttons.test.ts 10 초록. 쓰는 중: wire-paste-view.test.ts, wire-core.test.ts, wire-start.test.ts. (전체 시험은 내가 멈춤 → 끝에 다시)
wire-paste/view/core/start 시험 다 초록. 전체 시험 도는 중(/tmp/r19-w5h-full.txt). 다음: 크로미움(/tmp/r19-w5h-browser.mjs), measure, 틀린 사본, json 둘
크로미움: 옛/새 v1 v2 AS 같은 그림(픽셀 차이 없음), html2canvas CDN 만 막혀 콘솔 2줄. 
by_hand/table json 씀. 틀린 사본 목록 /tmp/r19-w5h-wrong-*.json 돌리는 중
틀린 사본 1차: 놓친 것 메움, 2차(/tmp/r19-w5h-wrong2.txt) + 전체 시험 뒤에서 도는 중. 끝나면 보고
3차 틀린 사본(/tmp/r19-w5h-wrong3.txt) 뒤에서. 끝나면 전체 시험 확인 후 보고만 남음
다 끝남. 보고만

## w5h: 이어 붙이기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫은 `core/` 의 아래 파일이다.
| h 이어 붙이기 | autofill 141 · core 154 · wire-keys 153 · wire-paste 75 · wire-view 169 · wire-buttons 52 · start 37 | exposeCore(72/1) · onKeyDown(125/155) · onPaste(40/33) · onCopyCut(13/15) · wirePan(55/1) · wireTouchNav(76/2, 안의 onMove 21/11) · **wireStatic 은 새로 쓴다** |

- `runNew()`(`tests/frontend/drawing_wizard/new-wizard.ts`)가 `main.ts` 를 부르게 바꾼다. 옛 `init` 차례: cacheDom → (Konva 없으면 알리고 끝) → createKonva → (v1 만) cacheLayoutEls · buildDividers → wireStatic → exposeCore → load → loadUserPresets → 자동 저장 타이머 → loadSavedDirHandle

- 바깥이 찾는 이름을 내놓는다: `FomsBlankSheet`(`sheet/blank.ts`, `frontend/drawing_base/fix/hotfix-factory-pick.ts` 가 `ask` 로 `keep` 을 묻는다. 옛 상세 화면 스크립트가 읽는지도 본다).

w5b 가 알린 것: `watchShift()` 를 `init` 보다 먼저 → `createKonva()` → v1 만 `cacheLayoutEls()` · `buildDividers()`. 단추 잇기: Alt 글쇠와 창 blur 는 `syncAltCopyCursor`, 글자 크기 단추는 `bumpCellFont(-1)` · `bumpCellFont(1)`, 표 되돌리기는 `resetTableLayout`. 임시로 적은 줄(다른 조각에 타입이 달리면 지울 것): `toast(글, undefined)`(stage · form · form-layout · new-sheet), `emitCore('render', undefined)`(nodes), `startEditText(…, undefined)`(nodes · new-sheet), `nodeById` · `logoOptions` · `defaults` 의 타입을 다시 적은 줄(stage · new-sheet · logo). 시험 도우미 both-wizards.ts 의 `wizard-chrome.js` 줄도 본다. 스포이트를 켜는 단추까지 옛것과 견준다.
- (w5g 가 넘김) 시작할 때 옛 차례대로 `load()`, `setInterval(tickAutosave, AUTOSAVE_INTERVAL_MS)`, `loadSavedDirHandle()`(이미 `start.ts` 가 부름). 저장 단추는 `openSaveSend('one' | 'all')` 이 거짓일 때 `save()` / `saveAll()`. 나머지 단추: `exportPng` · `exportAll` · `changeExportDir` · `openVersionDialog` · `closeVersionDialog`. 도면방 단추는 `() => { pushDrawingRoom(); }` 로 감싼다.
- (w8a 가 넘김) 새 종이의 시작 차례: `check.init(api)` 는 `left.init` 끝에서, `text.init(api)` 는 shell 에서 chrome → left → right 다음. `core/part-arrange.ts` 의 `window.FomsV2Slots ? MOVE_TOL : 1` 은 화면이 v2 인지로 가른다. `init` 이 받는 `api.core` 에 실제 몸통을 내놓는다.
- (w10b 가 넘김) main.ts 시작 차례: ① 마법사 `init`(그 안 `wireStatic` 에서 `initToolsMenu({ toggleMenu, closeMenus })` → appbar 의 `init({ closeMenus })`, 그 뒤 `watchLayout(…)`) ② `initAs(core)` ③ `initFactory(core)` ④ `initSaveSend(core)`(빼먹으면 저장 창이 안 뜬다) ⑤ `initCrop(core)` ⑥ `initUiSwitch(core)` ⑦ V2 틀(V2 화면일 때) ⑧ `connect()`(`frame/alert-bridge`). 각 init 은 한 번만. 옛것은 스크립트가 따로라 하나가 멈춰도 다음 것이 돌았으니, 새것도 하나가 던지면 콘솔에 남기고 다음을 부른다.
- `drawing_base/fix/hotfix-factory-pick.ts` 가 `ask('FomsWizardCore')` · `ask('FomsBlankSheet')` 로 찾으니 둘 다 `offer` 한다.
- (w8b 가 넘김) `main.ts`: `import { init as initV2 } from './v2/shell'`, core 준비 뒤 `if (UI === 'v2') initV2(core);` 를 화면을 열 때 한 번만 부른다(옛 `window.FomsV2` 있으면 멈추던 막음은 새 init 에 없다). `core/core.ts` 의 `exposeCore()` 가 다는 객체를 `V2Core`(`v2/core-types.ts`) 타입으로 내놓는다.
- (w5d 가 넘김) 시작 때 이을 것: `setPenMode` · `setPenColor` · `setPenWidth` · `setHiColor` · `setHiWidth` · `applyEditColor` · `renderPresetMenu` · `renderEditPresetMenu` · `trimSelectedImage`, 그리고 `bindCanvasDnd` 를 한 번. `image-add.ts` 의 `partUploadSeq` · `photoDragMap` 단언은 w5e 가 끝났으니 걷는다.
- (w5e 가 넘김) `wireStatic` 에 옛 차례대로(괄호는 옛 wizard.js 줄): [자동 배치] → `autoArrangeImages(false)`(6400) · `initBomPanel()`(6401) · `els.productToggle` → `toggleProducts`(6421) · `els.panelBtn` → `toggleDrawer`(6423) · `els.productsBackdrop` → `closeDrawer`(6424) · `els.photosToggle` → `togglePhotos`(6426) · `initPartSelect()`(6570, 글쇠 듣기보다 앞. 딱지와 기억도 여기서 켜진다). `core.ts` 의 `v2SplitSheet` 는 `part-split.ts` 의 `splitForm(s)` · `linkSplit(snap, moved, made)` 를 쓰고, 남은 `window.FomsPart*` 묻기는 import 로 바꾼다. 시험 도우미 `side-kit.ts` 의 `giveBom` 은 필요 없어졌으면 지운다.
- (w5f 가 넘김) 단추에 이을 것: `exitWizard` · `addSheet` · `restoreBackup` · `discardBackup` · `togglePending`, 전달본 지우기는 `confirmDeleteQueued(이름)` 이 참이면 `deletePending(cs.id)`. 화면을 떠날 때 묻는 조건은 `wiz.dirty && !leaving`. `ready` 사건은 듣는 곳이 없다. 창구 객체를 넘기는 줄은 `CoreNews` 에 맞지 않으니 정리한다.

## 일꾼 메모 w8a

w8a 시작: 파일 8개 모두 읽음. 긴 함수: layout putBig/band/column/score/compute, plan build/follow, slots group/title, text moved, check choices/point/render. hero(w8b)는 window.FomsV2* 를 부름. 재는 도구 /tmp/r19-w8a-measure.mjs
types/pack/layout/fill/slots 다 씀(tsc 통과). 남음: plan size text check, 시험, 틀린 사본, by_hand, table
plan size text check 도 씀. 다음: 시험 tests/frontend/drawing_wizard/v2-*.test.ts
시험 다섯(v2-slots layout plan screen check) 씀, 226 통과 · 빌드 0. 틀린 사본 도는 중 /tmp/r19-w8a-w{r,p,l}.txt. 남은 것: by_hand · table · 보고
다 끝냄. 보고만 남음

## w8a: 새 종이(v2) — 셈과 배치
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/v2/{layout,pack,plan,slots,size,text,fill,check}.ts`(옛 `static/js/drawing/v2-*.js`). 몸통은 `core/core.ts` 의 `core` 로만 부른다. 다른 v2 파일(w8b 몫)의 이름은 import 만 한다. 타입은 `core/types.ts` 를 읽어 쓰고, 없는 것은 `v2/types.ts` 를 새로 만들어 두고 w8b 에게 줄 것으로 보고한다. 배치 셈은 자료를 많이 만들어 옛것과 숫자까지 견준다.

## 일꾼 메모 w8b

06:52 시작
06:56 다 읽음. 함께 쓰는 것은 v2/parts.ts, 타입은 types.ts 에 더함. 쓰는 차례: types parts hero notes paper chrome left right shell → 시험
06:58 types parts hero notes paper chrome left 씀. 남음 right shell, tsc
07:00 일곱 파일 모두 씀. tsc 고치는 중 → 시험
07:06 구현 끝(tsc·재기 깨끗, 파일 나눔 core-types/guess/reasons/parts). 시험 쓰는 중
07:14 시험 5벌 씀(v2-shell/hero/panels/notes/chrome). 남음 틀린 사본·build·표·까닭
07:27 틀린 사본 파일별로 도는 중. 끝나면 build · 전체 v2 시험 · 보고
07:37 옛 스크립트는 두 번 읽히면 멈춰서 난 실패였다. 시험을 시트마다 새로 읽게 고침. 틀린 사본 다시
07:45 마지막 확인 모두 끝. 보고

## w8b: 새 종이(v2) — 그리는 화면
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/v2/{chrome,hero,left,right,notes,paper,shell}.ts`(옛 `static/js/drawing/v2-*.js`). 앞일은 w8a(셈과 배치, `v2/types.ts`)다. 만든 요소는 옛것과 태그 · 속성 · 글 · 차례까지 같은지 견준다. `shell.ts` 의 바로 도는 줄은 `init…()` 으로 내놓는다.

## 일꾼 메모 w9a

시작: 글 읽음
types/raw-types/konva.d 는 w5a 것 복사(돌려주지 않음). 계획: 흰 바탕에 줄여 그리기 도우미 part/pixels.ts 새로(네 곳이 같이 씀, textsize 도 쓰라고 보고), window.FomsPart* → import, data-head-url 은 문서에서 읽음, 붙여 둔 값(_dwsInk·_dwsPb·_fw)은 WeakMap/객체로
ai pair pixels 고침
badge-spot memory 고침
badges status 고침(파이썬 치환 w9a/edit*.py 은 다시 돌리지 말 것)
badge-text.ts 로 글 부분을 떼어 냄(300줄 기준). 다음: 견주기 시험 kinds-*.test.ts
part-kit.ts · part-words · part-spot 시험 통과. 남음 part-ai · part-memory · part-badges 시험, 틀린 사본, by_hand
part-badges.test.ts · part-outside.ts 씀
시험 51 통과, clean_area 걸림 0. 지금: 틀린 사본 /tmp/r19-w9a-wrong.json
by_hand=/tmp/r19-w9a-by_hand.json, 표=/tmp/r19-w9a-table.json 만듦
끝: 보고만 남음

## w9a: 그림 종류 — AI · 딱지 · 기억
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/part/{ai,badges,badge-spot,memory,pair,status}.ts`(옛 `static/js/drawing/part-*.js`). 몸통(`core/*`)은 부르지 않는다.
- `core/types.ts` 는 w5a 가 쓰는 중이다(`/tmp/r19-w5a/frontend/drawing_wizard/core/types.ts` 를 읽어 쓴다. 고치지 않고, 필요한 칸은 보고에 적는다). 네 사본에 복사해 두고 쓰되 돌려줄 파일은 아니다.
- 바깥에서 모델 · 스크립트를 받는 자리(`ai.ts`)는 주소와 받는 때를 그대로 두고, 시험에서는 가짜로 막는다.
- 옛 파일이 내놓던 이름은 이미 `export` 했다. 객체 안에 바로 적은 함수는 함수로 꺼내 내놓는다.

## 일꾼 메모 w9b

시작: 글 읽음
pack layout(-groups) split textsize blank ids smooth zoom-sharp el.ts 씀(edit.py 다시 돌리지 말 것). 남음 arrange, 시험
arrange.ts 씀(edit2,3 다시 돌리지 말 것). 남음 시험·틀린사본·by_hand·표
layout-kit.ts part-layout.test.ts 씀. 남음: part-arrange, textsize+sheet, image 시험, 틀린사본, by_hand, 표
시험 네 파일 다 씀. 남음: 틀린사본(/tmp/r19-w9b-wrong.json), by_hand, 표, build, clean_area
틀린사본 1차 66/77. 놓친 것 시험 더함(일부는 같은 뜻: 똑같은 칸 뒤의 것, 낮은 줄 까닭)

## w9b: 그림 종류 — 자동 배치 · 나누기 · 글자 크기
`jobs/wiz-common.md` 를 먼저 읽는다. 몫: `frontend/drawing_wizard/part/{arrange,layout,pack,split,textsize}.ts` 와 `sheet/{blank,ids}.ts` · `image/{smooth,zoom-sharp}.ts`(옛 `static/js/drawing/part-*.js` 따위). 몸통(`core/*`)은 부르지 않는다. 나머지는 w9a 와 같다: 타입은 `core/types.ts` 를 읽어 쓰고 고치지 않는다. 배치 셈은 자료를 많이 만들어 옛것과 숫자까지 견준다.

## wbehave 메모
- 돌리기: bash /tmp/wz-run.sh <묶음> '<장면,*>' ; 짧게 보기: bash /tmp/wz-look.sh <묶음>
- 파일: tools/qa/behave/drawing_wizard{,_desk,_board,_sheets,_pictures,_saving,_slots,_people}.py (모두 씀, ruff 깨끗)
- 됨(옛것끼리 못 누름 0 · 다름 0): draw_shapes v1/v2, write_text v1/v2, pen_and_eraser v1/v2, copy_and_paste v1/v2, pick_and_move_v1, presets_v1
- 확인 중(sheets1): pick_*, write_text_v2, fill_*, table_look, add_*, zoom_*, bom_*
- 아직 안 돌림: pictures, slots, saving, people
- 됨 더하기: pick_and_move v1/v2, pick_many v1/v2, table_look_v1, fill_cells, fill_from_order, add_and_drop_sheets v1/v2, zoom_and_help v1/v2, start_from_nothing_v1, crop_and_turn v1/v2, measure_photos v1/v2
- 여러 장을 한꺼번에 올리면 답 온 차례로 놓여 날마다 달랐음 -> 한 장씩 올라가게 멈춤(STEADY)
- 확인 칸(data-dws-check)은 화면 틀에 없음(코드만 남음). 마지막 시트는 못 지움(빈 화면은 처음 여는 주문에서만).
- 됨 더하기: bom_sums, upload_and_sort, sorted_by_ai, crowded_sheet, tidy_into_slots, sort_in_cards, notes_and_stamp, frame_and_size, more_menu, only_look(sales/viewer), by_finger(tablet/phone), look_at_finished, swap_screens, draw_for_as, copy_for_next_as
- 전달·대기함 넣기는 앞 요청과 그림이 끝난 뒤 보내게 멈춤. v2 칸 배치의 숨긴 딱지는 "안 잰 것"으로 되돌림(가린 값 하나)
- /tmp/cmp-old 에 static/dist 가 없어 나가기 뒤 작업실에서 overlay-fab.js 404 -> 옛것끼리는 --new /tmp/cmp-old 로 돌림
- 저장 장면(nine 묶음) 다시 보는 중. 남은 것: 전체 한 번, 일부러 틀린 값 확인
- 끝: 69묶음 모두 못 누름 0 · 다름 0 (한 번에 같음). 결과 /tmp/wz-b/allA~allD.txt. 일부러 틀린 값(저장 본문 키 차례) 잡힘 /tmp/wz-b/broken.txt. ruff 깨끗.
- 404 흔들림의 까닭: 시트를 그림으로 옮길 때 html2canvas 가 문서를 베끼며 치워진 대기함 그림을 다시 받음 -> 조용해진 뒤 옮기게 멈춤(drawing_wizard_steady.py)

## wbehave: 마법사를 눌러 보는 장면 `tools/qa/behave/drawing_wizard.py`
옛 마법사와 새 마법사를 같은 차례로 누르고 화면 · 요청 · 저장된 값을 견주는 장면을 쓴다. 새 템플릿은 아직 없으니 **지금은 옛것끼리**(옛 = 새) 돌려 `못 누름 0 · 다름 0` 이 되는지, 즉 장면이 정말 눌리고 늘 같은 답이 나오는지까지 한다. 새것과 견주는 것은 총괄이 뒤에 한다.
- 본보기: `tools/qa/behave/drawing_workbench.py`(꼴 그대로), 도구 `tools/qa/same_actions.py` 맨 위 글, 준비물 `tools/qa/fixtures/` 의 drawing 묶음, 실행 도우미 `/tmp/wb-run.sh`(작업실 전용이니 같은 꼴로 `/tmp/wz-run.sh` 를 만들고 결과는 `/tmp/wz-b/` 에). 옛 서버는 `/tmp/cmp-old`, 새 서버 자리는 `/tmp/cmp`(스위치 없이 켜면 옛것과 같다). 이 두 폴더의 앱 코드는 고치지 않는다.
- 주문: 31 옛 틀 · 32 새 틀 · 33 임시본 둘 · 34 보낸 뒤 임시본 하나 · 43 마법사생산 · 27~30 AS 도면. 계정은 `drawing`, 못 고치는 사람은 `sales` · `viewer`. 새 주문이 꼭 필요하면 준비물 맨 뒤에만 더하고 보고한다.
- 누를 것(옛 틀 v1 과 새 틀 v2 모두): 열기 → 칸 글 고치기 → 도형 · 글 · 펜 · 지우개 넣기 → 고르기 · 여러 개 고르기 · 줄 맞추기 · 복사 · 붙이기 · 지우기 · 되돌리기(단추와 글쇠) → 시트 더하기 · 옮기기 · 지우기 → 그림 넣기(끌어 놓기 · 올리기) · 종류 고르기 · 자동 배치 · 자르기 → 발주 리스트 칸 열고 계산 → [저장](같이 할 일 창의 갈래마다) · [일괄 저장] · 자동 저장 · 나갈 때 묻는 창 → 저장된 도면 미리보기 · 지우기 · 옛 판 불러오기 → 내보내기 → 새 화면/옛 화면 바꾸기 → AS 도면방 보내기 → 못 고치는 사람이 여는 화면. 휴대폰 · 태블릿은 서랍 · 도구 메뉴 · 두 손가락 옮기기만.
- **저장 요청 본문은 키 차례까지** 견줘지는지 확인한다(도구가 정렬해 견준다면 본문 글자를 그대로 남기는 길을 장면 안에서 만든다. 공용 도구는 고치지 않는다). 그림판(Konva)에 그린 것은 화면 글로 보이지 않으니, 저장 본문이나 `window.FomsWizardCore` 가 내놓는 값, 캔버스 그림을 함께 남긴다.
- 시각 · 임의 번호처럼 늘 달라지는 값은 도구의 방법(`--clock` 등)으로 멈춘다. 가려서 넘기지 않는다. 가려야만 하면 무엇을 왜 가렸는지 적는다.
- 한 장면은 1분 안쪽으로 작게 나눈다. 장면 이름은 하는 일로. 파일은 300줄 안팎, 넘으면 `drawing_wizard_<뜻>.py` 로 나눈다(본보기 `settlement_*.py`).
- 끝 기준: 장면마다 옛것끼리 `못 누름 0 · 다름 0`, `ruff check` 깨끗. 일부러 하나를 틀리게 한 값이 잡히는지 한 장면에서 확인한다.

## 마법사 스크립트에 타입을 달고 나누기 (w5a~h · w8 · w9 · w10 이 함께 보는 글)

`docs/plans/areas/drawing-wizard-split.md` 를 먼저 읽는다(맨 아래 '옮길 때 쓰는 코드'는 이미 끝났으니 건너뛴다). 코드는 `frontend/drawing_wizard/` 에 옮겨 두었고, 파일마다 맨 위에 `// @ts-nocheck` 가 있다. 제 몫의 파일에서만 이 줄을 떼고 다음을 한다. 남의 파일은 고치지 않고, 고칠 것이 보이면 보고에 적는다.

할 일
1. 타입을 단다. `any` · `@ts-ignore` · `as unknown as` 로 덮지 않는다. 함께 쓰는 타입은 `core/types.ts`(시트 · 물체 · 양식 · 설정)에서 가져온다. 없으면 제 파일에 좁게 적고 보고한다. 아직 `@ts-nocheck` 인 남의 파일에서 온 것은 `any` 로 들어온다. 그 파일이 나중에 타입을 달 것을 생각해 받는 쪽 타입을 적어 둔다.
2. `window.FomsX` 로 부르던 것은 import 로 바꾼다(새 자리는 split 글의 표). 몸통을 `window.FomsWizardCore` 로 부르던 파일은 `core/core.ts` 의 `core` 객체를 import 한다. 바깥 구역이 쓰는 전역(`FomsConf` · 생산 등)은 지금 있는 문(`frontend/shell/*`, `hub.ask`)으로 부른다. `if (window.FomsX)` 로 묻던 자리는 split 글의 '조심할 것'대로.
3. 파일마다 있던 두 번 도는 것 막기(`__DWS_…_BOUND`)와 '읽자마자 도는 줄'은 `init…()` 로 내놓고 `main.ts` 가 옛 차례로 부른다. 맨 위에서는 아무것도 시작하지 않는다. `main.ts` 는 w5h 가 쓴다. 제 파일의 시작 함수 이름과 차례를 보고에 적는다.
4. 50줄 · 갈래 10 · 깊이 3 을 넘는 함수만 나눈다. 나머지는 글자 그대로 둔다. HTML 은 `frontend/shell/html.ts`, `!important` · 인라인 스타일은 clean_area 가 말하는 대로 고치되 보이는 값은 그대로.
5. 설명글의 작업 번호 · 날짜 · 사람 · 설계서 길은 지우고 까닭만 쉬운 말로 남긴다. 겹치는 도우미(`ISO` · `isImg` 따위 '같은 코드' 걸림)는 한 곳에 두고 부른다. 그 이름을 보고한다.

견주기: 시험은 옛 스크립트를 실제로 돌려 견준다. 도우미 `tests/frontend/drawing_wizard/old-wizard.ts`(w5a 가 만든다)가 옛 `wizard.js` 안쪽 함수를 꺼내 준다. 옛 `part-*` · `v2-*` · `bom` 따위는 전역 이름으로 함수를 내놓으니 그대로 불러 견준다. 값이 여러 갈래인 함수는 자료를 많이 만들어 돌린다. **저장 문서와 저장 요청 본문은 키 차례까지** 같아야 한다(`JSON.stringify` 로 견준다). 시험 파일은 `tests/frontend/drawing_wizard/<묶음>-*.test.ts`.
까닭은 `/tmp/r19-<작업>-by_hand.json` 에 `{"옛 파일:옛 이름": {"why","test"}}` 로 모은다. 총괄이 표에 넣는다. `same_script.mjs` 로 볼 때 몸통 표는 `tools/qa/moves/drawing/R19-w5.json` 이다(2초면 끝난다. 도구는 고치지 않는다). 공용 도구는 고치지 않는다.
틀린 사본(`tools/qa/wrong_copies.py`)은 저장 · 권한 · 날짜 · 차례가 걸린 함수에만 만들고, 놓친 것 가운데 뜻이 있는 자리만 시험을 더한다. 처음부터 다시 돌리지 않는다.

끝 기준: 제 파일에 `@ts-nocheck` 0 · `npx tsc --noEmit` 깨끗 · `clean_area.py drawing_wizard` 에 제 파일 걸림 0 · 제 vitest 통과 · `npm run build`.

w5a 가 끝나 가지에 있다(지금 사본에 들어 있다). 알아 둘 것:
- 시험 도우미 `tests/frontend/drawing_wizard/{old-wizard,new-wizard}.ts` 맨 위 설명글을 읽고 그대로 쓴다: `openWizard({ui, config, loaded})` → `runOld(page)` → `old.call / get / set`, 새 코드는 `openWizard` 를 다시 부른 뒤 import. `mixed-values.ts` 로 섞인 자료를 만든다.
- 서버에서 온 그대로인 값은 `core/raw-types.ts`, 다듬은 값은 `core/types.ts`. `SheetObject` 는 종류별 타입이라 `type` 을 먼저 묻는다. `konvaStage` · `konvaLayer` · `transformer` 는 null 일 수 있으니 쓰는 쪽에서 한 번 가린다(w5b 가 `stage.ts` 를 고치기 전에는 제 파일 안에서 좁힌다).
- 남의 파일(다른 일꾼 몫)의 타입이 아직 없으면 그 자리만 좁은 단언으로 받고 보고에 적는다. 남의 파일은 고치지 않는다.
- 함께 도는 일꾼이 있으니 도우미 · 타입 파일을 바꿔야 하면 더하기만 하고 보고에 적는다.

w9a(그림 종류)가 끝나 가지에 있다. `partHint` · `multiLabelPlan` 은 `part/badge-text`, `refresh` · `progress` · `init` 은 `part/badges`(`host` 는 null 이면 안 되니 `els.stage` 를 묻는 줄은 부르는 쪽에 둔다), `simOf` 는 `part/memory`, `waiting` 은 `part/status` 에서 가져온다. `memory.init` 의 `fetch` 는 `Promise<{status, data}>`, `imageFor` 는 꼭 넘긴다. 그림을 줄여 점 읽기는 `part/pixels` 의 `readSmall`(`textsize.ts` 의 `fromImage` 는 `readSmall(img, MAX_SIDE, true)`, 마지막 인자는 `small.w / small.fullW`). `clean_area` 는 TypeScript 의 50줄 · 갈래 · 깊이를 재지 않으니 따로 잰다.

`core/stage.ts` 는 고쳐져 있다(`Konva.Stage | null` 꼴). 

- `frontend/drawing_wizard/el.ts` 의 `el(tag, cls?, text?)` 이 있다. 제 파일에 같은 것이 있으면 이것을 쓴다(모양이 다르면 그대로 둔다).

## 조각 words: 새 서버 코드의 설명글을 쉬운 우리말로

사본: `/tmp/r19-words`. 고치는 것은 **docstring 과 주석뿐**이다. 코드 · 이름 · 사용자에게 보이는 글 · 로그 글 · 기록에 남는 값은 한 글자도 바꾸지 않는다.

볼 파일(모두 `foms/areas/` 아래):
- `drawing_detail/`: `routes/blueprint.py` · `service/blueprint.py` · `service/blueprint_backfill.py` · `queries/blueprint.py` · `queries/blueprint_backfill.py`
- `drawing_base/service/`: `order_change_text.py` · `order_change_alert.py` · `order_change_diff.py` · `transfer.py` · `confirm_cleanup.py` · `confirm_drawing_gate.py` · `confirm_partial.py`
- `drawing_base/queries/order_change_alert.py`
- `drawing_as/routes/drawing.py` · `drawing_as/service/drawing.py`

고칠 말: 영어로 된 설명, `projection` · `canonical` · `backfill` · `legacy` · `scalar` · `merge` · `debounce` · `materialize` · `outbox` · `소비처` · `무회귀` · `SSOT` · `매니페스트` 처럼 만든 사람만 아는 말. 뜻을 코드에서 읽고 한국 사람이 평소에 쓰는 말로 다시 적는다. 번역 투와 토막 난 말을 쓰지 않는다. 한자 글자와 새로 지어낸 낱말도 쓰지 않는다. 코드 이름은 ``이름`` 으로 그대로 둔다. 이미 쉬운 글은 그대로 둔다. 날짜 · 사람 · 작업 번호를 넣지 않는다.

끝내기 전에:
1. 고친 파일마다 `ast.parse` 한 뒤 docstring 을 뺀 나무가 `git show HEAD:<파일>` 것과 같은지 짧은 파이썬으로 확인한다.
2. `ruff check --line-length 120 <고친 파일>` 과 `python tools/qa/clean_area.py drawing_detail drawing_base drawing_as`(인자는 `--help` 로 확인).

## 일꾼 메모 wwhy

w8 slots 14 + shell 12 담음
w8 check 11 + text 7 담음
w8 fill 3 + pack 5 담음
w8 layout 6 담음
w8 plan 7 담음
w8 chrome 6 담음
w8 hero 6 담음
w8 left 9 담음
w8 notes 8 담음
w8 paper 4 right 11 담음
w10 14 w5 5 담음

## 작업 wwhy: 마법사 스크립트에서 까닭이 빠진 다름 128줄을 채운다

- 사본 `/tmp/r19-wwhy`. 고치는 것은 `tools/qa/moves/drawing/R19-{w5,w8,w10}.by_hand.json` 뿐이다. 새 코드(`frontend/drawing_wizard/**`)는 고치지 않는다.
- 목록: `python tools/qa/moved_same.py drawing_wizard --tables tools/qa/moves/drawing --kind ts > /tmp/r19-wwhy.txt` 뒤 `grep '^\[모자람\]' /tmp/r19-wwhy.txt`. w8 109 · w10 14 · w5 5줄이다. 같은 파일 위쪽에 함수마다 옛 줄과 새 줄이 나란히 적혀 있다.
- 줄마다 옛 함수와 새 함수를 실제로 읽어 대어 보고, 하는 일이 정말 같은지 확인한 뒤 적는다. 꼴은 있는 줄과 같다:
  `"static/js/drawing/v2-shell.js:read": {"why": "무엇을 어떻게 바꿨고 왜 결과가 같은지 한 문장", "test": "그것을 지키는 시험 파일::시험 이름"}`
- `test` 는 그 함수가 정말 도는 시험이어야 한다(`tests/frontend/drawing_wizard/v2-*.test.ts` 들, 이름은 파일에 있는 그대로). 까닭 하나를 여러 함수에 복사하지 않는다. 다만 같은 까닭이면(예: 파일마다 있던 `el` 을 `el.ts` 하나로 합침) 같은 글을 써도 된다.
- **대어 보다가 하는 일이 다른 것을 찾으면 까닭을 지어내지 말고** 메모와 보고에 '다름'으로 적는다(옛 줄 · 새 줄 · 어떤 때 달라지는지).
- 까닭은 쉬운 우리말로. 작업 번호 · 날짜 · 사람 이름을 넣지 않는다.
- 끝 기준: 위 명령의 마지막 줄이 `모자란 것 0개`. 30줄마다 파일에 담는다(도중에 끊겨도 남게).
