# PC 기록으로 확인된 하네스 정리 Spec
> 작성일: 2026-12-02 | 상태: 승인(2026-12-02 "다섯 가지 모두") · 구현

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
"PC 기록을 봐야 정할 수 있다"며 미뤄 둔 다섯 가지를, PC 세션(foms-d3)이 2026-12-02 에 센 기록을 근거로 정리한다. 실제로 걸린 적이 있는 가드는 그대로 둔다.

### 1.2 근거 (PC 조사 · 저장소에서 다시 대조함)
| # | 대상 | 잰 값 |
|---|---|---|
| 1 | `verify_result.py`(+ `spec_utils.py` 30줄) | smoke 가 `--require-spec` 없이 불러, 성공 여부가 `import app` 하나로 정해진다. 바로 윗단계 "APP import (APP_OK)"와 같은 판정이다. 한 번에 약 8초 |
| 2 | smoke 의 인벤토리 재생성 블록(225 ~ 237행) | 부르는 `tools/harness/refresh_inventories.py` 가 없다. 늘 SKIP 만 찍는다 |
| 3 | 가드 규칙 가운데 pip · Remove-Item · npm -g | 09-11 ~ 12-02 의 1,631건 가운데 pip 0건 · Remove-Item 0건 · npm -g 1건. PowerShell 도구는 가드를 거치지도 않는다(매처가 `Bash` 뿐) |
| 4 | Stop 훅의 `import app` 문지기(`quality_check.py`) | 09-22 ~ 12-01 에 막은 횟수 0 · timeout 0 · 오류 0. 같은 확인을 smoke 와 CI 가 한다 |
| 5 | 버그 수정 124묶음 장치 | 원장이 07-28 에 "124/124 완결"로 끝났다. 매니페스트는 09-01 뒤 바뀌지 않았다 |

**그대로 두는 가드(실제로 걸린다)**: `rm` 재귀 삭제 deny 56건(마지막 12-01) · `reset --hard origin` deny 20 · DB 파괴 deny 7 · Railway 293 · `checkout --` 257 · DB 쓰기 89 · 강제 푸시 10 · production 푸시.

### 1.3 할 일
| # | 무엇 | 바꿈 |
|---|---|---|
| A | `tools/harness/verify_result.py` · `tools/harness/spec_utils.py` · `tests/harness/test_verify_result.py` | 삭제. 부르는 곳을 함께 고친다: `scripts/ops/pre_push_smoke.ps1` 192 ~ 199행, `.github/workflows/harness-ci.yml` 56행(→ `python -c "import app; print('APP_OK')"`), `.claude/settings.json` 허용 줄, `tests/harness/test_hooks_smoke.py` 의 해당 시험, `tests/README.md` · `tools/README.md` |
| B | `pre_push_smoke.ps1` 223 ~ 237행 | 죽은 블록 삭제 |
| C | `tools/harness/guard_policy.py` 의 pip · npm · Remove-Item 분류(약 125줄)와 그 시험 | 삭제. `del /s /q <드라이브>` 거부는 남긴다 |
| D | `.claude/hooks/quality_check.py`(148줄)와 Stop 훅 등록 | 삭제. `track_edits.py` 는 이 문지기만을 위한 것인지 구현 때 확인해, 그렇다면 함께 지운다 |
| E | `tests/harness/test_bugfix_packet_manifest.py`(332줄) · `tools/tests/run_packet.ps1` | 삭제. **구현 때 정함**: 매니페스트 JSON 은 남긴다 — 릴리스 점검 도구 `tools/ops/check_foms_remediation_readiness.py`(안내서 `docs/runbooks/release-gate-readiness.md`)가 읽고 `tests/domains/test_release_gate.py` 가 지킨다. 지운 것은 시험 파일과 `run_packet.ps1` 둘이다. 원장 문서는 기록이라 남긴다 |

### 1.4 하지 않는 것
- **세션 격리 확인 창** — "타 세션 커밋 포함" 393건 + "레저 없음" 363건으로 가드가 묻는 것의 46%다. 가장 큰 덩어리지만 설계를 바꾸는 일이라 따로 다룬다.
- `ctx_gate.py`(사용자 결정으로 유지) · `session_start.py` 의 Railway 어긋남 판정(가끔 "판정 불가"가 뜨지만 막지는 않는다).
- PowerShell 도구에도 가드 걸기 — 새로 만드는 일이라 이번 정리 밖이다.

## 2. How
- 가지: `deploy` 에서 새 가지 `pc-evidence-cleanup-1202` → `deploy` 로 PR. 운영에는 사용자가 말할 때만.
- 위험과 막는 장치
  | 위험 | 막는 장치 |
  |---|---|
  | D 를 지우면 깨진 `import app` 을 세션 끝에서 못 잡는다 | smoke 의 APP_OK 단계와 CI 가 푸시 전후에 잡는다. 70일 동안 이 문지기가 잡은 것은 0건이다 |
  | C 를 지우면 `pip install --index-url …` 같은 명령이 묻지 않고 지나간다 | 80일 동안 0건. Claude Code 의 자체 권한 확인이 남아 있다 |
  | 계약 시험이 지운 파일 이름을 못 박고 있다 | 구현 때 `tests/harness` · `tests/contracts` 전체로 확인하고 짝을 맞춰 고친다 |
- 앱 코드 변경 없음. 되돌리기는 커밋 하나 `git revert`.

## 3. Steps
- [ ] 1. A · B (smoke · CI 쪽)
- [ ] 2. C (가드 규칙)
- [ ] 3. D (Stop 훅)
- [ ] 4. E (묶음 장치)
- [ ] 5. `tests/harness` · `tests/contracts` · 닿는 시험 통과 → 커밋 → PR → `DECISIONS.md`

## 4. 검증 기준
- [ ] `APP_OK`, `python -m pytest tests/harness tests/contracts -q` 통과
- [ ] `git grep -n "verify_result\|spec_utils\|refresh_inventories" -- ':!docs'` 0줄
- [ ] 남기는 가드(`rm` 재귀 · `reset --hard origin` · DB · Railway · 푸시)의 시험이 그대로 통과
- [ ] PR CI 초록

## 5. 참고 자료
- PC 세션 조사 보고(2026-12-02, foms-d3): `docs/harness/logs/SHELL_GUARD_LOG.md` 1,953행 · `CLAUDE_HOOK_LOG.md` 300행
- `docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md` — "PC 기록이 필요한 것"으로 미룬 항목
