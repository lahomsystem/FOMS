# 시공 완료 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

시공을 끝낸 집의 사진을 날짜별로 보는 화면이다. 고객 사인, 기사님이 남긴 말, 못 끝낸 것도 함께 본다. AS 를 다녀온 날, 일부만 끝낸 날, 갔다가 못 한 날, 재시공한 날도 저마다 한 줄로 나온다.

주소는 하나지만 기기와 사람에 따라 화면이 다르다. PC 와 태블릿은 완료 목록 · 자세히 · AS 목록 세 칸이고, 휴대폰은 보는 사람에 맞춰 세 가지로 바뀐다.

| 누구 | 보는 것 |
|---|---|
| 시공팀 | 자기가 맡은 집만. 시공 사진을 더 올릴 수 있다 |
| 영업팀 · 실측팀 · 명부에 있는 프리랜서 | 자기 고객만 |
| 관리자 · CS 등 그 밖의 직원 | 전체. 시공 기사와 영업 담당으로 거를 수 있다 |

누가 무엇을 보는지는 `completion_view_for`(옛 코드 `foms/services/cs/completion_feed.py`, 새 코드 `foms/areas/completion/service/feed.py`)가 정한다. 사진을 올릴 수 있는지는 `foms/services/files/upload_authz.py` 의 `category_upload_allowed` 가 정한다.

## 주소

| 주소 | 하는 일 |
|---|---|
| `/erp/completion` | 화면. `?q=` 찾기, `?focus_order=` 주문 하나 |
| `/api/orders/completion` | 목록. `?period=recent` 최근 30일, `older` 그보다 지난 것, `?worker=` · `?manager=` 사람 고르기 |
| `/erp/completion/tablet-sheet/<주문 번호>` · `/erp/completion/export.csv` · `/api/orders/<주문 번호>/cash-receipt/issue` | 화면에 단추가 없는 옛 기능 셋. 새 코드에는 넣지 않았다 |

사진 더 올리기와 AS 접수, 비용 청구는 다른 탭의 주소를 부른다.

## 주요 파일

**옛 코드**

- 서버: `foms/web/cs/completion_dashboard.py`(화면), `foms/api/cs/dashboard.py`(목록), `foms/services/cs/completion_*.py`
- 화면: `templates/cs/completion_dashboard.html` 과 `templates/cs/partials/completion_*.html`, `static/js/cs/completion-*.js`, `static/css/components/foms-completion-*.css`
- PC 는 `completion-desk.js`, 휴대폰은 `completion-cards.js`, 사진 크게 보기는 `completion-viewer.js`, 시공자마다 묶은 사진은 `completion-photo-groups.js` 가 그린다.

**새 코드**: 구역 이름은 `completion`. 서버 `foms/areas/completion/`, 화면 `frontend/completion/` · `templates/completion/`.

**함께 쓰는 파일**: 공동 시공 사진을 누구 칸에 넣을지는 `foms/services/construction/photo_products.py` 의 `group_photos` 가 정한다. 옛 화면과 새 화면이 이 답을 그대로 그린다. 공용(11조) 파일이고 시공 탭도 쓰니, 고치기 전에 총괄에게 알린다.

**시험**: `tests/domains/test_completion_*.py`, `tests/domains/test_joint_photo_groups.py`, `tests/postgres/test_completion_*.py`, 화면은 `tests/frontend/completion`. 돌릴 시험은 `tools/qa/test_lists/completion.txt` 에 있다(공동 시공 사진 시험은 이 목록에 없어 따로 돌린다).

## 스위치와 지금 상태

- 새 코드는 구역 스위치 `completion` 하나로 켠다. 관리자 화면 `/admin/area-switches` 에서 고른다.
- 새 코드는 스테이징과 운영에 모두 올라가 있다. `docs/AI_STATUS.md` 12월 31일 '코드 전면 재작성' 줄에는 꺼 두었다고 적혀 있다. 실제 값은 DB 에 있어 확인 못 함.

## 꼭 지킬 규칙과 이유

