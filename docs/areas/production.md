# 생산 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

공장에서 무엇을 언제까지 만들지 보고, 도면마다 누가 어디까지 만들었는지 적는 화면이다. AS 와 재시공으로 다시 만드는 것, 재제작, 불량, 제작에 쓴 자재, 포장(출고 패킹)도 이 탭이 맡는다. 공장에서는 태블릿을 펜으로 누르며 쓰고, 사무실에서는 PC 로 본다. 1공장과 2공장이 있다.

| 누구 | 할 수 있는 일 |
|---|---|
| 관리자 · 반장(계정에 반장으로 체크된 생산팀) | 모든 파트의 도면 카드, 제작 시작 · 보류 · 완료, 완료한 것 되돌리기. 반장은 제 공장 것만 |
| 파트가 정해진 생산팀 계정 | 제 공장에서 제 파트의 도면 카드만 쓴다. 검수 파트는 [제작 완료]도 누른다 |
| 파트도 반장도 아닌 생산팀 | 도면 카드와 공정 칸은 보기만 한다. 불량 알리기 같은 다른 쓰기는 된다 |
| CS · 영업 · 도면 · 시공 · 출고, 팀이 없는 직원 | 보기만 한다. 팀이 있는 사람은 [확인했어요]를 누를 수 있다 |

누가 보는지는 `foms/services/production/home_access.py`, 누가 쓰는지는 `write_access.py` 와 `part_access.py` 가 정한다. 화면과 서버가 같은 함수를 본다.

포장은 따로다. 체크는 관리자와 시공팀, 도면 카드를 쓰는 생산팀(제 공장 줄만)이 하고, 출고 · CS · 영업은 보기만 한다(`foms/services/shipment/packing_access.py`).

## 주소

| 주소 | 하는 일 |
|---|---|
| `/erp/production/home` | 생산 첫 화면. `?tab=` 날짜 · 도면 카드 · 불량 같은 탭, `?day=` 날짜, `?order=` 주문, `?factory=` 공장 |
| `/erp/production/sheet/<주문 번호>` | 작업 시트 |
| `/erp/production/materials` · `/stats` | 자재 목록 · 자재 통계 |
| `/api/orders/<주문 번호>/production/…` | `start` · `steps` · `hold` · `complete` · `uncomplete` · `rework` · `cancel` · `defect` · `date-done` · `factory-done` · `as-done` · `drawing-request` |
| `/api/production/…` | 도면 카드 `part-marks`, 검수 사진 `inspect-photos`, 펜 기록 `drawing-notes`, 급한 알림 `alarms/pending`, 화면 언어 `lang` |
| `/api/production/materials` · `/api/orders/<주문 번호>/production/materials` | 자재 목록 · 도면마다 쓴 자재 |
| `/api/erp/shipment/packing/<주문 번호>` | 포장 읽기 · 저장(`?date=` 를 붙이면 그날 제품만) |

## 주요 파일

**옛 코드(직원이 지금 쓰는 것)**

- 화면: `foms/web/production/`(첫 화면 `home.py`), `templates/production/`, `static/js/production/`, `static/css/contexts/production/`
- 저장 주소: `foms/api/production/`
- 업무 규칙: `foms/services/production/`
- 포장: `foms/api/shipment/packing.py`, `foms/services/shipment/packing_*.py`, `static/js/shipment/foms-packing*.js`, `templates/shipment/partials/packing_*.html`. 이름은 출고지만 생산 탭이 맡는다. 창은 출고 · 시공 · 생산 화면이 함께 쓴다.

포장 창은 둘이다. 한 공장 주문은 목록 창(`foms-packing.js`), 2공장 도면이 섞인 주문은 공장마다 나눈 창(`foms-packing-factory.js`, 그리기는 `-view.js`)이 뜬다. 두 창은 화면의 같은 자리를 쓴다.

**새 코드(만들어 두고 꺼 놓은 것)**

