# 주문(order) 옛것과 새것 견준 결과

옛 코드와 새 코드를 한 컴퓨터에서 스위치만 바꿔 돌리고 견준 결과다. 준비물 자료만 썼다. 덩이마다 나온 숫자는 `order-progress.md` 의 '덩이마다 어디까지 왔나'에 있다.

## 답 · 화면 · 눌러 본 결과

`tools/qa/compare_area.py` 로 읽기 · 쓰기 · 화면 · 누르기를 견주었다. 읽기와 쓰기는 SQLite 와 PostgreSQL 에서 저마다 돌렸고, 관리자 · 영업 · 도면 · 생산 · 시공 · 회계 · CS · 보기 전용 · 프리랜서 · 협력사 계정으로 같은 주소를 물었다.

| 덩이 | 결과 | 남은 다름 |
|---|---|---|
| order_inbox | 갈래 11 모두 같음 | 없음 |
| order_list | 누르기 17 · 저장 · 휴대폰 읽기 같음 | 화면 HTML 에서 class 와 속성의 차례. 보이는 모양은 같음 |
| order_detail | 누르기 같음 | 스타일 · 스크립트 주소, 단계 색을 class 로 바꾼 자리. 보이는 모양은 같음 |
| order_edit | 누르기 여덟 · 글 넣기 · 막힌 저장 같음 | 태블릿 한 장면의 목록 높이 5~7px. 옛것끼리 견주어도 갈린다 |
| order_new | 보기 7 · 저장 3 같음 | 보기 글의 이름(홍길동)은 일부러 바꾼 것 |
| order_save | 갈래 9 같음 | 시트 장면의 목록 높이는 order_edit 와 같은 까닭 |
| order_stage | 갈래 15 모두 같음 | 없음 |
| order_changes | 갈래 6 모두 같음 | 없음 |
| order_quest | 갈래 5 모두 같음 | 없음 |
| order_field | 갈래 2 모두 같음 | 없음 |
| order_trash | 누르기 2 같음 | CSS 이름을 화면 안으로 좁힌 것 |
| order_lookup | 갈래 1 같음 | 없음 |

`order_rules` 와 `order_upkeep` 은 화면도 주소도 없다. 옛 함수와 새 함수에 같은 값을 넣어 견주는 시험으로 본다.

## 가드로 고친 뒤 다시 눌러 본 결과

듣기와 HTML 넣는 자리를 고친 다음 주문서 · 새 주문 · 주문 상세 · 목록 · 바뀐 내역 · 저장을 다시 눌러 견주었다. 목록 · 바뀐 내역 · 저장과 주문서 보기는 같다. 남은 다름은 넷이고, 새 코드가 틀린 것은 없다.

- 새 주문: 보기 글의 이름(홍길동)과 body 의 class 이름. 둘 다 일부러 바꾼 것이다.
- 주문 상세 태블릿에서 뒤로 간 뒤의 굴림 자리(1370 · 1220): 한 번은 옛것이, 한 번은 새것이 더 컸다. 돌릴 때마다 갈리는 값이다.
- 주문서에서 저장이 막혔을 때 요청 두 개의 차례: 옛것끼리 견주어도 갈린다. 보낸 요청은 같다.
- 휴대폰 주문서를 새로고침한 뒤 품목 날짜 이름표의 안쪽 번호(`erp-fp-label-3` 과 `-5`): 보이는 모양과 달력은 같다. 옛 화면은 달력 스크립트가 늦게 오면 3, 제때 오면 5 가 된다. 달력 스크립트를 0.8초 늦추니 옛 화면만 처음 열 때부터 3 이 나왔다. 새 화면은 네 번 모두 5 였다.

## 옛 화면이 때에 따라 달라지던 것

옛 주문서는 스크립트가 도착하는 차례에 따라 결과가 갈리는 자리가 있다. 새 주문서는 평소에 나오던 쪽으로 늘 같게 움직인다.

