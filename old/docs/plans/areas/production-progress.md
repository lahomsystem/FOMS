# 생산 구역 진행 글

계획서는 `docs/plans/2026-12-25-r17-production-plan.md`, 가지는 `clean/production-area` 다. 창이 바뀌면 이 글부터 읽고 이어 간다.

## 덩이 여섯

스위치마다 한 덩이다. 켜는 차례도 이 순서다. 모두 꺼져 있다.

- 덩이 `production_materials`(자재) 끝
- 덩이 `packing`(포장) 끝
- 덩이 `remake`(재제작) 끝
- 덩이 `production_marks`(부품 표시 · 펜 기록 · 도면 수정 요청) 끝
- 덩이 `production_steps`(제작 단계) 끝
- 덩이 `production_floor`(현장 화면) 끝

함께 쓰는 서버 코드는 `foms/areas/production_base` 에 있고 스위치가 없다.

### 켜기 전에 사람이 볼 것

자동으로는 확인하지 못한 것이다.

- 공장 태블릿의 진짜 펜: 쓰기, 지우개, 돋보기, 손바닥을 대고 쓰기, 태블릿 앱의 펜 다리. 화면을 다른 탭으로 옮겼다가 돌아와 이어 쓰는 것도 본다.
- 두 기기를 켜 두고 실시간으로 바뀌는 것: 급한 알림과 종의 숫자, 다른 사람이 시작하거나 끝낸 도면이 내 화면에 뜨는지.
- 급하지 않은 알림 띠, PC 의 [모두 완료 취소], 수정 요청에 사진 붙이기, 휴대폰 크기의 작업 시트. 시험은 있지만 화면에서 눌러 보지 않았다.
- 스위치를 켠 바로 뒤, 옛 화면이 열려 있던 탭에서 생산으로 들어가면 화면이 한 번 새로 읽힌다. 쓰던 글이 있으면 저장한 뒤에 켜는 것이 좋다.
- 도면 전달(`drawing_fix_transfer.py`)과 예약 작업(`tools/cron/auto_advance_production.py`)은 스위치를 켜도 옛 코드로 돈다. 이 둘이 잘 된다고 새 코드를 본 것은 아니다.

## 지금 상태