| 이름 | 서버 | 화면 |
|---|---|---|
| `production_materials` 자재 | `foms/areas/production_materials/` | `frontend/production_materials/` |
| `packing` 포장 | `foms/areas/packing/` | `frontend/packing/` · `templates/packing/` |
| `remake` 재제작 | `foms/areas/remake/` | `frontend/remake/` |
| `production_marks` 부품 표시 · 펜 기록 · 도면 수정 요청 | `foms/areas/production_marks/` | 현장 화면에 들어 있다 |
| `production_steps` 제작 단계 | `foms/areas/production_steps/` | 현장 화면에 들어 있다 |
| `production_floor` 현장 화면 | `foms/areas/production_floor/` | `frontend/production_floor/` · `templates/production_floor/` |

함께 쓰는 서버 코드는 `foms/areas/production_base` 에 있고 스위치가 없다.

**시험**: 옛 코드는 `tests/domains/test_production_*.py` 와 `test_packing*.py`, 화면은 `tests/frontend/` 의 `packing` · `production_floor` · `production_materials` · `remake` 다. 구역마다 돌릴 시험은 `tools/qa/test_lists/` 에 적혀 있다.

## 스위치와 지금 상태

- 새 코드는 구역 스위치 여섯 개로 켠다. 위 표의 순서대로 켠다. 관리자 화면 `/admin/area-switches` 에서 고른다.
- 스테이징: 여섯 모두 올라가 있고 꺼 두었다고 `docs/AI_STATUS.md` 12월 31일 '코드 전면 재작성' 줄에 적혀 있다. 실제 값은 DB 에 있어 확인 못 함.
- 운영: 여섯 구역의 새 코드가 아직 없다. `git ls-tree --name-only origin/production foms/areas/` 로 본다.
- 기능 스위치(환경 값): 영어 보기 `FOMS_PRODUCTION_LANG`, 자재 `FOMS_PRODUCTION_MATERIALS`, 급한 알림 `FOMS_PRODUCTION_FLOOR_ALARM`, 펜 기록 `FOMS_PRODUCTION_PEN_RECORD`, 불량 `FOMS_PRODUCTION_DEFECT_BOARD` · `_EXTRA` · `_NOTIFY` · `_TAG`, 재제작 `FOMS_REMAKE_ENABLED`. 자재는 운영에 켰다고 `docs/AI_STATUS.md` 12월 20일 줄에 적혀 있다. 나머지가 서버에서 켜져 있는지는 확인 못 함.

## 꼭 지킬 규칙과 이유

