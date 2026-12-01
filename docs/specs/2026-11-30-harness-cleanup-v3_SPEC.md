# 하네스 걷어내기 3차 — 확실한 것부터 Spec
> 작성일: 2026-11-30 | 상태: ✅ 완료 (2026-11-30 사용자 승인 · 같은 날 구현) — 결정 ① Cursor "이제 안 써요" · 결정 ② ctx_gate "그대로 둬요"

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
하네스에서 **아무도 부르지 않는 것**과 **쓰기만 하고 아무도 읽지 않는 기록 장치**를 지운다. 가드(운영 푸시 · DB 삭제 · Railway 변경 차단)와 승격 · CI 확인 도구는 손대지 않는다. 일하는 방식은 그대로다.

근거(기준 `origin/deploy` `f32a638da`, 2026-09-11 이후 커밋 2,708건):
- 커밋한 도구: Claude 2,683건 · Cursor 6건(10월 30일 하루) · Codex 0건.
- `SESSION_LOG.md` 는 훅이 쓰고 시험이 형식만 볼 뿐, 읽는 코드도 지침도 없다.
- `EDIT_LOG.md` 를 읽는 곳은 압축 전 체크포인트와 `SESSION_LOG` 마감뿐이다.
- 압축 전 체크포인트 내용(가지 · HEAD · 최근 커밋 · 편집 파일)은 `git status` · `git log` 로 나오고, Claude Code 가 압축 때 요약을 스스로 남긴다(`CLAUDE.md` 의 `# Compact instructions`).
- Stop 훅은 인벤토리를 줄 번호까지 그대로 다시 만들고 "커밋에 포함하라"고 시킨다. 푸시 전 도구 `refresh_inventories.py` 는 "줄 번호만 바뀐 것은 되돌린다"로 설계돼 있어 서로 반대다. 줄 번호만 맞추는 커밋이 9월 8건 → 10월 12건 → 11월 42건.

### 1.2 할 일 (묶음 하나 = 커밋 하나)

**묶음 1 — 부르는 곳이 없는 것**
1. `tools/harness/audit_skills.py` · `docs/harness/SKILL_DUPLICATE_AUDIT.md` 삭제.
2. `tools/harness/ptc_workspace_cleanup.ps1` · `ptc_workspace_hygiene_probe.ps1` · `docs/harness/PTC_WORKSPACE_HYGIENE.md` 삭제, `.claude/settings.local.json` 의 허용 2줄 삭제.
3. `tools/harness/profiles/`(6개) · `manifest.yaml` · `build_context_bundle.py` 와 시험 `test_context_bundle.py` · `test_profile_contracts.py` 삭제 — Codex · Cursor 에 넘길 문서 꾸러미를 만드는 도구인데 부르는 곳이 Cursor 규칙 한 줄뿐이다.
4. `.agents/workflows/`(3개) 삭제 — "AI_STATUS 50줄", "대화 길면 새 세션" 등 지금 계약과 어긋난다. `AGENTS.md` 18행이 가리키는 곳은 "바뀐 파일에 닿는 시험 + `APP_OK`"로 바꾼다.
5. `docs/guides/HARNESS_ENGINEERING_OPERATOR_GUIDE.md` · `.claude/commands/status.md` 삭제 — 8월 2일 뒤 수정이 없고, 위에서 지우는 도구들을 설명한다.
6. 사실 정정: `AGENTS.md` 의 "Flask 2.3" → "Flask 3.1".

**묶음 2 — Claude 훅의 쓰기 전용 기록 · 겹치는 일**
1. `SESSION_LOG` 기록 끄기: `session_start.py` 의 기록 부분, `session_stop.py` 전체(임시 파일 지우기는 `CLAUDE.md` 가 이미 시킨다).
2. 압축 전 체크포인트 끄기: `pre_compact.py` · `tools/harness/status_sections.py` 삭제, `session_start.py` 의 안내와 `CLAUDE.md` 끝줄의 체크포인트 문구 삭제.
3. `track_edits.py` 는 `EDIT_LOG` 기록을 빼고 Stop 문지기용 기록(`.py` 편집 목록)만 남긴다.
4. `quality_check.py` 에서 인벤토리 다시 만들기를 뺀다. `import app` 문지기는 남긴다.
5. 위에 딸린 것: `.claude/settings.json` 훅 배선, `hook_log_utils.py` 에서 안 쓰게 된 함수, 시험 `test_edit_log_session_column.py`(삭제) · `test_hook_log_hygiene.py`(로그 시험만 삭제, AI_STATUS 예산 시험은 유지) · `test_hooks_smoke.py` · 경로 기준선.
6. ~~`ctx_gate.py` · `test_ctx_gate.py` 삭제와 배선 해제~~ — 결정 ②가 "그대로 둬요"라 하지 않았다.

