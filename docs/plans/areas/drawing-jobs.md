# 도면 구역 — 서브에이전트마다 준 작업 글

공통 지시는 `drawing-worker-notes.md` 끝에 있다. 끝난 작업의 글은 지운다.

## 일꾼 메모 d1

# d1 메모
- 사본 /tmp/r19-d1 만듦
- 코드를 나눴다(service/detail_{desk,buttons,requests,order_change,cards}). 편집 스크립트 /tmp/r19-d1-edit.py · edit2.py(이미 돌림)
- 남은 것: 견주는 시험, 자리표, 옛 시험 두 갈래, 틀린 사본, by_hand
- 견주는 시험 tests/areas/drawing_detail/test_same_page.py 작성(65개 중 58 통과, 실패는 시험 쪽 손질 중)
- 견주는 시험 94개 통과(test_same_page · test_same_blueprint). 다음: 자리표 drawing_detail_paths.py 와 옛 시험, 틀린 사본, by_hand
- 자리표 drawing_detail_paths.py 만들고 옛 시험 11개를 돌림. 두 갈래 시험 도는 중: /tmp/r19-d1-old.txt · new.txt
- by_hand /tmp/r19-d1-by_hand.json, 바꾼 표 /tmp/r19-d1-tables/{R19-m0,R19-d1}.json
- 틀린 사본: 고친 함수 840곳만(/tmp/r19-d1-wrong.json), 도구 /tmp/r19-d1-fast.py, 결과 /tmp/r19-d1-w-*.txt
- 놓친 자리 메움: 올릴 권한 없음(Forbidden), 전달 기록 없는 전달 상태. 바꿔도 같은 자리: detail_buttons:36(관리자는 늘 전달할 수 있다)
- 옛 시험 두 갈래 1913개씩 모두 통과(옛 1050초 · 새 1041초). test_same_rules.py 더함. 올리기(bp) 틀린 사본은 시험을 고친 뒤 다시 돌린다
- 틀린 사본은 bash /tmp/r19-d1-w.sh 로 다시 돌림(bp · bt · p1~p3)
- moved_same 통과, by_hand 10줄. 남은 것: 틀린 사본 결과 보기, 두 갈래 고친 시험, 보고
- 장면 둘 더함(번호가 글자 · 파일 없는 전달), 109 passed, postgres 두 갈래 6 passed. 남은 것: 틀린 사본 나머지 · 놓친 자리 다시 보기 · 보고
- 틀린 사본 840곳 모두 돌림. 놓친 자리 메우는 중. 다시 돌리기: python /tmp/r19-d1-again.py <놓침 목록> '<시험>' <결과> 1/1
- 놓친 자리 메움(장면 셋 · 보는 사람 없음 · 안내 글 · items.0 꼴). 놓친 것만 다시 돌리는 중(/tmp/r19-d1-a-*.txt)

## 작업 d1 — 작업실 상세 화면 주소와 도면 한 장 주소 나누기(서버)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d1`. npm 은 필요 없다.
대상: `foms/areas/drawing_detail/` 전부. `clean_area.py drawing_detail` 에 걸린 줄을 모두 없앤다: `erp_drawing_workbench_detail` 288줄 · 갈래 22, `service/detail_page.py` 503줄 · 깊이 · `_build_handoff_thread` 63줄 · `_detail_button_permissions` 64줄 · 같은 코드, `api_blueprint_complete` 51줄, `routes/blueprint.py` 의 같은 코드, 설명글의 날짜 · 번호. 새 파일 대여섯 개 안쪽. 화면 문맥은 묶음별 함수(머리 · 도면 · 주고받은 기록 · 단추 권한 · AS · 공장 · 고객 보내기)로 만든다.
- 템플릿에 넘기는 값의 이름과 값 · 권한 · 접근 기록 · 읽음 표시(커밋) · SQL 수를 그대로 둔다.
- 옛 시험이 바꿔 끼우는 자리는 새 자리표 `tests/support/drawing_detail_paths.py`(본보기 `drawing_confirm_paths.py`)로 돌려 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_detail FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다. 주문을 쓰는 자리를 옮기면 `docs/harness/foms_order_mutation_writer_allowlist.json` 의 path 를 맞춘다(`test_rev_99.py` 의 기준값은 늘리지 않는다).
- 견주는 시험 `tests/areas/drawing_detail/`: 템플릿에 넘긴 문맥 전체 · 답 · 저장한 것 · 기록 · SQL 수. 장면: 단계마다 · 사람마다 · `drawing_key · tab · event_id · target_no · fix` · 도면 없음 · 한 장 빠짐 · AS · 고치기 요청 · 공장 둘 · 고객 확인 · 확정 · 취소 제품 · 지운 주문 · 깨진 문서, 도면 한 장 주소 넷(올리기 · 완료 · 읽기 · 지우기)의 성공과 실패.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-d1-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.

