# 인벤토리 JSON 을 커밋하지 않는다 — 걷어내기 3차 묶음 4 Spec
> 작성일: 2026-11-30 | 상태: ✅ 완료 (2026-12-01 사용자 승인 · 같은 날 구현) — 결정 ③ "진짜로 막게 해요"

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
코드를 훑은 결과를 저장소에 JSON 으로 넣어 두던 인벤토리 5개를 지운다. 시험은 그 자리에서 코드를 훑어 판정한다. 문지기 가운데 "커밋해 둔 JSON 과 견주기"에 기대던 것은, 사람이 손으로 고치는 한 줄짜리 기준값으로 바꾼다.

대상: `docs/harness/foms_{failopen, order_mutation_writer, state_writer, orm_bypass_write, audit_coverage}_inventory.json` (합쳐 325KB).

### 1.2 왜 (기준 `origin/deploy` `f32a638da`, 2026-09-11 이후 커밋 2,708건)
- **유지비**: 408건(15%)이 이 파일들을 건드렸다. 줄 번호만 맞추는 커밋이 9월 8 → 10월 12 → 11월 42건.
- **줄 번호 맞춤이 끝나지 않는 까닭**: 푸시 전 도구 `refresh_inventories.py` 는 "시험은 줄 번호를 보지 않는다"고 보고 줄 번호만 바뀐 것을 되돌린다. 그런데 `test_no_new_external_writers`(시험 둘)는 `(경로, 줄 번호, 종류)` 로 견준다. 도구와 시험이 서로 어긋나 있다.
- **문지기가 새고 있다**: 기준이 "커밋해 둔 JSON"인데 그 JSON 을 푸시 전 도구가 자동으로 다시 만든다. 새로 생긴 것이 그대로 새 기준이 된다.
  - 기록(`log_access`) 없는 쓰기 라우트: 8월 25일 0건 → 10월 1건 → 11월 3건. 시험 이름은 "늘지 않는다(핵심 게이트)"다.
  - 정본 엔진 밖에서 주문을 직접 고치는 자리(EXTERNAL): 9월 11일 24건 → 11월 30일 34건.
- **같은 저장소에서 새지 않는 문지기**: `_SWALLOW_BASELINE`(삼킨 예외 수)은 시험 코드 안의 숫자 한 줄이다. 자동으로 바뀌지 않아 180 → 167 → 159 로 줄기만 했다(7번 손으로 낮춤).

### 1.3 할 일
1. **JSON 5개와 `tools/harness/refresh_inventories.py` 삭제.** `pre_push_smoke.ps1` 은 이 도구가 없으면 그 단계를 건너뛰게 이미 짜여 있어 고치지 않는다.
2. **시험은 그 자리에서 훑은 결과를 쓴다.** `test_inventory_matches_fresh_scan` 5개는 견줄 대상이 없어지므로 뺀다.
3. **문지기를 숫자 한 줄로** (결정 ③이 "진짜로"일 때):
   - `test_rev_99.py`: 주문 직접 쓰기 EXTERNAL 수 = `_EXTERNAL_BASELINE`(지금 34).
   - `test_state_guard.py`: 단계 직접 쓰기 EXTERNAL 수 = `_EXTERNAL_BASELINE`(지금 19).
   - `test_audit_coverage_inventory.py`: 기록 없는 쓰기 라우트 = `_KNOWN_UNAUDITED`(지금 3개 이름).
   - 늘면 빨강(정본 엔진으로 보내거나 기록을 달거나, 정말 필요하면 숫자를 올린다). 줄면 빨강이되 "숫자를 낮춰 굳혀라"고 알려 준다. `_SWALLOW_BASELINE` 과 같은 방식이다.
   - "기록하던 라우트가 기록을 잃지 않는다" 시험은 위에 흡수된다 — 기록을 잃으면 기록 없는 라우트가 되어 `_KNOWN_UNAUDITED` 밖이므로 빨개진다.