- 끼워 넣은 견적서(`?open=erp-estimate`, 태블릿 실측 양식의 견적 탭): 새 화면은 들여다보기만 해서는 주문을 저장하지 않는다. 옛 화면도 평소에는 저장하지 않는다. 손님 이름을 채우기 전에 탭이 열리기 때문이다. 느린 기기가 스크립트를 처음 받을 때만 이름이 먼저 채워져 저장이 한 번 나갔다. 스테이징에서 저장 요청을 붙잡아 두고 열어 본 기록 아홉 번 가운데 다섯 배 느리게 돌린 첫 번째 한 번만 그랬다. 탭을 손으로 열거나 주문서를 고친 뒤에 열면 두 화면 모두 먼저 저장한다.
- 실측 일정 목록의 고른 날 표시: 옛 화면은 일정 답이 주문보다 먼저 오면 파란 테두리를 빠뜨린다. 새 화면은 값을 채운 뒤에 한 번 더 표시한다.

## 스위치를 되돌려도 되는지

`tests/areas/order_rules/test_back_and_forth.py`. 저장 · 되돌리기 · 단계와 할 일 · 쓰다 만 주문 · 임시 저장 · 지운 주문 · 목록 · 받은 요청의 여덟 이야기를 모두 옛것, 모두 새것, 번갈아 두 가지로 돌린다. 답과 모든 표의 줄이 같다(`8 passed`). 새 코드로 저장한 주문을 옛 코드로 이어서 다뤄도 된다는 뜻이다.

## 스위치를 넘기는 순간에 열려 있던 탭

`tools/qa/switch_moment.py`. 다른 화면에 갔다 온 탭과 그 자리에 있던 탭을, 옛것에서 새것으로 또 그 반대로 넘겨 견주었다.

| 덩이 | PC | 휴대폰 |
|---|---|---|
| order_list | 네 가지 같음 | 휴대폰에서는 대시보드로 넘어가 이 화면이 열리지 않는다 |
| order_trash | 네 가지 같음 | 네 가지 같음 |
| order_detail | 휴대폰 화면이다 | 네 가지 같음 |
| order_edit | 갔다 옴 같음, 그 자리는 아래 ① | 갔다 옴 같음, 그 자리는 아래 ① |
| order_new | 아래 ② 만 다름 | 아래 ③ 만 다름 |
| order_stage · order_changes | 새 주문 고치기를 켜 둔 채 갔다 옴 같음, 그 자리는 아래 ① | — |
| order_inbox | 화면 같음(제 스크립트가 없다) | 누를 제안이 없다 |

- ① 모든 화면에 실리는 옛 스크립트가 5초 뒤 안내 상자를 지운다. 오래 열어 둔 탭에서만 숨은 안내 둘이 먼저 지워진 것이다.
- ② 누를 때마다 주문이 새로 생겨 주문 번호가 다르다.
- ③ 1초 뒤에 저절로 저장하는 요청이 어느 장면에 적히느냐만 다르다. 보낸 내용은 같다.
- order_quest · order_field · order_lookup · order_save 는 켜는 것만으로 화면에 새 스크립트가 실리지 않아 볼 것이 없다.
- order_stage 의 강제 변경 창은 현황판 · 실측 · 지방 화면에도 실린다. 현황판에서 창을 쓰다가 다른 화면에 간 사이 스위치를 바꾸고 돌아와, 한 건과 여러 건을 저마다 네 가지(옛 → 옛 · 새 → 새 · 옛 → 새 · 새 → 옛)로 보내 보았다. 모두 한 번씩 보냈다.
- 스위치를 바꾼 뒤에 화면을 옮기면 셸이 조각을 끼우지 않고 문서를 통째로 연다. 되돌린 뒤에도 탭에 남은 새 스크립트가 옛 화면의 단추를 가로채지 않는다.
- 주문 고치기: 새 화면은 값을 다 채운 뒤에 첫 탭을 열고 빈 품목 줄을 만든다. 옛 화면도 거의 늘 그랬지만, 값이 늦으면 견적서가 비거나 고른 실측일의 표시가 빠질 때가 있었다(8번 가운데 3번). 새 화면에서는 늘 채워진다.
- 옛 목록을 보던 탭에 새 목록이 들어오면 화면을 한 번 새로 읽는다. 목록의 휴지통 · 여러 건 적용 · 휴지통의 복원은 스크립트가 실린 뒤에야 보내는 단추가 되어, 그 전에 눌러도 묻지 않고 보내는 일이 없다.