- **지금 하는 것**: 없음. 새 일은 벌이지 않는다.
- **옆에서 도는 것**: 없음.
- 끝: 바뀐 파일에 닿는 시험(`smoke_select.py --since-ref 123bc64b0 --run`, 시험 파일 2,190개, 스위치는 모두 끔). 38,514개 통과 · 419개 건너뜀 · 32개 실패. 실패 가운데 31개(셸 안전장치 29, 정산 내보내기 1, 바깥 연결 막기 1)는 바탕 123bc64b0 에서도 이 컴퓨터에서 똑같이 실패한다. 나머지 하나(`test_cs_case_memory_pg.py`)는 이 컴퓨터의 PostgreSQL 이 한글 지역 설정이 아니어서 실패하고, 바탕에서는 돌려 보지 않았다.
- 끝: 처음 돌렸을 때 드러난, 생산 시험만으로는 못 보던 저장소 규칙 여덟 갈래를 맞췄다. 코드에서 달라진 것은 셋이다: 제작 단계와 제작 완료에서 뜻밖의 오류가 나면 서버 기록에 남긴다(답은 그대로), 재제작 주소 표를 표 꼴로 적었다, 문서에 한 번만 묶는 듣기에 그 까닭을 적었다. 나머지는 시험의 허용 목록에 새 파일과 까닭을 더하고, 새 이름을 따라가게 했다.
- 끝: 권한 · 포장 저장 · 자재 저장 코드를 430곳 일부러 틀리게 바꿔 시험이 잡는지 보기(`wrong_copies.py`). 놓친 자리 가운데 뜻이 있는 것에 시험을 더했다: 사람마다 옛 권한 함수와 새 권한 함수의 답 견주기, 포장 저장이 출고 칸의 다른 값을 지우지 않는지, 같은 열쇠로 온 다른 공장의 상차를 가리는지, 번호가 잘못된 자재 줄과 이름이 같은 줄. 남은 것은 대부분 바꿔도 답이 같은 자리이고, 하나하나 따져 보지는 않았다. 부품 표시 · 제작 단계 · 재제작의 저장 코드는 이 방법으로 보지 않았다.
- 끝: 현장의 눌러 보는 장면. 부품 판 · 남은 공정 · 펜 · 수정 요청 29묶음과 작업 시트 · 불량 · PC 시트 · 급한 알림 · 언어 30묶음이 모두 같다. 화면을 여는 줄에서 "둘 다 못 누름"은 0이다. 눌러 보지 않은 것: 휴대폰 크기의 작업 시트, 급하지 않은 알림 띠, 종의 숫자, 실시간으로 오는 알림, PC 의 [모두 완료 취소], 수정 요청의 사진 첨부(시험만 있다).
- 끝: 기능 목록 1,340줄의 '새 위치'와 '확인' 칸(`feature_match.py … --list production` 종료 코드 0, "모두 1340줄 · 채워진 것 1340"). 83줄은 장면에 나오지 않아 그 자리를 보는 시험 이름을 손으로 적었다. 그 가운데 전화 · 주소로 찾는 조건 둘은 옛 코드에서도 찾는 글을 넘기는 곳이 없어 코드만 읽었다.
- 끝: 스위치를 바꾸는 순간 보기(`switch_moment.py`). 여섯 묶음 모두 같다. 현장 PC 는 옛 화면에서 새 화면으로 넘어갈 때 셸이 화면을 통째로 읽는데, 도구가 이때 쿠키도 저장된 고르기도 없는 갓 연 탭과 견주어 다름 하나가 나온다. 새 코드에서 똑같이 누르고 다녀온 탭과 견주면 5,667줄이 모두 같다.
- **다음에 할 것**: 전체 총괄의 검토를 기다린다. 고칠 것이 나오면 고친다.
- 끝: 그림 견주기(`side_by_side.py`). 자재 · 포장 · 재제작 · 현장의 서른 장면이 모두 점 하나까지 같다. 재제작 태블릿 첫 장면은 앞서 늦게 받는 도면 작은 그림이 떴는지에 따라 달랐는데, 다른 일이 없는 컴퓨터에서 세 번 다시 찍으니 세 번 모두 같았다.
- 끝: 현장 화면의 브라우저 견주기. 서버 갈래 일곱은 화면이 싣는 파일 줄 말고는 같다. 화면 갈래 여덟은 연 장면마다 요소의 모양이 같고, 도는 동그라미와 늦게 뜬 요소만 잴 때마다 다르다. 조회 횟수가 한두 번 다른 줄은 합계가 같고, 잠깐 저장해 둔 값이 비는 때가 달라서다.
- 끝: 여섯 묶음 서버 코드의 저장과 권한 검토. 저장이나 권한이 옛것과 달라지는 자리는 없다. 현장 화면이 옛 템플릿을 부르던 줄 둘(날짜 조각, 내 공정 · 작업반 탭)을 고쳤다. 포장 · 자재 · 재제작 · 현장 스크립트의 저장 자리도 검토해 현장의 불량 알리기 하나를 고쳤다.
- 끝: PostgreSQL 에서 도는 생산 시험 59개(새 코드). 구역 장부 모두. 기능 목록의 '새 위치' 칸.
- 끝: 펜 스크립트 열둘. 묶음은 셋이다(이름 단추 `production-floor-pen-owners`, 쓰기 `production-floor-pen`, 태블릿 앱의 펜 다리 `production-floor-pen-native`). 펜이 달린 진짜 태블릿에서는 보지 않았다.
- 끝: 포장 · 재제작 · 부품 표시 · 제작 단계의 브라우저 견주기. 남은 다름은 셋이고 모두 같은 코드를 두 번 돌려도 달라지는 차례다: 첫 화면의 줄 차례(옛 조회에 정렬이 없다), 알림을 받는 사람의 차례, htmx 가 스스로 넣는 규칙 한 줄의 차례. 두 화면 모두 못 누른 장면(포장 휴대폰 하나, 재제작 휴대폰 셋과 출고 둘)은 준비물을 고쳐 다시 본다.
- 끝: 옛 코드로 생산 시험 297파일(4,395개 모두 통과).
- 끝: 화면 시험 네 폴더(85파일, 1,459개 통과). 구역 확인(`area_gate.py`)에서 깨끗한 코드 · 옛것과 같은지(파이썬 · 스크립트 · 템플릿 · CSS) · 발맞춤 · ruff · 타입 · 스위치 규칙까지 아홉 가지 통과.
- 끝: 새 코드로 생산 시험 297파일(펜과 묶음을 다 이은 뒤 다시 돌려 4,394개 통과. 하나 틀린 `test_frontend_build.py` 는 늦게 받는 펜 묶음을 못 세던 것이라 시험을 고쳤다). 자재의 브라우저 견주기(요소마다 잰 모양이 모두 같고, htmx 가 스스로 넣는 규칙 한 줄의 차례만 다르다). 서버 · 자재 · 포장 · 재제작의 장부.
- 끝: 현장 화면 스크립트 전부.
- 끝: 여섯 묶음의 서버 코드, 포장 · 자재 · 재제작의 화면 코드, 날짜 되풀이 고침(한 요청 안에서 같은 날짜 글자는 한 번만 바꾸고, 쉬는 날 표가 바뀌면 바로 새 값이 나온다).
- 끝: 현장 화면의 템플릿과 CSS, 부품 판 · 첫 화면 · 공정 탭 · 작업 시트 스크립트. 새 서버 코드가 새 템플릿만 읽는지도 시험이 본다. 옛 화면과 새 화면을 사람 · 기기 · 주소마다 열어 보이는 줄과 싣는 파일의 차례가 같은지 보는 시험은 `test_production_home_fragment_304.py` 에 있다.
- 스위치가 모두 꺼져 있어 지금 돌고 있는 화면은 바뀌지 않는다.