1. **옛 코드를 고치면 새 코드도 함께 고친다.** 한쪽만 고치면 스위치를 켜는 날 고친 것이 사라진다. 맞춘 뒤 `python -X utf8 tools/qa/in_step.py seen <장부 이름> "<옛 파일>"` 로 적는다. 포장 파일은 장부 다섯(`packing` · `production` · `production_floor` · `production_materials` · `remake`)에 함께 적혀 있다. 이름 없는 함수는 `파일:@줄 번호` 로 적혀 있어 줄이 밀리면 `tools/qa/moves/packing/` 의 숫자도 고친다.
2. **늦음은 일하는 날로 센다.** 주말과 공휴일은 뺀다(`late_rule.py`, 사장님 11-21).
3. **생산 탭의 AS · 재시공 건수는 출고 탭과 같아야 한다.** 여러 날 시공하는 주문은 날마다 한 건으로 센다.
4. **생산 화면에는 금액과 입금 이야기를 보이지 않는다.** AS 사유에 섞인 금액 글은 떼고 고장 내용은 남긴다.
5. **제품마다 시공일이 다르면 그날 도면만 보인다.**
6. **생산 화면의 글은 '~해요' 말투로 쓰고, 영어 표(`lang_en`)에도 넣는다.** 표의 열쇠가 한글 글 그대로라, 글만 바꾸면 영어 화면에 한글이 나온다.
7. **포장 창에서 줄을 새로 그리거나 단추를 끌 때는 초점을 지키는 함수를 거친다.** 초점이 창 밖으로 빠지면 Esc 로 닫히지 않는다. 옛 코드는 `foms-packing.js` 의 `keepFocus` · `holdFocus`(공장마다 나눈 창은 `window.FomsPackingFocus` 로 부른다), 새 코드는 `frontend/packing/lib/focus.ts` 다. 안내 글을 펴거나 적던 글을 되돌리는 일은 초점을 되돌리기 전에 한다. 나중에 하면 브라우저가 화면을 밀어 안내가 가려진다.
8. **포장 창이 서버 답을 쓸 때는 아직 그 주문이 열려 있는지 먼저 본다.** 줄 열쇠(`hardware:1` · `item0_body`)는 주문마다 같아서, 앞 주문의 줄을 그린 채 누르면 새 주문에 그대로 저장된다. 목록 창은 `isShowing`, 공장마다 나눈 창은 `st.id` 로 본다. 누른 단추나 적던 칸을 되돌릴 때는 `state.turn`(다른 주문이나 다른 날을 열면 오른다)을 본다. 저장할 때는 화면에 그린 줄의 주문을 `order_id` 로 함께 보내고, 서버는 주소의 주문과 다르거나 목록에 없는 줄이면 아무것도 쓰지 않고 409 로 거절한다.
9. **공장 상차 완료는 그 공장의 제작이 끝난 뒤에만 누를 수 있다**(사장님 11-24).
10. **AS 도면은 이번 차수의 것만 보인다**(사장님 1-02). 고르는 곳은 `as_shown_drawings.py` 하나이고 첫 화면의 AS 줄, 도면 장수, 작업 시트가 함께 쓴다. 지난 차수의 도면이 확실할 때만 숨긴다. 만들 도면이 안 보이는 것이 더 큰 사고다.
    - 지난 접수 건에서 **실제로 다녀온 날보다 먼저 온 도면**만 뺀다. 완료나 미결을 누른 때로 가르지 않는다. 늦게 누르거나 두 번 누르면 그 사이에 온 다음 도면이 숨는다.
    - 다녀온 날은 그 건의 방문일로 본다. AS 표에서 고른 방문일은 기록 줄('방문일 확정: …')에만, 출고 추천으로 잡은 방문일은 접수 건에만 남으니 둘 다 읽는다. 사람이 지난 날로 고른 완료일도 보고, 둘이 다르면 이른 날을 쓴다. 생산 완료나 기사 완료를 누른 날은 다녀온 날이 아니라서 쓰지 않는다.
    - 미결로 다시 가는 AS 는 마지막 방문의 도면만 보이고, 새 도면이 없으면 바로 앞 방문의 도면을 보인다.
    - 그래서 지난 도면이 함께 보일 수 있다: 다녀온 날의 기록이 없는 건, 방문한 날에 올린 도면, 방문 없이 종료하거나 접수를 취소한 건, 어느 차수 것인지 기록이 없는 도면. 한 차수에 도면팀이 두 번 보낸 도면도 둘 다 나온다.

## 전에 문제가 생겼던 곳

