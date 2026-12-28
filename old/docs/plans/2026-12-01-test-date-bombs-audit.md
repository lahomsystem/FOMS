# 날짜에 깨지는 시험 점검 — 2026-12-01
> 사용자 요청("날짜에 깨지는 시험 더 찾기"). 11-30 에 승인 대기 화면 시험 3개가 달력 때문에 누구에게나 깨져 푸시가 막혔던 일의 후속이다.

## 1. 방법
파이썬 시계를 가짜 날짜로 옮겨 전체 시험(`--ignore=tests/visual`, 약 24,700개)을 돌린다. 시계는 멈추지 않고 그 날짜에서부터 흐른다.

```
pip install time-machine          # 저장소 의존성에는 넣지 않았다 — 점검할 때만 깐다
# future_clock.py (PYTHONPATH 에 둔다)
import datetime, os, time_machine
raw = os.environ.get("FUTURE_NOW")
if raw:
    time_machine.travel(datetime.datetime.fromisoformat(raw).replace(tzinfo=datetime.timezone.utc), tick=True).start()

FUTURE_NOW=2027-01-25T03:00:00 python -m pytest -q --ignore=tests/visual -p no:playwright -p future_clock -n auto --dist loadfile
```

- `-p future_clock` 이라 conftest 가 앱을 import 하기 전에, xdist 일꾼마다 켜진다.
- **검증**: 고치기 전 코드(11-30 사고)에 `2026-11-29T12:00` 을 주면 8 통과, `2026-11-30T01:30` 을 주면 같은 3개가 실패했다.
- `libfaketime`(LD_PRELOAD)은 쓰지 않았다. DB 시계까지 속여 더 충실하지만, 앱을 띄운 프로세스가 끝날 때 멈추거나(단조 시계까지 속일 때) `time.sleep` 이 `EINVAL` 로 죽었다(단조 시계를 빼면).

## 2. 찔러 본 날짜(UTC)와 결과
| 이름 | 가짜 시각 | 뜻 | 실패 |
|---|---|---|---|
| kst_midnight | 2026-12-02 15:30 | 한국 자정 직후(UTC 와 날짜가 다른 시간) | 2 |
| plus8w | 2027-01-25 03:00 | 8주 뒤 | 4 |
| year_cross | 2026-12-31 15:30 | 한국 1월 1일 0시 30분 | 5 |
| month_end | 2027-01-31 03:00 | 월말 | 4 |
| plus7m | 2027-07-01 03:00 | 7개월 뒤 | 7 |
| leap_day | 2028-02-29 03:00 | 윤일 | 8 |
| plus3y | 2030-01-10 03:00 | 3년 뒤 | 8 |

## 3. 진짜 날짜 의존 — 다섯 군데(시험 6개)
처음 깨지는 날은 시험 하나씩 이분법으로 찾았다(한국 정오 기준).

| 처음 깨지는 날 | 시험 | 원인 | 고침 |
|---|---|---|---|
| 2027-01-01 | `tests/security/test_partner_as_intake_v2.py::test_completed_as_shows_reception_and_completion_history` | `"완료 2026-"` — 올해를 글자로 못 박음 | 날짜 꼴(`완료 \d{4}-\d{2}-\d{2}`)로 확인 |
| 2027-03-23 | `tests/security/test_brain_review_access.py` 2개(`test_recheck_confirm_over_http` · `test_the_page_shows_inbox_and_recheck_tabs_with_scoped_counts`) | 합성 재료의 확인한 날(2026-10-01, 주기 180일)과 길의 실제 달력 | 준비 코드가 API · 화면의 시계를 합성 날짜(`NOW` · `TODAY`)에 묶음 |
| 2027-06-01 | `tests/security/test_partner_construction_calendar.py::test_own_orders_marked_per_day_and_listed_without_other_company` | 달력이 6개월 밖의 달을 이번 달로 바꾸는데 화면 길은 실제 오늘을 읽음 | 그 시험에서 달력 서비스의 오늘을 `_TODAY` 에 묶음 |
| 2027-07-07 | `tests/domains/test_settlement_channel_api.py::test_sync_enqueues_and_writes_audit` | 백필 시작일 `"2026-06-01"` — 400일 소급 한도 | 오늘에서 180일 전으로 계산 |
| 해마다 1월 1 · 2일 | `tests/domains/test_cs_graft_as.py::test_no_as_move_without_an_open_visit_ahead_or_a_clear_day[past_day]` | **앱 동작**: 연초에 말한 연말 날('12월 30일')을 올해 12월 30일로 읽어 AS 방문 옮기기를 제안 | 앱 고침(아래) |

### 앱 고침 — 연초에 말한 연말 날(사용자 결정 "지난 날로 읽게 고쳐요")
`foms/services/cs_agent/graft_step.py` `_resolve`: 해 없이 적힌 'M월 D일'이 올해 아직 오지 않은 날이어도, **작년 같은 날이 지난 지 30일 안**이면(`_JUST_PASSED_DAYS`) 지난 일을 말한 것으로 보고 날짜로 읽지 않는다. 그때 올해 그 날은 열한 달 넘게 남아 있다. 해를 적은 글('2027년 12월 30일')은 적힌 대로 읽는다. 시험 `test_a_just_passed_year_end_date_is_not_read_as_this_coming_december`(고치기 전 실패 → 뒤 통과).

## 4. 도구 탓으로 가린 것 — 3개
- `tests/harness/test_guard_push_effective_repo.py` 2개: 실제 `git` 으로 커밋을 만들고 "방금 만든 것인지"를 따진다. `git` 은 진짜 시계, 파이썬은 가짜 시계라 어긋난다. 날짜마다 똑같이 나온다.
- `tests/domains/test_order_change_reason_api.py::test_stats_counts_by_code_and_skipped`: 기록 시각은 진짜 시계로 찍히고 "최근 30일" 창은 가짜 시계로 계산돼, 정확히 진짜 지금 + 30일부터 어긋난다(가짜 12-30 08:00 통과 · 12-31 09:00 실패). 실제로는 두 시계가 같다.

## 5. 고친 뒤 확인
전체 시험(`--ignore=tests/visual`)을 고친 나무에서 세 번 돌렸다.

| 시계 | 결과 |
|---|---|
| 진짜(2026-12-01) | 23,918 통과 · 863 건너뜀 · 실패 0 |
| 가짜 2030-01-10 03:00 UTC | 실패 3 — §4 의 도구 탓 3개뿐 |
| 가짜 2026-12-31 15:30 UTC(한국 1월 1일 0시 30분) | 실패 3 — §4 의 도구 탓 3개뿐 |

## 6. 한계
- 날짜 일곱 개만 찔렀다. 그 사이 특정한 날에만 깨지는 것(예: 특정 요일 · 달의 첫 주)은 놓쳤을 수 있다. 2030-01 뒤도 보지 않았다.
- `tests/visual`(브라우저 시험)은 돌리지 않았다.
- DB 가 스스로 찍는 시각(SQLite `CURRENT_TIMESTAMP`)은 속이지 못했다. 그 시각에만 기대는 날짜 의존은 이 방법으로 보이지 않는다.

## 7. 다음에 쓸 규칙
화면 · 길(route)을 거치는 시험이 고정 날짜의 합성 재료를 쓰면, 그 길이 읽는 시계(`now_utc_naive` · `get_today_kst`)를 합성 재료의 날짜에 묶는다. 서비스 함수는 `today=` · `now=` 를 받지만 길은 실제 시계를 넘기기 때문이다. 해 · 날짜를 글자로 못 박아 견주지 않는다.