## 옛 것과 일부러 다른 점

- 도면 카드의 보기 모드: 화면 요청이 아닌 곳(예약 작업)에서 물으면 옛 코드는 켜진 프리랜서에게 읽기 전용을 주고, 새 코드는 볼 수 없다고 답한다. 화면과 API 요청에서는 같다.
- 포장: 조회할 때 사용자를 읽는 횟수가 한 번 적다. 주문 문서의 출고 칸이 깨진 주문에 같은 저장을 다시 보내면 옛 코드는 500, 새 코드는 200 을 준다(양쪽 모두 저장하지 않는다). 글자로 담긴 옛 문서와 줄이 아닌 값이 섞인 목록은 옛것과 똑같이 다룬다.
- 자재 입력 창: 고르기 칸을 연 채 목록을 다시 불러와 고른 자재가 사라지면, 옛 코드는 오류를 내고 멈추고 새 코드는 오류 없이 멈춘다. 직원에게는 둘 다 눌러도 아무 일이 없는 것으로 보인다.
- 부품 표시: 도면 수정 요청이 500 으로 끝날 때 서버 기록에 남는 글의 꼴이 조금 다르다. 화면이 받는 답은 같다.
- 현장 화면: 화면을 떠나면 그 화면이 붙인 문서 듣기 · 되풀이 시계 · 지켜보기를 뗀다. 옛것은 계속 듣고 있었다. 펜으로 찍는 도움만은 옛것처럼 남긴다. 생산에서 출고나 시공으로 옮긴 탭에서도 떨린 펜과 오래 댄 펜이 단추를 누른다.
- 현장 화면: 30초마다 새로 받는 시계와 '받은 때'를 고쳐 적는 1분 시계는 화면을 옮길 때마다 처음부터 센다. 옛것은 옮겨도 이어서 셌다. 한 화면에 30초 넘게 있으면 같다.
- 현장 화면: 두 번 도는 것을 막던 옛 표시(`__FOMS_PROD_HOME` 따위) 대신 뿌리에 `data-started-<이름>` 을 남긴다.
- 현장 화면: 가려진 동안 온 신호를 화면이 다시 보일 때 바로 받는다. 옛것은 길면 30초 늦었다(코드를 읽어 안 것이고 시험은 없다).
- 현장 화면: 공장 · 날짜별 [제작 완료]가 거절될 때 서버의 까닭이 묶음으로 오면 옛것은 `[object Object]` 를, 새것은 안의 글을 보여 준다.
- 펜: 그림판을 얻지 못하는 기기에서 옛것은 오류로 멈추고, 새것은 그리지 않고 넘어간다.
- 펜: 도면 '최종 확인' 화면을 먼저 다녀온 뒤에는 옛것에서 생산의 [내 기록 쓰기]가 열리지 않았다. 새것은 열린다.
- 현장 화면: PC 도면 목록 창은 옛 전역 이름 `FomsPcSheet` 를 내놓지 않는다. 부르는 곳이 옛 파일뿐이었다.

## 화면이 갈릴 때 남는 값 (봄)