- **AS 를 두 번 한 주문에 이미 나간 지난 차수의 AS 도면이 함께 나왔다**(1-02에 고침). 앞 AS 를 끝내지 않고 다시 접수하면 같은 건으로 남아 도면을 가를 수 없고, 그때는 모두 나온다. 처음 고칠 때 완료와 미결을 누른 때로 갈라, 앞 AS 완료를 늦게 누르거나 미결을 두 번 누르면 만들 도면이 숨었다(1-02에 다시 고침).
- **공장마다 나눈 창에서 저장하는 사이 다른 주문을 열면 앞 주문의 줄이 나오고, 누르면 새 주문의 '철물 · 기타' 줄이 바뀌었다**(1-01에 고침). 서버도 막지 않았다. 목록 창에서는 출발 보고가 늦게 거절되면 덜 체크한 새 주문의 출발 단추가 켜졌다.
- **저장이 거절된 뒤 Enter 를 누르고 있으면 같은 저장을 거듭 보냈다**(1-01에 고침). 창 안에서는 누르고 있는 Enter 를 처음 한 번만 듣는다.
- **휴대폰의 출고 · 시공 화면에서 포장 창에 항목을 추가하면 창이 닫히고 주소에 항목 이름이 붙었다**(1-01에 고침). 셸(`erp-shell.js`)은 `method` 없는 폼을 찾기 폼으로 보고 화면을 옮긴다. 창 안에 폼을 만들면 `data-foms-erp-no-shell="1"` 을 단다.
- **포장 창에서 체크 · 누락 사유 · 출발 보고를 저장한 뒤 Esc 로 닫히지 않았다**(1-01에 고침). 공장마다 나눈 창은 항목을 추가한 뒤에도 그랬다.
- **도면 크게 보기의 단추가 펜으로 눌리지 않았다**(12-23, 12-31에 고침). 펜은 누를 때 조금 흔들린다. 단추를 고치면 펜으로도 본다.
- **펜으로 밀면 화면이 움직이지 않았다**(12-23에 고침).
- **사무실이 올린 AS 도면이 작업 시트와 인쇄 종이에 나오지 않았다**(12-22에 고침). 첫 화면 · 작업 시트 · 인쇄 종이를 모두 본다.
- **금액 글이 생산 화면에 나왔다**(12-21, 12-22에 고침).
- **인터넷이 끊기면 포장 창에 영어 오류가 나왔다**(12-31에 고침).

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 이 파일은 `bash tools/qa/cloud_ready.sh` 를 돌리면 생긴다. 시간은 클라우드 컴퓨터(CPU 넷)에서 잰 것이다. 1월 1일에는 포장만 돌렸다. 다른 구역은 이름만 바꾸면 되지만 걸리는 시간은 재지 않았다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 40초 |
| 포장 화면 코드 | `npx vitest run tests/frontend/packing` | 4초 |
| 포장 시험, 옛 코드로 | `python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/packing.txt)` | 2분 |
| 새 코드가 규칙을 지키는지 | `python -X utf8 tools/qa/clean_area.py packing` | 15초 |
| 진짜 브라우저에서 똑같이 눌러 견주기 | 아래 줄 | 2분 |

```bash
. /tmp/foms-env.sh; python -X utf8 tools/qa/same_actions.py packing --old . --new . --new-env FOMS_NEW_AREAS=packing --must-run foms/areas/packing --data production_floor --only "list_check,list_issue,factory_issue"
```

- 포장 시험을 `FOMS_NEW_AREAS=packing FOMS_NEW_AREAS_PARTIAL=1` 로 새 코드에 돌리면 둘이 실패한다(`test_factory_chip_colors.py` 의 `test_one_url_…`, `test_packing_factory_screens.py` 의 `test_css_contracts`). 옛 CSS 목록 파일을 읽는 시험이라 그렇고, 1월 1일의 고침 전에도 같았다.
- 새 화면 코드를 고친 뒤 진짜 브라우저로 볼 때는 `npm run build` 를 먼저 돌린다. 안 돌리면 고치기 전에 만든 화면이 나온다.
- 시험 프로그램(happy-dom)은 꺼진 단추에서 초점이 빠지는 것을 흉내 내지 않는다. 초점을 고치면 크로미엄으로도 본다.

## 지금 하는 것과 다음에 할 것

- 1월 1일 현재 포장 창 Esc 고침(생산-004)과 다른 주문에 섞이지 않게 한 고침(생산-005)은 운영에 올리기 전이다. 004 를 먼저, 005 를 그다음에 올린다.
- 다음: 스테이징의 실제 자료로 옛 화면과 새 화면을 비교한 뒤 스위치를 켤지 사장님께 여쭌다. 새 코드를 운영에 올리는 것은 안전장치 둘을 넣은 뒤에 모든 탭을 한꺼번에 한다(사장님 12-31).
- 새 코드가 옛것과 일부러 다른 점은 `docs/plans/areas/production-progress.md` 에 있다.

## 실제 기기로 사람이 볼 것

- 공장 태블릿의 펜: 쓰기, 지우개, 돋보기, 손바닥을 대고 쓰기, 펜으로 단추 누르기와 화면 밀기
- 태블릿 두 대를 켜 두고: 급한 알림과 종의 숫자, 다른 사람이 시작하거나 끝낸 도면이 내 화면에 뜨는지
- 휴대폰과 태블릿의 포장 창: 공장마다 나눈 창에서 항목을 추가한 뒤 화면 자판이 거슬리게 남아 있지 않은지