**묶음 3 — Cursor 용 (결정 ① "이제 안 써요" → 실행)**
1. `.cursor/hooks/`(11개) · `.cursor/hooks.json` · `.cursor/rules/`(5개) · 시험 `test_post_task_ci_gate.py` 삭제.
2. `.cursor/skills/perf-guard` · `perf-audit` 는 Claude 명령이 읽는 본체라 `.claude/skills/` 로 옮기고, 포인터뿐인 `.claude/commands/perf-guard.md` · `perf-audit.md` 는 지운다.
3. 딸린 것: `harness-ci.yml` 의 Cursor 훅 컴파일 단계, 시험 속 Cursor 부분(`test_hooks_smoke.py` · `test_guard_policy.py` 등), `AGENTS.md` · `tools/perf/README.md` 의 경로.

### 1.3 이번에 하지 않는 것
- `.agents/skills/gstack/`(269개): PC 의 gstack 이 이 복사본을 쓰는지 여기서 확인할 수 없다.
- `AI_STATUS.md` · `AI_CHANGELOG.md`: 다른 창들이 계속 고치는 파일이라 기록 방식부터 정해야 한다.
- `guard_policy.py` 규칙 줄이기 · Stop 훅의 `import app` 문지기: PC 의 발화 기록을 봐야 한다.
- `verify_result.py`: `pre_push_smoke.ps1` 이 부르는데 이 환경에는 PowerShell 이 없어 고친 뒤 확인할 수 없다.
- 세션 격리 도구 · 인벤토리 방식: 삭제가 아니라 설계 변경이다.
- 결정 ①이 "가끔 쓴다"면 묶음 3 을 건너뛰고, 묶음 2 에서 Cursor 훅이 같이 쓰는 함수(`hook_log_utils.py`)는 남긴다.

## 2. How

### 2.1 방향
- 지우기만 한다. 새 장치를 만들지 않는다.
- 가지: `origin/deploy` 에서 새로 딴 작업 가지에 커밋한다. 이 세션 가지(`ccr-524af051-0w88es`)는 운영 가지에서 시작해 `deploy` 와 이력이 갈라져 있어, 그대로 쓰면 `deploy` 로 보내는 PR 에 운영 머지 커밋이 딸려 온다.
- 작업은 스크래치 워크트리에서 한다 — 이 세션이 지금 쓰고 있는 훅을 건드리지 않기 위해서다.

### 2.2 영향 범위
- 앱 코드(`foms/` · `templates/` · `static/`) 변경 없음. DB 마이그레이션 없음.
- 다른 창: 이 변경이 `deploy` 에 들어간 뒤 새로 여는 세션부터 훅이 줄어든다. 열려 있던 세션은 지워진 훅 파일을 찾지 못해 훅 오류가 한 번씩 뜰 수 있다(작업은 막지 않는다).
- 되돌리기: 묶음마다 `git revert <커밋>`. Cursor 를 다시 쓰게 되면 묶음 3 만 되돌린다.

## 3. Steps
- [x] 0. 기준선: `origin/deploy` `f32a638da` 그대로 `pytest tests/harness` 687 통과 · 1 건너뜀, `APP_OK`.
- [x] 1. 묶음 1 → 666 통과 → 커밋 `e288a3246`
- [x] 2. 묶음 2 → 664 통과 → 커밋 `73f2ecee6`
- [x] 3. 묶음 3 → 546 통과 → 커밋 `8a8319208`
- [x] 3-1. 공용 함수 정리(아래 §6 ①) → 534 통과 → 커밋 `75cddd1d9`
- [x] 4. 전체 시험 → 작업 가지 `harness-cleanup-1130` 에 푸시 → `deploy` 로 PR 을 열지 여쭘