셸이 화면을 갈아 끼우면 묶음이 처음부터 다시 돈다. 옛 스크립트가 `window.__…` 에 남겨 두던 칸을 하나씩 새 코드와 견줬다.

- 포장, 재제작의 출고 · 접수 · 취소: 봤고 같다. 옛것처럼 `data-foms-run-once` 로 문서에 한 번만 돈다.
- 불량 알리기: 고쳤다. 사진을 올리는 사이에 다른 화면으로 가서 불량 창을 새로 열면, 옛것은 앞 불량을 닫아 알리지 않는데 새것은 끝까지 알렸다. 알리던 불량을 브라우저 창에 두어 옛것과 같게 했다(시험 `defect-send.test.ts`).
- `body` 에 바로 붙는 것: 펜 진단 띠 하나뿐이고 옛것과 같다.
- 부품 판 · 공정 탭 · 첫 화면 · 고치기 · PC 도면 목록 · 재시공 창 · 시트 넘기기 · 재제작 생산 카드: 봤고 같다.
- 확인 창([보류 해제] 따위): 달랐다. 화면이 막 바뀐 때 연 창의 단추가 눌리지 않았다. 창 상태를 문서에 남겨 새 묶음이 이어받게 고쳤다.
- 자재 창의 [+ 자재 추가]: 달랐다. 앞 요청을 기다리다 화면을 옮겼다 돌아오면 누름을 버렸다. '넣는 중' 표시를 창마다 따로 두게 고쳤다.
- 시험: `tests/frontend/production_floor/screen-swap.test.ts` · `tests/frontend/production_materials/screen-swap.test.ts`.

## 계획에서 바꾼 것

1. `production_screen` 스위치를 따로 두지 않고 `production_floor` 의 둘째 단계로 합친다. 그래서 스위치는 일곱이 아니라 여섯이다.
   계획서는 `area_switch.install` 에 겹침 검사가 없다고 보았지만, 지금 바탕은 두 구역이 같은 주소를 달면 `ValueError` 를 내고 `test_endpoints_do_not_overlap` 도 막는다.
   첫 단계에서는 옛 템플릿을 그대로 그려 HTML 을 글자까지 견주고, 그다음에 화면을 옮긴다. 켜는 것은 한 번이다.
2. 펜 기록과 도면 수정 요청은 `owners.md` 6절대로 생산이 옮긴다. 파이썬 열하나는 `R17-added.json` 이 적은 대로 `production_marks` 에 넣는다.
   스크립트 열둘과 `pen-record.css` 는 작업 j10 으로 더한다. 도면 최종 펜 화면도 싣는 파일이라 옛 파일은 남긴다.
3. 계획서가 바탕 파일을 고치라고 한 곳은 고치지 않고 `production-needs.tsv` 에 적는다.
4. z1(뒤에서 도는 일)은 스위치를 운영에서 14일 켠 뒤의 일이라 이번에 하지 않는다.

5. `drawing_arrival` · `drawing_notes_read` · `pen_record` · `drawing_item_link` 는 표에 적었던 `production_marks` 가 아니라 `production_base` 에 둔다. 다른 덩이도 함께 부르기 때문이다.
6. 답을 만드는 파일(`jsonify` 를 부르던 것)은 `routes` 로 옮겼다. `service` 와 `queries` 는 값만 돌려준다.
7. 화면 언어는 요청 그릇에 매달아 둔다(`screen_lang.bind_production_lang`). 부르는 쪽이 그릇을 넘기므로 `service` 가 flask 를 모른다.

## 옛 코드를 지울 때 새 자리로 옮겨야 하는 것

스위치는 view 만 바꾼다. 아래는 옛 Blueprint 와 앱에 달린 채 새 코드에서도 그대로 돈다. 그래서 새 코드에 또 달지 않았다. 옛 파일을 지우는 날 함께 옮기지 않으면 기능이 사라진다.

