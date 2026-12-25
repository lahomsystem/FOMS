# AS — 진행 글

**지금 하는 것:** 준비물 · 장면(p1), 시험 표(p2), 화면 스크립트 시험(f1), AS 접수 나누기(w1). p1 · p2 · w1 은 서브에이전트가 하고 있다.
**다음에 할 것:** 큰 함수 나누기(v1 · v2 · w1~w3 · b1~b3), 그다음 화면(s1~s3).

가지 `clean/as-visits`. 계획서 `docs/plans/2026-12-25-r16-as-visits-plan.md`, 작업표 `as-visits-tasks.json`.
스위치는 둘이다: `as_board`(AS 화면 주소 셋) · `as_visits`(AS 저장 주소 열일곱).

## 작업별 상태

| 작업 | 상태 |
|---|---|
| R16-a1 경계 | 끝. `areas.py --list AS` 가 67개로 계획서와 같다. 표 여덟을 하나로 합쳤다 |
| R16-p1 준비물 · 장면 | 저장 쪽 끝(요청 164개, PostgreSQL 두 시각. 옛 대 옛 다름 0, 옛 대 새 다름 0). 읽는 화면 쪽은 하는 중 |
| R16-p2 시험 표 · 저장 모양 시험 | 하는 중. `test_lists/as_visits.txt` 가 들어오기 전까지 `test_everything_the_table_names_is_there[as_visits]` 는 빨강이다 |
| R16-c0 빈 틀 | 끝(화면 쪽 `entries.json` 은 f1 에서 함께 만든다) |
| R16-m1 파이썬 옮기기 | 옮김. `same_code.py` 종료 0(다름 0), `test_rev_99` · `test_as_timeline_contract` · `test_new_areas` 89개 통과. 옛 대 새 견주기는 p1 뒤에 |
| R16-f1 · f2 · f3 스크립트 | f1 은 `static/js/cs/as-dashboard.js` 를 `frontend/as_board/` 로 모두 옮겨 손봤다(타입 검사 0, 빌드됨). 옛 스크립트와 견주는 시험과 까닭 적기(`R16-f1.by_hand.json`)가 남았다. f3 도 여기서 함께 나눴다. f2 는 아직. `same_script` 는 옛 파일을 여는 껍데기를 못 풀어서, 껍데기 세 줄만 바꾼 사본에서 돌린다 |
| R16-v1 · v2 · w1 · w2 · w3 저장 쪽 손보기 | w1 하는 중. 나머지는 아직 |
| R16-b1 · b2 · b3 화면 쪽 서버 손보기 | 아직 |
| R16-s1 · s2 · s3 화면 | 아직 |
| R16-z1 · z2 견주기 | 아직 |

## 정한 것

- `owners.md` 에 따라 `as-dashboard-drawing-request.js` 는 f2 에서, `foms-as-drift-banner.css` 는 s1 에서, `foms-as-round-images.css` 는 s3 에서 함께 옮긴다.

## 화면을 갈아 끼운 뒤에도 같은지 본 것

시험은 `tests/frontend/as_board/swap.test.ts` 다. 새 스크립트는 갈아 끼울 때마다 `vi.resetModules()` 뒤에 `main.ts` 를 다시 부른다. 고치기 전 코드로 돌리면 13개 가운데 8개가 빨강이다.

| 본 자리 | 결과 |
|---|---|
| 날짜 저장 줄 세우기(`dateFieldSaveState`) | 봤고 같다. 옛 스크립트도 화면마다 새로 만든다 |
| 저장이 늦게 끝났을 때의 알림 띠 | 고쳤다(`state.ts`). 떠난 화면의 저장이 새 화면의 띠에 글을 적었다. 이제 켤 때의 띠만 쓴다 |
| 방문 가능시간 창(body 에 붙음) | 고쳤다(`availability.ts`). 화면을 떠나면 바깥 누르기와 Esc 로 닫히지 않았고, 돌아와 열면 창이 둘이 됐다. 이제 듣기를 창이 닫힐 때 떼고, 열린 창을 화면에서 찾는다 |
| 완료일 비우기 확인 창(body 에 붙음) | 봤고 같다. 듣기를 창에 묶고, Esc 듣기는 고른 뒤에 뗀다 |
| 되돌렸다는 알림 줄과 1.5초 뒤 접기 | 봤고 같다. 표 안에 있어 화면과 함께 없어진다 |
| 한 번만 묶는 PC 표 · 카드 · 기록 듣기 | 봤고 같다. 누를 때마다 화면에서 값을 읽는다 |
| `data-foms-run-once` 로 싣는 열 개 | f2 에서 옮길 때 같은 방법으로 본다 |

알고 둔 차이 하나: 옛 스크립트는 가능시간을 저장했다는 알림을 처음 연 화면의 띠에 띄워, 탭을 한 번 옮긴 뒤에는 보이지 않았다. 새 스크립트는 지금 화면의 띠에 띄운다.

## 갈림 줄을 넣은 옛 파일

아직 없다.