배포 전에 열어 둔 탭: `tools/qa/open_tabs.py origin/clean/base HEAD` → `사라진 표시 가운데 옛 스크립트가 읽는 것 0개`.

## 옛 시험을 새 코드로

열네 스위치를 모두 켜고 주문이 쓰는 시험 파일 632개를 돌렸다: `2 failed, 10913 passed, 14 skipped`. 하나는 새 상세가 새 스크립트를 싣는데 시험이 옛 파일 이름만 찾아서 났다. 스위치에 맞는 이름을 찾게 고치니 네 가지 스위치 조합에서 모두 `16 passed` 다. 남은 하나는 `draft_cookie.py` 가 `flask.session` 을 바로 읽는다는 것이고, 전체 총괄이 받을 때 바꾼다.

## 속도

읽는 주소를 옛것과 새것 번갈아 30번씩(제안과 찾기는 60번씩) 불렀다. 30번에서 느린 쪽 값이 기준을 넘은 여덟 주소는 150번씩 다시 쟀다. 기준은 가운데 값 10%, 느린 쪽 5% 자리 15%, DB 조회 횟수 같음이다.

| 덩이 | 주소 | 가운데 값(ms) | 느린 쪽 5%(ms) | DB 조회 |
|---|---|---|---|---|
| order_list | `/` | 49.9 → 52.2 | 62.7 → 66.4 | 4 → 4 |
| order_list | `/?status=RECEIVED` | 25.3 → 26.3 | 30.3 → 30.6 | 4 → 4 |
| order_list | `/?status=PRODUCTION` | 24.2 → 24.0 | 31.9 → 32.5 | 4 → 4 |
| order_list | `/?status=AS_COMPLETED` | 23.7 → 23.6 | 28.1 → 30.8 | 4 → 4 |
| order_list | `/?status=ALL` | 51.7 → 55.6 | 66.1 → 68.4 | 4 → 4 |
| order_list | `/?search=010-0000` | 57.4 → 59.6 | 68.6 → 76.6 | 4 → 4 |
| order_list | `/?search=%EC%8B%9C%ED%97%98&page=2` | 42.9 → 40.8 | 55.0 → 50.2 | 4 → 4 |
| order_list | `/?filter_product=%EB%B6%99%EB%B0%95%EC%9D%B4%EC%9E%A5` | 49.2 → 51.5 | 58.2 → 60.7 | 4 → 4 |
| order_edit | `/edit/1` | 20.2 → 19.8 | 24.5 → 24.8 | 6 → 6 |
| order_edit | `/edit/6` | 20.4 → 20.0 | 24.4 → 23.7 | 6 → 6 |
| order_edit | `/edit/11` | 22.5 → 20.5 | 26.7 → 24.1 | 6 → 6 |
| order_edit | `/edit/19` | 22.3 → 22.3 | 27.5 → 26.2 | 6 → 6 |
| order_edit | `/edit/24` | 23.5 → 23.6 | 28.7 → 31.3 | 6 → 6 |
| order_edit | `/edit/31` | 24.2 → 23.4 | 28.0 → 28.0 | 6 → 6 |
| order_edit | `/api/foms/fragment/order/1/edit` | 14.3 → 13.9 | 20.5 → 22.7 | 6 → 6 |
| order_edit | `/api/foms/fragment/order/8/edit` | 17.3 → 17.6 | 20.3 → 20.0 | 6 → 6 |
| order_detail | `/erp/orders/1/mobile` | 24.5 → 25.6 | 28.9 → 29.3 | 9 → 9 |
| order_detail | `/erp/orders/4/mobile` | 23.2 → 24.0 | 30.4 → 26.9 | 9 → 9 |
| order_detail | `/erp/orders/7/mobile` | 24.1 → 23.9 | 28.8 → 28.9 | 9 → 9 |
| order_detail | `/erp/orders/10/mobile` | 27.6 → 26.4 | 31.5 → 30.6 | 11 → 11 |
| order_detail | `/erp/orders/14/mobile` | 22.6 → 22.8 | 31.1 → 31.3 | 9 → 9 |
| order_detail | `/erp/orders/23/mobile` | 24.3 → 22.3 | 30.6 → 31.6 | 10 → 10 |
| order_detail | `/erp/orders/6/mobile?return_to=/erp/construction` | 22.0 → 21.8 | 33.7 → 30.9 | 9 → 9 |
| order_detail | `/erp/orders/23/label` | 7.8 → 7.8 | 9.7 → 10.3 | 2 → 2 |
| order_new | `/add` | 15.7 → 14.6 | 22.2 → 20.7 | 3 → 3 |
| order_new | `/add?key=qa-full&step=4` | 14.3 → 15.0 | 17.3 → 17.4 | 3 → 3 |
| order_new | `/add?step=x` | 14.3 → 14.0 | 16.9 → 17.7 | 3 → 3 |
| order_new | `/add?open=erp-order` | 14.4 → 13.7 | 16.8 → 18.3 | 3 → 3 |
| order_new | `/api/erp/order-draft?key=qa-empty` | 6.6 → 6.7 | 8.8 → 8.6 | 2 → 2 |
| order_new | `/api/erp/order-draft?key=qa-submit` | 6.7 → 6.8 | 9.2 → 9.4 | 2 → 2 |
| order_new | `/api/erp/order-draft?key=qa-none` | 7.4 → 7.2 | 9.7 → 9.1 | 2 → 2 |
| order_new | `/api/erp/order-draft/alimtalk/preview?draft_key=qa-full` | 6.5 → 6.4 | 8.4 → 9.2 | 2 → 2 |
| order_save | `/api/orders/1/structured` | 7.0 → 6.6 | 9.3 → 7.7 | 2 → 2 |
| order_save | `/api/orders/6/detail-payload` | 6.2 → 6.5 | 11.0 → 12.3 | 2 → 2 |
| order_save | `/api/orders/12/structured` | 7.6 → 7.5 | 11.1 → 11.0 | 2 → 2 |
| order_save | `/api/orders/20/detail-payload` | 6.0 → 5.8 | 10.8 → 10.9 | 2 → 2 |
| order_save | `/api/orders/26/structured` | 7.9 → 7.3 | 11.7 → 11.4 | 2 → 2 |
| order_save | `/api/orders/31/detail-payload` | 8.5 → 7.5 | 16.5 → 13.0 | 3 → 3 |
| order_save | `/api/orders/37/structured` | 7.2 → 7.2 | 11.7 → 11.0 | 2 → 2 |
| order_save | `/api/orders/43/detail-payload` | 8.0 → 7.7 | 13.0 → 11.6 | 2 → 2 |
| order_changes | `/api/orders/31/events` | 8.2 → 8.0 | 10.5 → 10.8 | 3 → 3 |
| order_changes | `/api/orders/31/events?event_type=DRAWING_ASSIGNEE_SET` | 8.5 → 8.5 | 11.0 → 11.0 | 3 → 3 |
| order_changes | `/api/orders/9/events` | 8.6 → 8.6 | 11.1 → 10.7 | 3 → 3 |
| order_changes | `/api/orders/999999/events` | 6.4 → 6.3 | 11.8 → 10.4 | 2 → 2 |
| order_changes | `/api/orders/1/field-changes` | 10.2 → 11.0 | 18.8 → 14.3 | 4 → 4 |
| order_changes | `/api/orders/change-reason-stats?days=1` | 8.3 → 7.8 | 11.7 → 11.0 | 3 → 3 |
| order_changes | `/api/orders/change-reason-stats?days=%EA%B8%80%EC%9E%90` | 9.1 → 8.6 | 11.2 → 11.0 | 3 → 3 |
| order_changes | `/api/orders/31/change-events` | 12.2 → 11.6 | 21.4 → 14.5 | 5 → 5 |
| order_trash | `/trash` | 13.7 → 13.0 | 17.9 → 18.2 | 3 → 3 |
| order_trash | `/trash?search=trash` | 13.9 → 13.9 | 18.4 → 19.4 | 3 → 3 |
| order_trash | `/trash?search=%EC%8B%9C%ED%97%98trash_old` | 14.5 → 15.0 | 18.9 → 19.4 | 3 → 3 |
| order_trash | `/trash?search=15` | 13.9 → 14.5 | 17.3 → 16.4 | 3 → 3 |
| order_trash | `/trash?search=010-0000-0000` | 16.4 → 16.2 | 26.7 → 28.6 | 3 → 3 |
| order_trash | `/trash?search=%EC%97%86%EB%8A%94%EB%A7%90` | 13.9 → 13.5 | 18.6 → 17.8 | 3 → 3 |
| order_inbox | `/api/erp-actions/badge` | 25.8 → 26.1 | 34.1 → 31.9 | 8 → 8 |
| order_inbox | `/api/erp-actions/inbox?status=all` | 16.7 → 16.4 | 23.8 → 21.7 | 6 → 6 |
| order_inbox | `/api/erp-actions/open?order_ids=2,3,6,19,29,37` | 9.3 → 9.0 | 12.7 → 11.3 | 2 → 2 |
| order_inbox | `/api/erp-actions/open` | 6.1 → 6.0 | 8.8 → 8.7 | 1 → 1 |
| order_inbox | `/api/erp-actions/proposals/1` | 11.8 → 12.3 | 15.9 → 15.6 | 4 → 4 |
| order_inbox | `/api/erp-actions/proposals/3` | 10.0 → 10.2 | 13.3 → 13.5 | 4 → 4 |
| order_inbox | `/api/erp-actions/proposals/5` | 11.7 → 11.4 | 15.1 → 14.7 | 5 → 5 |
| order_inbox | `/api/erp-actions/proposals/7` | 11.2 → 11.2 | 14.8 → 14.9 | 4 → 4 |
| order_quest | `/api/orders/38/quest` | 7.2 → 7.1 | 12.0 → 11.4 | 2 → 2 |
| order_quest | `/api/orders/39/quest` | 7.5 → 8.2 | 11.4 → 11.5 | 2 → 2 |
| order_quest | `/api/orders/37/quest` | 7.8 → 8.2 | 10.6 → 11.1 | 2 → 2 |
| order_quest | `/api/orders/1/quest` | 8.0 → 6.7 | 17.0 → 18.0 | 2 → 2 |
| order_quest | `/api/orders/3/quest` | 6.6 → 6.2 | 9.1 → 8.5 | 2 → 2 |
| order_quest | `/api/orders/15/quest` | 8.1 → 7.5 | 14.1 → 14.3 | 2 → 2 |
| order_quest | `/api/orders/18/quest` | 7.5 → 7.4 | 13.7 → 14.0 | 2 → 2 |
| order_quest | `/api/orders/25/quest` | 7.6 → 7.6 | 9.9 → 10.6 | 2 → 2 |
| order_lookup | `/api/orders/nearby?address=%EC%84%9C%EC%9A%B8%20%EC%96%B4%EB` | 25.5 → 24.9 | 36.7 → 34.0 | 3 → 3 |
| order_lookup | `/api/orders/nearby?address=%EC%84%9C%EC%9A%B8%20%EC%96%B4%EB` | 62.6 → 61.7 | 86.9 → 75.3 | 3 → 3 |
| order_lookup | `/api/orders?start=2026-12-01&end=2026-12-31` | 20.3 → 20.9 | 28.6 → 28.1 | 2 → 2 |
| order_lookup | `/api/orders?start=2026-12-01&end=2026-12-31&limit=3` | 17.5 → 17.4 | 26.6 → 24.4 | 2 → 2 |
| order_lookup | `/api/orders?start=2025-01-01&end=2025-01-31` | 11.6 → 11.8 | 16.2 → 15.8 | 2 → 2 |
| order_lookup | `/api/orders/open-for-customer?name=%EC%8B%9C%ED%97%98cs` | 8.5 → 8.5 | 12.8 → 12.5 | 1 → 1 |
| order_lookup | `/api/orders/open-for-customer?phone=010-0000-0000&exclude_or` | 7.9 → 8.2 | 12.3 → 11.9 | 1 → 1 |
| order_lookup | `/api/orders/open-for-customer?address=%EC%84%9C%EC%9A%B8%20%` | 12.6 → 12.6 | 17.1 → 17.0 | 3 → 3 |

- DB 조회 횟수는 모든 주소에서 같다. 걸린 시간도 모두 기준 안이다.
- order_field · order_stage 는 저장하는 주소뿐이고, order_rules · order_upkeep 은 주소가 없어 재지 않았다.