## 4. 검증 기준
- [x] `python -c "import app; print('APP_OK')"` 통과
- [x] `python -m pytest tests/harness -q` — 534 통과 · 1 건너뜀 · 실패 0. 통과 수가 준 것은 지운 대상의 시험을 함께 뺐기 때문이다.
- [x] 전체 시험 `python -m pytest -q --ignore=tests/visual -p no:playwright -n auto --dist loadfile` — 결과는 §6 ④
- [x] 지운 이름이 코드 · 시험 · CI · 지침에 남아 있지 않다. 남은 것은 `.gitignore` 의 무시 줄(PC 에 남은 옛 기록 파일이 변경으로 뜨지 않게 일부러 둠)과 "2026-11-30 에 없앴다"는 설명 · "쓰지 않는다"를 확인하는 시험뿐이다.
- [x] 남긴 훅 6종(`session_start` · `guard_shell` · `track_edits` · `post_bash` · `quality_check` · `ctx_gate`)에 표본 입력을 넣어 직접 돌렸을 때 모두 exit 0
- [ ] **여기서 확인 못 한 것**: `pre_push_smoke.ps1` 자체 실행, Windows 에서 훅이 실제로 도는지 — PC 에서 한 번 확인이 필요하다

## 5. 참고 자료
- 2차 걷어내기: `docs/plans/2026-09-09-harness-ablation-v2-report.md` · `-drafts/DELETE_LIST.md` — `ctx_gate` 는 그때 "삭제"로 판정했다가 "2주 지켜본 뒤 결정"으로 미뤘고, 지켜본 기록은 찾지 못했다.
- `docs/harness/policy/DECISIONS.md` [2026-09-10] 하네스 ablation v2 · [2026-07-08] 분류기 · Codex 래퍼 퇴역

## 6. 결과 · 계획과 달라진 곳
- 합계: 파일 81개, +194줄 / −4,938줄. 커밋 넷(`e288a3246` · `73f2ecee6` · `8a8319208` · `75cddd1d9`)과 기록 커밋 하나.
- ① **커밋을 하나 더 나눴다.** `hook_log_utils.py` 의 세션 · 편집 로그 함수는 Claude 훅과 Cursor 훅이 같이 써서, 둘 다 지운 뒤 따로 정리했다(561 → 220줄). 그래서 Cursor 를 되살리려면 `75cddd1d9` 와 `8a8319208` 을 함께 되돌린다.
- ② **시험 둘은 지우지 않고 대상을 바꿨다.** `test_hooks_smoke.py` 는 Cursor `hooks.json` 대신 `.claude/settings.json` 의 훅 배선이 실제 파일을 가리키는지 본다. 동시 쓰기 유실 시험은 남은 사용자인 `append_with_rotation` 으로 옮겼다(파일락은 계속 쓰인다).
- ③ **계획에 없던 수정 하나.** `tests/contracts/runtime/test_ptc_physical_exactness.py` 가 저장소 최상위 목록을 글자 그대로 맞춰 보는데 `.cursor` 가 들어 있었다. 전체 시험에서 드러나 목록에서 뺐다.
- ④ **전체 시험**: 23,804 통과 · 863 건너뜀 · 실패 4 → ③을 고친 뒤 실패 3. 남은 3개(`tests/domains/test_brain_ds_inbox.py`)는 이 변경과 무관한 날짜 의존이었다 — 합성 AI 제안을 2026-11-02 로 만드는데 화면은 실제 시계로 "28일 지난 AI 제안은 숨긴다"를 적용해, 11-30 10시(한국)부터 누구에게나 실패한다(PR #953 의 CI 에서도 같은 3개가 빨갰다). 처음에는 "이 컨테이너에서만 난다"고 잘못 보았다 — `deploy` CI 가 초록이었던 것은 마지막 코드 푸시가 그 시각보다 앞이었기 때문이다. `a03a1d1d1` 에서 시험이 화면 시계를 합성 날짜에 묶게 고쳤다.
- ⑤ 이 세션의 가드 훅이 스크래치 폴더의 임시 폴더 지우기(`rm -rf <절대 경로>`)를 막았다. 가드의 임시 경로 면제가 Windows `c:/tmp` 기준이라 리눅스 클라우드 세션의 임시 경로는 모른다 — 가드 규칙을 손볼 때 참고.