4. **그대로 두는 문지기**: 분류 안 된 조용한 예외 0건, `_SWALLOW_BASELINE`, ORM 우회 쓰기 신호 없음 0건, 허용 목록(`*_allowlist.json`)의 사유 · 소유자 검사, `_MAIN_RAW_WRITER_FILES`. 모두 지금도 커밋본 없이 판정할 수 있다.
5. **스캐너 5개**: 실행하면 파일을 쓰는 대신 수치를 찍는다.
6. **릴리스 점검 도구** `tools/ops/check_foms_remediation_readiness.py`: 커밋본의 기준값 대신 그 자리에서 훑은 값만 본다.
7. **딸린 문구**: `AGENTS.md` · `PRE_PUSH_SMOKE.md` 의 "인벤토리 자동 재생성", `test_test_run_speed.py` 의 예시 경로.

### 1.4 하지 않는 것
- 허용 목록(`*_allowlist.json`)은 손으로 사유를 적는 정책이라 그대로 둔다.
- `foms_api_error_leak_inventory.json` · `foms_untrusted_dom_sinks.json` 은 9월 이후 고친 적이 없는 손 기준선이라 그대로 둔다.
- `pre_push_smoke.ps1` 의 건너뛰기 블록 자체를 지우는 일 — 여기서는 PowerShell 로 확인할 수 없다.
- 이미 들어온 EXTERNAL 34 · 19건과 기록 없는 라우트 3건을 줄이는 일. 이번에는 "더 늘지 않게"만 한다.

## 2. How
- 새 장치를 만들지 않는다. 이 저장소에서 이미 통하는 방식(`_SWALLOW_BASELINE`) 하나로 맞춘다.
- 가지: `harness-cleanup-1130` 에 묶음 4로 이어 붙인다(Stop 훅 인벤토리 다시 만들기를 뺀 묶음 2 위에 얹어야 충돌이 없다).
- 영향: 앱 코드 변경 없음, DB 마이그레이션 없음. 다른 창은 이 변경이 들어간 뒤 인벤토리를 다시 만들거나 줄 번호를 맞출 일이 없어진다. 그 전에 인벤토리를 고친 커밋과는 "한쪽은 고치고 한쪽은 지움" 충돌이 날 수 있고, 지우는 쪽으로 풀면 된다.
- 되돌리기: 커밋 하나 `git revert`.

## 3. Steps
- [x] 1. 시험 6개 · 스캐너 5개 · 릴리스 점검 도구를 고쳤다.
- [x] 2. 빨강 확인: `foms/api/partner/notices.py` 끝에 기록 없는 POST 라우트(안에서 `flag_modified(order, "structured_data")` 와 `order.status = …`)를 잠깐 넣었다. 세 문지기가 모두 빨개졌고("grew 34 -> 35", "grew 19 -> 20", "새로 생겼다 … `_red_check_route`"), 되돌리자 모두 통과했다.
- [x] 3. JSON 5개 · `refresh_inventories.py` 삭제, 문구 정리.
- [x] 4. 검증 → 커밋 → 푸시.

## 4. 검증 기준
- [x] `APP_OK`
- [x] 고친 시험 파일 6개 + `test_release_gate.py` + `tests/harness` + `tests/contracts` — 831 통과 · 1 건너뜀
- [x] 2단계 빨강 확인에서 세 문지기가 모두 빨개졌다
- [x] 전체 시험(`01c2d4371` 에서 `python -m pytest -q --ignore=tests/visual -p no:playwright -n auto --dist loadfile`) — 23,799 통과 · 863 건너뜀 · 실패 3. 실패 3개는 `tests/domains/test_brain_ds_inbox.py` 의 날짜 의존으로, 손대지 않은 `origin/deploy` 에서도 똑같이 실패했고 `a03a1d1d1` 에서 고쳤다(묶음 1~3 Spec §6 ④). 묶음 3 뒤 23,805 통과에서 6이 준 것은 견줄 대상이 없어진 시험을 뺐기 때문이다
- [x] 저장소에 인벤토리 JSON 5개 이름을 읽는 코드가 남아 있지 않다. 남은 것은 `pre_push_smoke.ps1` 의 건너뛰기 블록(도구가 없으면 `[SKIP]`)뿐이다

## 5. 참고 자료
- `docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md` — 같은 날 묶음 1~3.
- `docs/plans/2026-09-09-harness-ablation-v2-drafts/DELETE_LIST.md` §8 — 9월에 "따로 하자"고 미룬 항목.
- `tools/harness/refresh_inventories.py` 머리말 — 2026-09-22 에 줄 번호 되돌리기를 넣은 까닭.
