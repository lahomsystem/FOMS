# AS — 진행 글

**지금 하는 것:** 화면(s1~s3) 마무리. 달라진 템플릿 · CSS 25곳의 까닭을 `R16-screens.by_hand.json` 에 적었다(`moved_same.py` html · css 종료 0). 옛 CSS 와 새 CSS 를 진짜 크롬으로 견주는 시험 `tests/areas/as_board/test_styles_same_real_browser.py` 는 덜 됐다. 지금은 느리고 빨강이라, 다른 점을 읽고 고치는 중이다.
서브에이전트 셋이 사본에서 하던 것은 `as-visits-wip/` 에 그대로 담아 두었다(덜 됨, 아직 확인 전): `p1a.patch`(읽는 화면 준비물 · 장면, `d5dc9acab` 위) · `w1.patch`(AS 접수 나누기, `512fd2713` 위) · `b1.patch`(AS 목록 조회 나누기, `a758a9234` 위). 그 커밋을 받은 사본에서 `git apply` 하면 이어진다. 구역이 끝나면 이 폴더를 지운다.
**다음에 할 것:** ① 크롬 견주기 시험을 초록으로. ② p1a · w1 · b1 을 읽고 시험을 돌려 합치기(`w1` 의 `test_lists/as_visits.txt` 는 저장소 것을 지키고 줄만 더한다). ③ v1 · b2 틀림 시험에서 놓친 것(`as-visits-wip/v1-missed.txt` 11곳 · `b2-missed.txt` 129곳)을 잡는 시험. ④ v2 · w2 · w3 · b3 · f2a · f2b · f2c 맡기기(지시 글은 `as-visits-wip/briefs/`, 일꾼은 `common.md` + `server.md` 또는 `script.md` + 작업 글 한 장을 읽는다). ⑤ 다른 파일이 부르는 이름의 밑줄 떼기. ⑥ 견주기(z1 · z2).

가지 `clean/as-visits`. 계획서 `docs/plans/2026-12-25-r16-as-visits-plan.md`, 작업표 `as-visits-tasks.json`.
스위치는 둘이다: `as_board`(AS 화면 주소 셋) · `as_visits`(AS 저장 주소 열일곱).

## 작업별 상태

| 작업 | 상태 |
|---|---|
| R16-a1 경계 | 끝. `areas.py --list AS` 가 67개로 계획서와 같다. 표 여덟을 하나로 합쳤다 |
| R16-p1 준비물 · 장면 | 저장 쪽 끝(요청 164개, PostgreSQL 두 시각. 옛 대 옛 다름 0, 옛 대 새 다름 0). 읽는 화면 쪽은 하는 중 |
| R16-p2 시험 표 · 저장 모양 시험 | 끝. 시험 89개를 표로 돌리고 저장 모양 시험 23개를 썼다. 목록 전체(옛 코드 · 새 코드)에서 빨강은 둘뿐이고 둘 다 새 서버 코드 몫이다: `test_no_new_lazy_foms_imports`(`service/save.py` 의 함수 안 import 둘), `test_our_new_code_is_clean`(아직 안 나눈 큰 함수). as_board 3452개 · as_visits 2958개 통과. `area_tests.py` 는 견주기 표(p1)가 들어온 뒤 다시 돌린다 |
| R16-c0 빈 틀 | 끝(화면 쪽 `entries.json` 은 f1 에서 함께 만든다) |
| R16-m1 파이썬 옮기기 | 옮김. `same_code.py` 종료 0(다름 0), `test_rev_99` · `test_as_timeline_contract` · `test_new_areas` 89개 통과. 옛 대 새 견주기는 p1 뒤에 |
| R16-f1 · f2 · f3 스크립트 | f1 은 `static/js/cs/as-dashboard.js` 를 `frontend/as_board/` 로 모두 옮겨 손봤다(타입 검사 0, 빌드됨). 옛 스크립트와 견주는 시험 377개(파일마다 옛 것과 새 것을 같은 동작으로 돌려 요청 · 알림 · 화면을 견준다)를 썼다. 함수마다 달라진 까닭과 확인하는 시험도 적었다(`R16-f1.script.by_hand.json` 195개, 껍데기 바꾼 사본에서 모자란 것 0). f3 도 여기서 함께 나눴다. f2 는 아직. `same_script` 는 옛 파일을 여는 껍데기를 못 풀어서, 껍데기 세 줄만 바꾼 사본에서 돌린다 |
| R16-v1 · v2 · w1 · w2 · w3 저장 쪽 손보기 | v1 끝(기록 묶기 함수를 나누고 겹친 상태 읽기를 하나로 모았다. 옛 함수와 견주는 시험 142개 통과). w1 하는 중. v2 · w2 · w3 는 지시 글까지 썼다 |
| R16-b1 · b2 · b3 화면 쪽 서버 손보기 | b2 끝(기록 창 셈을 `round_entries` · `round_card` 로 나눴다. 옛 함수와 견주는 시험 48개, 그 안에서 섞은 주문 480개와 그린 화면 글까지 같다). b1 하는 중. b3 아직 |
| R16-s1 · s2 · s3 화면 | 하는 중. 옮긴 파일은 옛것과 같다(`same_template` 같음 12 · 표대로만 다름 9, `same_css` 19개 모두 같음). 새 코드에서 파일 이름을 찾던 시험의 빨강은 `name_in_page` 로 다 풀었다 |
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
| 사진 올리는 동안 화면 옮기기 | 고쳤다(`attachment-modal.ts`). 떠난 화면의 올리기가 새 화면의 사진 창에 '업로드 완료.'를 적었다. 이제 올리기 시작한 화면의 자리에만 적는다 |
| 완료일 비우기 확인 창(body 에 붙음) | 봤고 같다. 듣기를 창에 묶고, Esc 듣기는 고른 뒤에 뗀다 |
| 되돌렸다는 알림 줄과 1.5초 뒤 접기 | 봤고 같다. 표 안에 있어 화면과 함께 없어진다 |
| 한 번만 묶는 PC 표 · 카드 · 기록 듣기 | 봤고 같다. 누를 때마다 화면에서 값을 읽는다 |
| `data-foms-run-once` 로 싣는 열 개 | f2 에서 옮길 때 같은 방법으로 본다 |

알고 둔 차이 하나: 옛 스크립트는 가능시간을 저장했다는 알림을 처음 연 화면의 띠에 띄워, 탭을 한 번 옮긴 뒤에는 보이지 않았다. 새 스크립트는 지금 화면의 띠에 띄운다.

## 갈림 줄을 넣은 옛 파일

아직 없다.