1. **옛 코드를 고치면 새 코드도 함께 고친다.** 한쪽만 고치면 스위치를 켜는 날 고친 것이 사라진다. 맞춘 뒤 `python -X utf8 tools/qa/in_step.py seen completion` 으로 장부에 적는다.
2. **줄의 날짜는 그날 한 일의 기록에서 온다.** 주문의 지금 상태로 줄을 넣거나 빼지 않는다. 시공을 끝낸 뒤 AS 가 접수돼도 본 시공일에는 시공 사진이 보여야 한다(사장님 12-22).
3. **시공자는 본 시공자 칸에서 읽는다**(`foms/services/shipment/main_installers.py`). 지금 시공자 칸은 AS 중이면 AS 기사라서 처음 시공한 사람이 아니다.
4. **AS · 재시공이 남은 집은 '끝남'에 세지 않는다**(사장님 12-21).
5. **목록을 30일이나 200건에서 자를 때는 빠지는 집이 없는지 본다.** 기준은 시공일이다.
6. **공동 시공 사진**
   - 사진을 누가 올렸는지의 기록과 사진마다 적힌 제품(`construction.photo_items`)은 바꾸지 않는다. 화면에서 묶는 법만 바꾼다.
   - 제품마다 시공자를 나누지 않은 집: 안 올린 사람이 있으면 칸 하나에 모두의 이름을 적고 누가 올렸는지 옆에 적는다(사장님 2027-01-02 "1명이 올려도 이름 같이 표기"). 모두 올렸으면 사람마다 나눈다(사장님 12-29).
   - 둘이 함께 맡은 제품의 사진은 누가 올려도 두 사람 이름의 칸에 넣는다.
   - 제품마다 시공자를 나눈 집에서 혼자 맡은 제품은 그 사람 칸에 넣는다. 빈 칸의 '사진 없음'은 그 제품 사진이 빠졌다는 뜻이라 남긴다.
   - 사무실이 올린 사진, 여러 제품이 함께 나온 사진, 명단에 없는 사람이 올린 사진은 따로 묶는다.
7. **PC 와 휴대폰을 둘 다 본다.** 그리는 코드가 따로 있다.

## 전에 문제가 생겼던 곳

- **최근 30일 목록이 200건에서 잘려 어제 끝낸 집이 빠졌다**(12-21에 고침).
- **AS 가 접수되면 본 시공 사진이 사라졌다**(12-18, 12-22에 고침).
- **시공 완료 알림을 눌러도 AS · 재시공이 열린 집은 사진이 나오지 않았다**(12-22에 고침).
- **탭을 오갈 때 같은 단추가 여러 번 눌렸다**(12-19에 고침).
- **폰을 눕히면 큰 사진이 눌려 사라졌다**(12-29에 고침).

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 이 파일은 `bash tools/qa/cloud_ready.sh` 를 돌리면 생긴다. 시간은 클라우드 컴퓨터(CPU 넷)에서 잰 것이다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 완료 화면 시험과 공동 시공 사진 시험 | `python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/completion.txt) tests/domains/test_joint_photo_groups.py` | 30초 |
| 화면 코드 | `npx vitest run tests/frontend/completion` | 4초 |
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 25초 |
| 옛 화면과 새 화면을 찍어 견주기 | `python -X utf8 tools/qa/side_by_side.py completion <그림 폴더> --sizes pc,phone` | 재지 않음 |

- 준비물 자료(`tools/qa/fixtures/completion.py`)에는 공동 시공한 집이 없다. 그 화면을 보려면 `shipment.construction_workers` 에 두 사람을 넣은 집을 더해 찍는다.

## 지금 하는 것과 다음에 할 것

- 1월 2일 공동 시공자 이름 함께 표기(시공 완료-002)는 운영에 올리기 전이다.
- 알고 있는 것: 제품을 나눈 집에서 혼자 맡은 제품과 함께 맡은 제품이 둘 다 있는 사람이 제품을 고르지 않고 올리면, 어느 제품 사진인지 알 수 없어 그 사람 이름만 적는다. 명단에 없는 기사나 사무실만 올렸을 때는 시공자 이름 칸에 '사진 없음'이 남는다.

## 실제 기기로 사람이 볼 것

- 휴대폰에서 사진 크게 보기: 시공자가 셋 이상이라 이름이 길 때의 띠, 눕혔을 때, 손가락으로 벌려 키우기