- 재제작 주소의 켜고 끄는 문(`foms/api/remake.py` 의 `_switch_gate`)
- 답의 언어를 바꾸는 고리(`lang_reply` 의 `reply_body` 를 부르는 after_request)
- 템플릿 전역과 거르개: `T` · `tr` · `tr_html` · `tr_card` · `no_tr` · `prod_lang` · `prod_lang_toggle` · `prod_lang_words` · `production_nav_href` · `production_work_user` · `PRODUCTION_FINISHED_STAGE`
- 단계가 생산으로 넘어올 때 주문 카드를 옮기는 고리(`carry_on_production_entry`, `STAGE_WRITE_HOOKS`) 새 코드에 짝(`production_marks/service/order_card_carry.py`)이 있지만 아직 부르는 곳이 없다. 도면 전달(`foms/services/orders/drawing_fix_transfer.py`)도 옛 함수를 바로 부르므로, 스위치를 켜고 도면을 전달해 봐도 새 코드를 본 것이 아니다.
- 되풀이 요청을 가르는 표에 이름을 올리는 줄(`foms/api/production/orders.py` 의 `COMMAND_REGISTRY.setdefault`)
- 재제작을 등록한 뒤 시공비 기억을 비우는 줄(`live_cache.drop`)은 새 코드에도 있다. 시공비 구역이 기대므로 지우지 않는다.

## 갈림 줄을 넣은 옛 파일

포장(`packing`) 스위치로 갈리는 옛 템플릿이다. 옛 줄은 한 글자도 바꾸지 않고 앞뒤만 감쌌다.

- `templates/construction/dashboard.html` 13줄
- `templates/construction/partials/dashboard_body.html` 231줄
- `templates/construction/partials/dashboard_fragment.html` 9줄
- `templates/partials/shared/css_bundles/foms-packing-factory.html` 1줄
- `templates/partials/shared/css_bundles/foms-packing-factory.html` 5줄
- `templates/partials/shared/js_chains/shipment-entry.html` 35줄
- `templates/shipment/dashboard.html` 9줄
- `templates/shipment/partials/dashboard_fragment.html` 8줄
- `templates/shipment/partials/packing_factory_assets.html` 1줄
- `templates/shipment/partials/packing_factory_assets.html` 3줄
- `templates/shipment/partials/packing_prod_entry.html` 1줄
- `templates/shipment/partials/packing_prod_entry.html` 17줄
- `templates/shipment/partials/packing_sheet.html` 1줄
- `templates/shipment/partials/packing_sheet.html` 55줄

재제작(`remake`) 스위치로 갈리는 것은 `templates/construction/dashboard.html` 12줄 · `construction/partials/dashboard_fragment.html` 8줄 · `construction/partials/remake_report_sheet.html` · `shipment/partials/remake_board.html` 이다.

자재 입력 창은 옛 생산 홈에 갈림 줄을 넣지 않았다. 스크립트를 서른 개 넘게 싣는 조각이라, 고치기만 해도 성능 검사(`perf_scan --guard`)가 막는다. 자재 스위치만 켠 동안에는 옛 창이 새 주소를 부르고, 새 생산 홈을 켜면 `production_materials/partials/home_sheet.html` 로 바뀐다.

## 안내서에서 막히거나 모호했던 것

1. **(이제 바탕에 모두 있다. 처음 볼 때 적은 글이다) `tools/qa/in_step.py` 가 바탕에 없다.** 덩이가 끝났다는 기준에 들어 있어 지금은 그 줄을 채울 수 없다. 이름을 남기는 도구 `leave_names.py` 와 `tests/support/moved_in_place.py` 도 없다. 생길 때까지는 `git diff <옮길 때 커밋> origin/clean/base -- <옛 파일>` 로 보고 "도구로는 못 봄"이라고 적는다. 작업 a3 도 이 도구를 기다린다.
2. **구역 묶음 이름과 스위치 이름이 다르다.** 이 묶음은 스위치가 여섯이다. 명령의 `<스위치>` 자리에 묶음 이름 `production` 을 넣으면 돌지 않는다.
3. **스위치가 없는 폴더(`production_base`)를 어떻게 두는지 안내서에 없다.** 코드를 보니 `routes` 폴더를 두지 않으면 된다. `TITLE` 과 `OLD_AREA` 는 그래도 적어야 한다. 이런 폴더는 `compare_area.py` 와 `area_tests.py` 로 따로 견줄 수 없어, 그것을 부르는 스위치를 견줄 때 함께 본다.
4. **안내서와 `owners.md` 와 계획서가 서로 다를 때의 차례가 일부만 적혀 있다.** 안내서가 계획서보다 먼저라는 말은 있지만 `owners.md` 자리는 없다. 더 나중에 정한 글이라 `owners.md` 를 계획서보다 먼저로 보았다.
5. **가지 이름이 안내서와 다르다.** 받은 지시대로 `clean/production-area` 를 쓴다.