## 일꾼 메모 d2b

# d2b 메모
- 사본 만듦, node_modules 링크
- 새 파일 다 씀: frontend/drawing_detail/cards/{server,start-once,as-card,as-start,as,as-files,stray-files,order-change-banner}+main 4, entries.json. 다음: tsc, 시험 4벌, 표 R19-d2b(.by_hand), 틀린 사본
- 시험 card-screen.ts(도우미) stray-files order-change 씀. 다음 as-card, as-files
- 시험 네 벌 다 씀(as-card, as-files). 다음 표 · by_hand · 틀린 사본 · build · 보고
- 표 R19-d2b · by_hand 끝(moved_same 0). stray 틀린 사본 16/16. as/files/change 도는 중

## 작업 d2b — 작업실 상세의 AS 카드 · 주문 변경 띠 · 미전달 파일 스크립트 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d2b`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
대상(641줄): `static/js/drawing/{order-change-banner,workbench-as,workbench-as-files}.js`, `static/js/foms/drawing-stray-files.js` → `frontend/drawing_detail/cards/{order-change-banner,as,as-files,stray-files}.ts`(300줄을 넘거나 덩어리가 크면 더 나눈다. 시작 파일은 `…-main.ts`). 표는 `tools/qa/moves/drawing/R19-d2.json` 에서 이 네 파일 몫만 떼어 `R19-d2b.json` 으로 만들고, `R19-d2.json` 에는 나머지를 남긴다. `about` 은 쉬운 한글로 적는다.
- 본보기는 바로 옆 `frontend/drawing_detail/cards/item-link*.ts` 와 `tests/frontend/drawing_detail/document.ts`(시험 도우미)다. `frontend/drawing_detail/entries.json` 은 이미 있으니 덮지 말고 줄을 더한다. 함께 쓸 것(방 바뀜 신호 `as-room-push`, 큰 그림 등)이 `frontend/drawing_base/` 와 `frontend/shell/` 에 이미 있으면 그것을 쓴다.
- 네 스크립트는 모두 문서에 한 번만 묶는다(`__FOMS_DW_ORDER_CHANGE_BOUND`, `__FOMS_DRAWING_AS_BOUND`, `__FOMS_DRAWING_AS_FILES_BOUND`, `__FOMS_DRAWING_STRAY_FILES_BOUND`). 그래서 `shared` 묶음이 맞다. 스위치를 바꾼 탭에 옛 스크립트와 새 스크립트가 함께 있어도 한 번 누르면 요청은 한 번만 나가야 하니 그 표시를 그대로 지킨다.
- `window.FomsDrawingAsCard`(`card · base · lock · setStatus · reloadSoon`)는 `workbench-as-files.js` 가 부른다. 새 파일끼리는 import 로 잇고, 네 파일 밖에서 부르는 곳이 있는지 `grep` 으로 모두 찾아(템플릿 인라인 · 마법사의 `wizard-as.js` · 주문 화면까지) 있으면 `hub.offer(…, { forOldScripts: true })` 로 남긴다. `compressImageFile` · `openDrawingGatewayImageViewer` · `showToast` · `fomsShowToast` 는 옛것이 없을 때의 갈래까지 같게 한다.
- 올리는 중 · 저장 중에 다른 화면으로 갔다가 돌아왔을 때 잠금과 글이 옛것과 같은지, `reloadSoon` 이 화면을 옮긴 뒤에도 새로 읽는지 견준다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 본다. 문서 `body` 에 붙는 창의 듣기는 창 자신에 묶는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 주소 · 보내는 값 · 화면 글 · 확인 창 글은 글자까지 같게 둔다.
- 템플릿과 CSS 는 고치지 않는다. 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 시험 `tests/frontend/drawing_detail/{as-card,as-files,order-change,stray-files}.test.ts`: 옛 스크립트와 새 스크립트를 같은 화면에서 눌러 남은 HTML · 보낸 요청 · 안내 글을 견준다. 성공 · 거절(까닭이 글자일 때와 묶음일 때) · 인터넷 끊김 · 두 번 누름 · 빈 값 · 파일 수와 크기 한도 · 사진 줄이기 실패 · 확인 창에서 그만두기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_detail`, `npm run build`, `clean_area.py drawing_detail`, `moved_same.py drawing_detail --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-d2b.by_hand.json`, indent 1), 틀린 사본(60~100곳, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-d2b-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 작업 d2c — 작업실 상세의 전달 고치기 · 전달 창 · 휴대폰 취소 알림 · 도면 고치기 단추 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d2c`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
대상: (614줄) `static/js/drawing/{workbench-transfer-fix,workbench-drawing-fix}.js`, `static/js/foms/{drawing-handoff,drawing-cancel-warn-mobile}.js` → `frontend/drawing_detail/cards/{transfer-fix,fix,handoff,cancel-warn-mobile}.ts`(300줄을 넘거나 덩어리가 크면 더 나눈다. 시작 파일은 `…-main.ts`). 표는 `tools/qa/moves/drawing/R19-d2.json` 에서 이 파일 몫만 떼어 `R19-d2c.json` 으로 만들고, `R19-d2.json` 에는 나머지를 남긴다. `about` 은 쉬운 한글로 적는다.
- `frontend/drawing_detail/entries.json` 은 이미 있으니 덮지 말고 줄을 더한다. 본보기는 같은 폴더의 이미 옮긴 파일과 `tests/frontend/drawing_detail/` 의 시험 도우미다. 함께 쓸 것이 `frontend/drawing_base/` 와 `frontend/shell/` 에 이미 있으면 그것을 쓴다.
- **`drawing-handoff.js` 에는 한 번만 묶는 표시가 없다.** 화면을 갈아 끼울 때마다 문서 클릭 듣기가 하나씩 늘어나는지, 그래서 [확인] 요청이나 큰 그림이 여러 번 나가는지 옛것으로 먼저 재 본다. 옛것에서 정말 여러 번 나간다면 새것은 한 번만 나가게 하고, 일부러 다르게 한 것으로 보고에 적는다(직원 눈에 보이는 결과가 어떻게 달라지는지까지).
- `window.FomsWorkbenchFix` 는 템플릿 인라인(`workbench_detail_body.html`), `drawing-item-link.js`(옮긴 것은 `cards/item-link-rows.ts`), `frontend/drawing_base/fix/hotfix-factory-pick.ts` 가 부른다. `hub.offer(…, { forOldScripts: true })` 로 남긴다. `FomsFixSend` · `FomsFixPicks` 는 `frontend/drawing_base/fix/` 가 이미 내놓는다(묶음이 다르니 `hub.ask` 로 찾는다).
- 미리보기 타이머(`refresh`)와 이미 고른 도면 기억(`sheetTaken`)이 창을 닫았다 열 때, 화면을 갈아 끼울 때 옛것과 같은지 본다. 옛 시험 `tests/domains/workbench_transfer_fix_runner.js` 의 장면도 모두 새 코드로 본다.
- 화면을 갈아 끼울 때 옛것이 실제로 몇 번 도는지(태그의 `defer`, 셸이 조각의 스크립트를 다시 돌리는지, `_BOUND` 표시) 먼저 확인하고 `shared` 인지 `screens` 인지 정한다. 어느 쪽이든 한 번 눌렀을 때 요청과 창이 옛것과 같은 수만큼 나와야 한다. 옛 스크립트와 새 스크립트가 한 탭에 함께 있어도 두 번 일하지 않게 옛 표시를 지킨다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 견준다.
- 저장 · 전달이 끝나기 전에 다른 화면으로 갔다가 돌아오는 장면, 두 번 누르는 장면을 견준다. 문서 `body` 에 붙는 창의 듣기는 창 자신에 묶는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 주소 · 보내는 값 · 화면 글 · 확인 창 글은 글자까지 같게 둔다.
- 템플릿과 CSS 는 고치지 않는다. 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 시험: `tests/frontend/drawing_detail/{transfer-fix,handoff,cancel-warn,drawing-fix}.test.ts`. 옛 스크립트와 새 스크립트를 같은 화면(옛 템플릿에서 뽑은 꼴)에서 눌러 남은 HTML · 보낸 요청 · 안내 글 · 저장한 값을 견준다. 성공 · 거절(까닭이 글자일 때와 묶음일 때) · 인터넷 끊김 · 두 번 누름 · 빈 값 · 확인 창에서 그만두기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_detail`, `npm run build`, `clean_area.py drawing_detail`, `moved_same.py drawing_detail --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-d2c.by_hand.json`, indent 1), 틀린 사본(60~100곳, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-d2c-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 작업 d2d — 작업실 상세의 공장 요청 · 재시공 · 장마다 공장 고르기 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d2d`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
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
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_detail`, `npm run build`, `clean_area.py drawing_detail`, `moved_same.py drawing_detail --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-d2d.by_hand.json`, indent 1), 틀린 사본(60~100곳, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-d2d-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 일꾼 메모 r3b

# r3b 메모
- [시작] 사본 만들고 옛 스크립트를 읽었다.
- 정한 것: 옛 태그는 run-once 표시가 없어 셸이 목록을 열 때마다 새로 돈다(그때마다 담당 저장 단추에 듣기가 하나씩 더 붙는다. 옛 결함, 그대로 둔다). 그래서 새것은 screens 묶음.
- 옛 스크립트가 남은 탭: 새 스크립트가 시작할 때 oldScriptRan 이면 새로 고침. 반대로 새 스크립트가 남은 탭에 옛 화면이 오면 새것은 쉰다.
- 파일: list/{pick-rows,assign,go,row-open,dashboard-main}.ts
- 새 파일 여섯(listen.ts 더함)과 entries.json 줄을 썼다. 시험·표가 남음.
- 시험 dashboard-{screen,pick,go,rows} 썼다. assign·swap 시험과 표가 남음.
- 시험 assign·swap 썼다. 고치는 중.
- 표 나눔·빌드 됨. by_hand, 진짜 브라우저 확인, 틀린 사본이 남음.
- 진짜 크로미움에서 옛것·새것 요청 수가 같음을 봤다(목록 두 번째 열면 저장 두 번, 앞서 연 주문에도 저장됨 = 옛 결함). 틀린 사본 도는 중.
- 끝. 시험 211 통과, 틀린 사본 128곳 가운데 127곳 잡음(1곳은 뜻이 같은 자리라 코드에서 뺐다). 보고만 남음.

## 작업 r3b — 작업실 목록 스크립트(`workbench-dashboard.js`) 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r3b`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
대상(490줄): `static/js/drawing/workbench-dashboard.js` 하나. 표는 `tools/qa/moves/drawing/R19-r3.json` 에서 이 파일 몫만 떼어 `R19-r3b.json` 으로 만들고, `R19-r3.json` 에는 태블릿 둘을 남긴다. 표 `about` 은 쉬운 한글로 적는다.
- 파일 나누기 길잡이(300줄 이하, 함수 50줄 이하, `frontend/drawing_workbench/list/` 아래): 줄 고르기와 묶음 막대(`pick-rows.ts`), 담당 지정 창(`assign.ts`), 주소 만들기 · 단계 · 빠른 거르기 옮겨 가기(`go.ts`), 줄 눌러 들어가기(`row-open.ts`), 시작(`dashboard-main.ts`). 읽어 보고 더 맞는 자리가 있으면 바꾼다.
- `frontend/drawing_workbench/entries.json` 은 이미 있다(`shared` 에 `drawing-workbench-board`). 덮지 말고 줄을 더한다. 이웃 본보기는 같은 폴더의 `board-*.ts` 와 `tests/frontend/drawing_workbench/board-screen.ts` 다.
- 옛 스크립트는 문서에 한 번만 묶는 것(`__DW_WORKBENCH_PIPELINE_BOUND`, `__DW_WORKBENCH_ROW_NAV_BOUND`)과 화면이 바뀔 때마다 다시 묶는 것(`foms:erp-shell-fragment-swapped`)이 섞여 있다. 옛것이 실제로 몇 번 도는지(태그의 `defer`, 셸이 조각의 스크립트를 다시 돌리는지) 먼저 확인하고 `shared` 인지 `screens` 인지 정한다. 어느 쪽이든 단추를 한 번 눌렀을 때 요청이 옛것과 같은 수만큼 나가야 한다. 스위치를 바꾼 탭에 옛 스크립트와 새 스크립트가 함께 있어도 두 번 일하지 않게 한다.
- 창 이름 `toggleSelectAll` · `updateBatchBar` · `clearAllSelections` · `openBatchAssignModal` · `openSingleAssignModal` · `build_sort_url` · `build_page_url` 은 템플릿 `onclick` 과 옛 태블릿 스크립트와 `board-actions.ts` 가 부른다. `hub.offer(…, { forOldScripts: true })` 로 내놓고, 부르는 쪽을 `grep` 으로 모두 찾아 보고한다. 이 이름은 도면 화면이 아닌 곳에서 덮어쓰지 않아야 한다(옛것은 `isDrawingWorkbenchDashboard` 를 본다).
- 담당 지정 창이 열린 채로 화면을 갈아 끼울 때, 저장이 끝나기 전에 다른 화면으로 갈 때, 저장을 두 번 누를 때를 옛것과 견준다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 본다.
- `workbench-board-*.js`(끝남), 태블릿 스크립트 둘, 템플릿, CSS 는 이 작업이 아니다. 템플릿은 고치지 않고 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다.
- 시험 `tests/frontend/drawing_workbench/dashboard-*.test.ts`: 옛 스크립트와 새 스크립트를 같은 화면(옛 템플릿에서 뽑은 꼴)에서 눌러 남은 HTML · 보낸 요청 · 옮겨 간 주소 · 알림 글을 견준다. 장면: 모두 고르기 · 하나씩 · 비우기 · 묶음 막대 숫자, 담당 지정 창(한 주문 · 여러 주문)의 목록 성공 · 빈 답 · 실패 · 망 끊김, 저장 성공 · 거절 · 망 끊김, 아무도 안 고름, 차례 · 쪽 · 단계 · 빠른 거르기 주소(있던 값이 남는지까지), 줄 누르기(안의 단추를 눌렀을 때는 안 감, Ctrl · 가운데 단추, 엔터 · 빈칸 글쇠), 화면 갈아 끼우기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_workbench`, `npm run build`, `clean_area.py drawing_workbench`, `moved_same.py drawing_workbench --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-r3b.by_hand.json`, indent 1), 틀린 사본(60~90곳, 시작 파일 하나에 시험 파일 하나씩만 돌려 가볍게).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-r3b-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 작업 r3c — 작업실 태블릿 갤러리 스크립트 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r3c`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
대상: (455줄) `static/js/foms/tablet-drawing-gallery.js` → `frontend/drawing_workbench/list/tablet-gallery*.ts`(크기 고르기 · 고르기 막대 · 전달 · 누르기 · 시작으로 나눈다)(300줄을 넘거나 덩어리가 크면 더 나눈다. 시작 파일은 `…-main.ts`). 표는 `tools/qa/moves/drawing/R19-r3.json` 에서 이 파일 몫만 떼어 `R19-r3c.json` 으로 만들고, `R19-r3.json` 에는 `tablet-drawing-review.js` 를 남긴다. `about` 은 쉬운 한글로 적는다.
- `frontend/drawing_workbench/entries.json` 은 이미 있으니 덮지 말고 줄을 더한다. 본보기는 같은 폴더의 이미 옮긴 파일과 `tests/frontend/drawing_workbench/` 의 시험 도우미다. 함께 쓸 것이 `frontend/drawing_base/` 와 `frontend/shell/` 에 이미 있으면 그것을 쓴다.
- `window.openBatchAssignModal` 은 `workbench-dashboard.js`(옮긴 것은 `list/` 의 담당 지정)가 내놓는다. 옛것이든 새것이든 찾게 `hub.ask` 를 쓴다. `FomsFixSend` 는 `frontend/drawing_base/fix/send-main.ts` 가 내놓는다.
- 길게 누르기(포인터 · 타이머 · 움직인 거리 · 이어지는 클릭 막기 · 오른쪽 메뉴 막기), 태블릿이 아닐 때 아무 일도 안 하는 갈래(`MQ` · `cohortActive`), `localStorage` 의 크기 값(깨진 값 · 막힌 저장소)을 가짜 시계로 견준다.
- 고르던 중에 화면을 갈아 끼우면 고른 것과 막대가 남는지 옛것과 견준다.
- 화면을 갈아 끼울 때 옛것이 실제로 몇 번 도는지(태그의 `defer`, 셸이 조각의 스크립트를 다시 돌리는지, `_BOUND` 표시) 먼저 확인하고 `shared` 인지 `screens` 인지 정한다. 어느 쪽이든 한 번 눌렀을 때 요청과 창이 옛것과 같은 수만큼 나와야 한다. 옛 스크립트와 새 스크립트가 한 탭에 함께 있어도 두 번 일하지 않게 옛 표시를 지킨다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 견준다.
- 저장 · 전달이 끝나기 전에 다른 화면으로 갔다가 돌아오는 장면, 두 번 누르는 장면을 견준다. 문서 `body` 에 붙는 창의 듣기는 창 자신에 묶는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 주소 · 보내는 값 · 화면 글 · 확인 창 글은 글자까지 같게 둔다.
- 템플릿과 CSS 는 고치지 않는다. 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 시험: `tests/frontend/drawing_workbench/tablet-gallery-*.test.ts`. 옛 스크립트와 새 스크립트를 같은 화면(옛 템플릿에서 뽑은 꼴)에서 눌러 남은 HTML · 보낸 요청 · 안내 글 · 저장한 값을 견준다. 성공 · 거절(까닭이 글자일 때와 묶음일 때) · 인터넷 끊김 · 두 번 누름 · 빈 값 · 확인 창에서 그만두기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_workbench`, `npm run build`, `clean_area.py drawing_workbench`, `moved_same.py drawing_workbench --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-r3c.by_hand.json`, indent 1), 틀린 사본(60~100곳, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-r3c-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.

## 작업 r3d — 작업실 태블릿 도면 보기 · 판정 막대 스크립트 옮기기(화면)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r3d`, `node_modules` 는 `/home/user/FOMS/node_modules` 를 링크로 건다(옮길 때 뺀다).
대상: (528줄) `static/js/foms/tablet-drawing-review.js` → `frontend/drawing_workbench/list/tablet-review*.ts`(보기 열기 · 카드 읽기 · 막대 그리기 · 보내기 · 길게 누르기 안내 · 시작으로 나눈다)(300줄을 넘거나 덩어리가 크면 더 나눈다. 시작 파일은 `…-main.ts`). 표는 `tools/qa/moves/drawing/R19-r3.json` 에서 이 파일 몫만 떼어 `R19-r3d.json` 으로 만들고, `R19-r3.json` 에는 나머지가 있으면 남기고, 없으면 파일을 지운다. `about` 은 쉬운 한글로 적는다.
- `frontend/drawing_workbench/entries.json` 은 이미 있으니 덮지 말고 줄을 더한다. 본보기는 같은 폴더의 이미 옮긴 파일과 `tests/frontend/drawing_workbench/` 의 시험 도우미다. 함께 쓸 것이 `frontend/drawing_base/` 와 `frontend/shell/` 에 이미 있으면 그것을 쓴다.
- 큰 그림 창(`GlobalImageViewer`)은 틀이 주인이다. `frontend/shell/shared-scripts` 의 문이 있으면 그것으로 부르고, 옛 창에 막대를 붙이는 자리(DOM)는 옛것과 똑같이 한다. 큰 그림 창은 화면을 갈아 끼워도 남으니 창이 열린 채 화면을 옮겼을 때 막대와 단추가 옛것처럼 눌리는지 본다.
- 확정 · 돌려보내기 요청의 머리글(`If-Match` 나 판 번호, CSRF)과 본문은 글자까지 같게 둔다. 돌려보낸 카드 표시, 다음 도면으로 넘어가기, 409(다른 사람이 먼저 바꿈) 답을 견준다.
- 안내 띠의 `localStorage` 값(깨진 값 · 막힌 저장소)도 본다.
- 화면을 갈아 끼울 때 옛것이 실제로 몇 번 도는지(태그의 `defer`, 셸이 조각의 스크립트를 다시 돌리는지, `_BOUND` 표시) 먼저 확인하고 `shared` 인지 `screens` 인지 정한다. 어느 쪽이든 한 번 눌렀을 때 요청과 창이 옛것과 같은 수만큼 나와야 한다. 옛 스크립트와 새 스크립트가 한 탭에 함께 있어도 두 번 일하지 않게 옛 표시를 지킨다. 다시 도는 것은 `vi.resetModules()` 뒤 시작 파일을 다시 불러 견준다.
- 저장 · 전달이 끝나기 전에 다른 화면으로 갔다가 돌아오는 장면, 두 번 누르는 장면을 견준다. 문서 `body` 에 붙는 창의 듣기는 창 자신에 묶는다.
- 듣기를 뗄 때 `signal` 을 쓰지 않는다. 서버가 준 까닭은 `reasonText` 로 감싼다. 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 주소 · 보내는 값 · 화면 글 · 확인 창 글은 글자까지 같게 둔다.
- 템플릿과 CSS 는 고치지 않는다. 화면을 켤 때 바꿀 줄(파일:줄)만 보고에 적는다.
- 시험: `tests/frontend/drawing_workbench/tablet-review-*.test.ts`. 옛 스크립트와 새 스크립트를 같은 화면(옛 템플릿에서 뽑은 꼴)에서 눌러 남은 HTML · 보낸 요청 · 안내 글 · 저장한 값을 견준다. 성공 · 거절(까닭이 글자일 때와 묶음일 때) · 인터넷 끊김 · 두 번 누름 · 빈 값 · 확인 창에서 그만두기.
- 확인: `npx tsc --noEmit`, `npx vitest run tests/frontend/drawing_workbench`, `npm run build`, `clean_area.py drawing_workbench`, `moved_same.py drawing_workbench --tables tools/qa/moves/drawing --kind ts`(까닭은 `R19-r3d.by_hand.json`, indent 1), 틀린 사본(60~100곳, 고친 파일에 맞는 시험 파일만 돌려 가볍게. 시험이나 코드를 고쳤으면 그 파일 몫은 다시 돌린다).
- `dist` 로 만든 파일은 옮겨 담지 않는다. 사본이 늘 돌아가는 상태가 되게 작게 고치고 `/tmp/r19-r3d-memo.md` 에 한 것과 남은 것을 그때그때 적는다(10분마다 총괄이 사본을 옮겨 올린다). 초안 파일을 저장소 안에 두지 않는다.
