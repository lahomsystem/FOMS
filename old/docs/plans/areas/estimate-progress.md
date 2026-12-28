# 견적 계산기 — 진행 글

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/estimate` 하나다.

**order_estimate 덩이 끝 · estimate 덩이 끝 · estimate_catalog 덩이 끝**(12-27)

- `area_gate.py order_estimate --skip smoke` → `통과 12 · 실패 0 · 도구 없음 0 · 건너뜀 2`. `estimate` 도 같다. `estimate_catalog` 는 `npm_test` 를 앞에서 통째로 돌려 빼고 `통과 11 · 실패 0 · 도구 없음 0 · 건너뜀 3`.
- `smoke_select.py --since-ref 503bbcb53 --run` → `3 failed, 41541 passed, 394 skipped`. 둘(`test_settlement_channel_export_scope.py` · `test_outbound_watch.py`)은 바탕 `503bbcb53` 에서도 이 컴퓨터에서 똑같이 실패한다. 하나(`test_audit_coverage_inventory.py`)는 비고 묶음 저장이 기록을 남기지 않는 것으로, 옛 코드도 그래서 까닭을 적어 올리고 다시 돌려 통과했다.
- `compare_area.py order_estimate . all` → `갈래 2 · 같음 2 · 다름 0 · 못 돎 0`.
- 계산기(`estimate`): 누르기 15묶음(PC 11 · 휴대폰 2 · 태블릿 2)과 저장 갈래 둘(80건씩)이 모두 같다. 화면 57장은 'CSS 규칙만' 다르다고 나오는데, 잰 모양은 모두 같다는 뜻이다. 서버가 준 화면 10건은 두 곳이 달라 '화면 HTML' 로 나온다. 한 번도 보이지 않던 빈 상자(`#savedEstimatesMoreWrap`)를 없앴고, 두 번 바꿔 적던 따옴표(`data-categories`)를 한 번만 바꾼다. 보이는 것과 하는 일은 같다.
- 제품 설정(`estimate_catalog`): `갈래 11 · 같음 8 · 다름 3 · 못 돎 0`. 다른 셋은 화면 갈래이고 모두 'CSS 규칙만'이다.
- `feature_match.py … --seen` → `모두 557줄 · 채워진 것 557`.
- `switch_moment.py`: 제품 설정은 PC 에서 `비교 4 · 다름 0`. 계산기는 PC · 휴대폰에서 다녀온 탭은 같고, 그 자리에 있던 탭은 5초 뒤 저절로 사라지는 '선택된 제품 정보' 상자만 다르다(스위치를 바꾸는 동안 5초가 지난다). 두 화면은 옮겨 갈 때마다 통째로 다시 읽혀 옛 스크립트와 새 스크립트가 한 탭에 함께 있지 않는다.
- `side_by_side.py`: 제품 설정은 7장 모두 같다. 계산기는 PC · 태블릿 6장이 같고, 휴대폰 4장은 클라우드 컴퓨터에서 머리글 글자가 1px 아래에 그려졌다. 이 화면은 글꼴 파일을 싣지 않아 그 컴퓨터에 깔린 글꼴로 그리는데, 윈도우에서 다시 찍으니 네 장 모두 옛 화면과 같았다. 진짜 휴대폰에서 한 번 봐 두면 좋다.

**옛것과 일부러 다르게 한 것**

- 옵션 · 비고 · 제품 이름에 ① · ² 처럼 숫자로 읽을 수 없는 글자가 있을 때: 옛 화면은 그 목록을 통째로 비웠고(제품 이름이면 제품 설정이 열리지 않았다), 새 화면은 그대로 보여 준다(`foms/areas/estimate_catalog/service/display_order.py` 의 `name_key`, 시험 `tests/areas/estimate_catalog/test_name_order.py`). 그 밖의 이름은 차례가 같다.
- **(금액이 달라짐)** 옵션 이름에 큰따옴표(`"`)가 있을 때: 옛 계산기는 고르기 칸의 값이 따옴표에서 끊겨 그 옵션 값을 금액에서 빠뜨렸고, 새 계산기는 더한다(`frontend/estimate/form/option-row.ts` ↔ 옛 `static/js/wdcalculator/primary-form.js:1004~1027`). 켜기 전에 단가표에 이런 이름이 있는지 보고 알린다.
- 휴대폰에서 편집 상자가 닫히는 0.28초 사이에 저장된 견적을 부를 때: 옛 화면은 앞 견적의 쿠폰과 배송비가 남았고, 새 화면은 상자를 먼저 제자리에 두고 부른 견적의 값을 채운다(`frontend/estimate/phone/saved-sheet.ts`).
- 견적을 주문에 이은 바로 뒤에 견적 DB 가 끊길 때: 옛 서버는 이어 놓고 실패했다고 답했고, 새 서버는 번호를 먼저 받아 두어 이었다고 답한다(`foms/areas/estimate/service/order_link.py`). 기록은 둘 다 남는다.

끝난 덩이끼리 기대는 것: 계산기는 단가표를 `estimate_catalog/service/for_screens.py` 로 읽는다. 계산기만 먼저 켜도 되지만 단가표 서버 폴더는 함께 올려야 한다.

