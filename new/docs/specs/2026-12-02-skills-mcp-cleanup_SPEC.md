# 안 쓰는 스킬 · 연결 정리 Spec
> 작성일: 2026-12-02 | 상태: 승인(2026-12-02) · 구현 — 사용자 답: "perf gate는 남겨" · overnight "안 써요, 지워요" · solapi "남겨요"

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
저장소에 든 스킬 일곱 개와 명령 하나, 외부 연결(MCP) 셋 가운데 쓴 흔적이 없는 것을 지운다. 지침 문서가 진입점으로 가리키는 것은 남긴다.

### 1.2 근거 (저장소에서 잰 값)
지난 90일 커밋 3,145건과 작동하는 문서(CLAUDE · AGENTS · 안내서 · 시험 · 도구)를 훑었다.

| 항목 | 크기 | 마지막 수정 | 가리키는 곳 | 쓴 흔적 |
|---|---|---|---|---|
| `wayfinder` 스킬 | 133줄 | 09-06 | 없음 | 0 |
| `writing-great-skills` 스킬 | 289줄 | 09-06 | 없음 | 0 |
| `handoff` 스킬 | 21줄 | 09-06 | 없음 | 0 |
| `/perf-gate` 명령 | 29줄 | 08-02 | 안내서 한 줄 | 0 — 같은 일을 CI 가 자동으로 한다 |
| `overnight` 스킬 | 64줄 | 08-02 | `LONG_TASK_PROMPTS.md` 다섯 곳(C · D 등급의 밤샘 작업) | 0 — 폐기한 SDD 절차에 기대고 있다 |
| `diagnosing-bugs` 스킬 | 178줄 | 09-06 | `CLAUDE.md` · `AGENTS.md` 의 디버깅 진입점 | — |
| `perf-guard` · `perf-audit` 스킬 | 225줄 | 11-30 · 12-01 | `AGENTS.md` 와 성능 안내서 여러 곳 | 최근에 고침 |
| solapi 연결 | — | 08-11 | `CLAUDE.md` 15행, 09-29 설계서 두 곳(발송 결과 · 서식 읽기) | 커밋에 0 |
| `settings.local.json` 의 `youtube` | — | — | `.mcp.json` 에 정의가 없다 | 죽은 줄 |

- **solapi 연결을 지워도 앱의 알림톡 발송은 그대로다.** 앱은 파이썬 SDK(`solapi==5.0.3`, `foms/services/kakao_alimtalk.py`)로 보낸다. 연결은 Claude 가 대화 중에 발송 내역 · 서식을 들여다보는 통로일 뿐이다. 이 통로에는 문자를 실제로 보내는 도구도 함께 열려 있다.
- 스킬 넷에는 다른 도구용 설정(`agents/openai.yaml`)이 들어 있다. Claude 는 읽지 않는다.

### 1.3 할 일
| # | 무엇 | 바꿈 |
|---|---|---|
| ① | `.claude/skills/wayfinder` · `writing-great-skills` · `handoff` | 삭제 |
| ② | `.claude/commands/perf-gate.md` | **남긴다**(사용자 결정) |
| ③ | 남기는 `diagnosing-bugs` 의 `agents/openai.yaml` | 삭제 |
| ④ | `.claude/settings.local.json` 의 `youtube` | 삭제 |
| ⑤ | `overnight` 스킬 | **삭제**(사용자 결정 "안 써요"). `LONG_TASK_PROMPTS.md` 에서 밤샘 무인 대목(등급 C · D 설명 · B-2 · 1회 준비)을 걷고 세션 릴레이로 고쳐 적는다. 옛 밤샘 기록 `docs/harness/runtime/OVERNIGHT_*.md` 는 기록이라 둔다 |
| ⑥ | solapi 연결 | **남긴다**(사용자 결정) |

### 1.4 하지 않는 것
- `diagnosing-bugs` · `perf-guard` · `perf-audit` 본문, context7 · postgres 연결.
- **따로 알림**: 저장소에 올라가 있는 `.mcp.json` 의 postgres 항목에 비밀번호가 든 접속 문자열이 있다. 내 PC 안의 개발용 DB 주소라 바깥에서 닿지는 않지만, 저장소에 비밀번호를 두지 않는 편이 낫다. 고치려면 PC 의 환경 변수로 옮겨야 해서 이번 정리와 따로 다룬다.

## 2. How
- 가지: `deploy` 에서 새 가지 `skills-mcp-cleanup-1202` → `deploy` 로 PR. 운영에는 사용자가 말할 때만.
- 위험: `tests/harness/test_canonical_doc_paths.py` 가 지침 문서의 백틱 경로가 실제로 있는지 본다 — 지우는 넷은 지침 문서가 가리키지 않아 걸리지 않는다. solapi 를 지우면 `test_harness_drift_guard.py` 가 `CLAUDE.md` 와 `.mcp.json` 을 맞춰 보므로 둘을 같이 고친다.
- 앱 코드 변경 없음. 되돌리기는 커밋 하나 `git revert`.

## 3. Steps
- [ ] 1. ① ~ ④ (+ 사용자 답에 따라 ⑤ · ⑥)
- [ ] 2. `tests/harness` · `tests/contracts` 통과 → 커밋 → PR → `DECISIONS.md`

## 4. 검증 기준
- [ ] `APP_OK`, `python -m pytest tests/harness tests/contracts -q` 통과
- [ ] `.claude/skills` 에 남은 스킬이 지침 문서가 가리키는 것과 같다
- [ ] PR CI 초록

## 5. 참고 자료
- `docs/plans/2026-09-09-harness-ablation-v2-ledger.md` — "08-03 뒤 스킬 사용 흔적 0건"(852행) · 연결 목록이 어긋난다는 기록(K-12 · K-13)
