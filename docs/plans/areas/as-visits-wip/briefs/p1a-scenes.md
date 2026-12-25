# as_board 갈래와 장면

자료는 `tools/qa/fixtures/as_board.py`. 장면 이름은 주소 파일에 적힌 주소다(한글은 풀어 적었다).
읽기 = `as_board_read.txt`, PC = `as_board_screens_pc.txt`(PC · 태블릿), 폰 = `as_board_screens_phone.txt`.
`>>` 뒤는 화면에서 누르는 것이다. 읽기 주소는 온 페이지와 조각을 함께 견준다.
태블릿은 표 대신 카드를 보여 주고 기록 창이 없다. 그래서 기록 창 장면을 태블릿에서 돌리면 그 주문의 카드와 카드 단추(사진 · 일정 변경 · 글자 크기)를 견준다.
눌러 보는 장면(`tools/qa/behave/as_board.py`) 칸은 비워 두었다. 화면 작업 뒤에 만든다.

## 목록

| 갈래 | 읽기 | 화면 | 눌러 보기 |
|---|---|---|---|
| 탭: 미완료 · 완료 · 영업 택배 | `/erp/as`, `?tab=incomplete`, `?tab=completed`, `?tab=sales_delivery`, 없는 탭 | PC · 폰 `/erp/as`, `?tab=completed`, `?tab=sales_delivery` | |
| 묶음: 방문 확정 · 미결 · 미배정 · 유상 미확정 | `?tab=incomplete&bucket=visit_confirmed` · `pending` · `unassigned` · `paid_unconfirmed`, 없는 묶음, 완료 탭에 붙은 묶음 | PC · 폰 `?bucket=visit_confirmed`, `pending`, `paid_unconfirmed`, PC 요약 알약 누르기 둘 | |
| 상태 | `?status=AS_RECEIVED`, `AS`, `AS_COMPLETED` | PC `?status=AS&q=시험손님` | |
| 담당 | `?manager=시험프리`, 없는 담당 | PC · 폰 `?manager=시험프리` | |
| 날짜 | `?date=2026-12-19`, `&open_map=1`(지도로 넘어감) | PC `?date=2026-12-19&q=홍길동` | |
| 유상 · 무상 · 미정 | `?billing=paid`, `free`, `undecided` | PC `paid`, `undecided`, 폰 `paid` | |
| 영업 택배 거르기 | `?tab=sales_delivery&q=김철수영업` | 위 영업 택배 탭 장면 | |
| 내 것만 | `?mine=1`, `@sales ?mine=1` | PC `?mine=1` | |
| 협력사 고르기 | `@cs_manager ?partner_org=1`, `all` | | |
| 검색 1: "영업택배" 라는 말 | `?q=영업택배`, `?q=영업/택배` | PC · 폰 `?q=영업택배` | |
| 검색 2: 손님이 하나뿐 | `?q=김철수유상`, `?q=이영희완료`, `?focus_order=3` · `14` · `20` | PC · 폰 `?q=김철수유상` | |
| 검색 3: 그 밖 | `?q=이영희`, `?search=이영희`, 내용으로, 번호로, 없는 손님 | PC · 폰 `?q=이영희`, 없는 손님 | |
| 차례 | `sort_key=received` · `visit` · `completed` | PC `sort_key=visit&sort_dir=asc` | |
| 쪽 넘기기 | `?page=2`, `99`, 글자 | PC · 폰 `?page=2` | |
| PC 표 | 읽기 주소 모두 | PC · 태블릿 장면 모두 | |
| 휴대폰 카드 | (도구가 폰 쿠키를 심지 않아 안 나온다) | 폰 장면 모두 | |
| 조각 | 읽기 주소마다 도구가 함께 부른다 | | |
| 뒤늦게 싣는 표 | `?as_pc_table=1` 셋 | | |
| 기사가 열었을 때 | `@as_installer /erp/as`, `@installer /erp/as` | 기사님 전용 화면은 휴대폰에서만 나온다: 폰 같은 주소와 완료 · 지역 보기 누르기, PC `@as_installer ?q=홍길동`(사무실 화면) | |
| 협력사 | `@partner /erp/as`(다른 화면으로 넘어감) | | |
| 프리랜서 | `@freelancer /erp/as` | PC · 폰 `@freelancer /erp/as` | |
| 읽기만 하는 사람 | `@viewer /erp/as?q=홍길동` | PC · 폰 같은 주소 | |
| 그 밖의 사람 | `@production`, `@sales`, `@accounting` | PC `@production`, `@sales`, 폰 `@sales` | |
| 일정이 바뀐 알림 | | PC `?q=홍길동묶음`, 안내 닫기, 알림 알약 | |

## 기록 창

| 갈래 | 읽기 | 화면 | 눌러 보기 |
|---|---|---|---|
| AS 를 한 번 받은 주문 | `timeline/3`, `timeline/14` | PC · 폰 3번 펼치기 | |
| 두 번 받은 주문 | `timeline/47` | PC · 폰 47번 펼치기, PC 앞 건 펼치기 | |
| 방문 없이 끝난 건 | `timeline/16`, `timeline/51` | PC 16번 · 51번, 폰 16번 | |
| 취소한 건 | `timeline/17`(기록이 없어 404), `timeline/18`(앞 건만 남음) | PC 18번 | |
| 옛 꼴 기록만 있는 주문 | `timeline/55`, `56`, `57` | PC 55 · 56 · 57번, 폰 55 · 56번 | |
| 사진이 붙은 줄 | `timeline/19` | PC · 폰 19번 펼치기, 사진 누르기 | |
| `readonly=1` | `timeline/19?readonly=1` | PC 같은 주소 | |
| 묶은 일정 · 영업 택배 · 비용 | `timeline/23`, `31`, `10`, `40` | 폰 23번, PC 8번 비용 칸 | |
| 사람마다 | `@as_installer`, `@installer`, `@partner`, `@freelancer`, `@viewer` | PC `@viewer`, `@freelancer` | |
| 없는 주문 · AS 가 아닌 주문 | `timeline/99999`, `timeline/20` | | |
| 카드 상세 | `card-detail/3` 등 14개 | 폰 상세 단추 누르기 | |