**다음에 할 것**: 이 구역에는 남은 일이 없다. 전체 총괄이 받아 넓은 검토를 하고 스테이징에서 본다. 배포 전에 열어 둔 탭(`open_tabs.py`)은 운영 커밋이 정해지면 본다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R13-a0 도구 고치기 | 하지 않음 | 구역 총괄은 도구를 고치지 않는다. 도구가 못 옮기는 스크립트는 손으로 옮긴다 |
| R13-a1 빈 틀 | 됨 | 스위치 셋: `estimate_catalog` · `order_estimate` · `estimate`. 화면 묶음 이름은 폴더 이름으로 시작해야 해서 `estimate` 와 `estimate-catalog` 로 지었다 |
| R13-p1 · p2 준비물과 장면 | 됨 | 장면 표는 `tools/qa/behave/estimate.py` · `estimate_touch.py` · `estimate_catalog.py` 다 |
| R13-t1 시험 목록 | 됨 | 옛 셈과 새 셈에 같은 값을 넣어 견준다. 화면 셈 4,583건 · 화면 합계 3,000건 · 서버 셈 4,391건 · 서버 합계 3,000건에서 다름 0. 일부러 틀린 42곳이 모두 빨개졌다 |
| R13-c0 바탕 문 | 됨 | 계산기 DB 문 `get_estimate_db` 가 `foms/core/db.py` 에 이미 있다 |
| R13-s1 단가표 서버 | 됨 | 옛것과 새것에 같은 요청을 보내 답 · 저장된 줄 · 기록을 견준다(`tests/areas/estimate_catalog`, 31 passed).  |
| R13-k1 단가표 화면 | 됨 | 진짜 브라우저로 PC 5묶음 · 휴대폰 · 태블릿을 견주어 모두 같다 |
| R13-s3 주문 견적서 미리 보기 | 됨 | 주소 하나를 옮겨 달았다. 주문 4,000가지로 옛것과 새것의 견적서가 같은지 견준다(`tests/areas/order_estimate`, 9 passed). 돈 읽기 함수 일곱과 실측 담당 전화는 옛 자리(`foms/services`)에서 부른다. `borrowed.json` 은 `foms/api` · `foms/web` 을 빌릴 때만 적는 표라 쓰지 않는다 |
| R13-s2 계산기 서버 | 됨 | 관리자와 프리랜서로 같은 요청을 보내 답 · 저장된 줄 · 이력 · 주문 문서 · 기록을 견준다(`tests/areas/estimate`, 44 passed). 주문 문서를 고치는 자리 하나를 `test_rev_99.py` 기준에 더했다(48 → 49) |
| R13-j1-py 서버 셈 | 됨 | `foms/areas/estimate/service/pricing.py`. t1 이 함께 견준다 |
| R13-j1 ~ j6 계산기 화면 | 됨 | 옛 화면을 통째로 켜서 견준다(`tests/frontend/estimate`: 금액 56 · 입력 칸 31 · 저장 28 · 고르기 창 24 · 목록 23 · 휴대폰 8 · 화면 7 · 태블릿 6 passed). |
| R13-e1 계산기 템플릿과 갈림 줄 | 됨 | 새 템플릿을 옛 주소에 물렸고 CSS 를 모두 옮겼다. 옛 선언이 하나도 빠지지 않았는지 `test_styles_kept.py` 가 본다 |
| R13-z1 전체 견주기와 일부러 틀리기 | 됨 | 결과는 맨 위에 적었다 |

## 정한 것과 까닭

- 주문 견적서를 따로 저장하는 주소 다섯은 옮기지 않는다. 계획서에서 정한 대로다. 옛 코드가 그대로 답하고, `order_estimate` 는 미리 보기 하나만 맡는다. 그래서 `R13-s3.json` 표에서 `issued` 둘과 `numbers` 를 뺐다.
- `move_script.mjs` 는 j1 · j2 · j4 · j5 표를 읽다가 멈춘다. 같은 이름이 한 파일에 여럿이고 줄 번호도 달라졌기 때문이다. 나머지 표도 '다름'이 많아 계산기 화면은 함수마다 옛 줄을 보며 손으로 옮기고, 옛 조각과 새 조각을 함께 돌리는 시험으로 같은지 확인한다.

- 계산기 조각을 이어 주던 껍데기(`composition.js`)는 옮기지 않는다. 새 모듈끼리 바로 불러오고, 함께 쓰는 값은 한 모듈에 둔다. 그래서 껍데기를 거쳐 돌던 node 검사 58개를 새 길로 돌리는 일은 하지 않고, 옛 조각과 새 모듈에 같은 값을 넣어 견주는 시험과 화면 견주기로 확인한다.
- 화면에 없는 요소만 다루던 옛 코드는 옮기지 않는다: 찾기 결과 창(`#searchResults`), 제품 고르기 칸(`#productSelect`)과 계산 단추(`#calculateBtn`), 휴대폰 목록의 '더 보기'와 '접기'(늘 숨어 있거나 보일 수 없다), 끼운 계산기에서 견적을 고르면 목록을 닫던 자리(단추가 누른 일을 위로 보내지 않아 옛 화면에서도 돌지 않았다).
- 옛 코드는 비고 묶음을 저장할 때 단가표 기록을 남기지 않는다. 똑같이 옮겨야 하므로 고치지 않았다.
- 계산기 화면은 단가표를 `estimate_catalog/service/for_screens.py` 로만 읽는다. 계산기를 먼저 올릴 때는 단가표 서버 폴더도 함께 올리되 단가표 스위치는 꺼 두면 된다.
- 워커가 단가표를 읽는 `queries/worker_read.py` 는 아직 아무도 부르지 않는다. 옛 `foms/services/wdcalculator/catalog.py` 를 지울 때 부르는 쪽을 이리로 돌린다.
- 옛 화면이 옛 스크립트를 어떤 차례로 싣는지만 보던 시험은 `tests/domains/test_wdcalculator_old_page_scripts.py` 와 `…_old_page_state.py` 로 떼었다. 새 화면은 그 파일들을 싣지 않으므로 옛 코드로만 돌린다. 확인하는 내용은 한 줄도 빼지 않았고, 옛 코드를 지울 때 함께 지운다.

## 갈림 줄

없다. 스위치가 옛 주소를 새 화면 함수로 바꿔 준다.

## 남은 것

없다.

