# 지침 마저 줄이기 — AGENTS.md · CLAUDE.md · 긴 일 프롬프트 Spec
> 작성일: 2026-12-01 | 상태: 승인(2026-12-01, "시작, 초록이면 합치기" · 쉬운 판 "안 써요, 지워요") — 구현

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
지침 문서에서 **모델이 기본으로 하는 일을 다시 시키는 글**과 **이제 없는 도구를 전제로 한 글**을 지운다. 저장소만 봐서는 알 수 없는 사실(배포 구조 · 계정 규칙 · 푸시 절차 · 성능 가드 · 인코딩 계약 · 글쓰기 취향)은 그대로 둔다.

### 1.2 왜
- 9월 실험(지침을 전부 뺀 쪽도 품질이 같았고 규칙 위반 0)과 지금 모델의 기본 지침을 대조한 결과, "근본 원인부터 고쳐라 · 에러를 삼키지 마라 · 서브에이전트 보고는 직접 확인하라"는 기본 동작이다. 같은 실험에서 **사실**까지 뺀 쪽은 31% 더 오래 걸렸으니 사실은 남긴다.
- Cursor · Codex 용 장치는 11-30 에 모두 지웠다. `AGENTS.md` 는 아직 "어떤 IDE · 어떤 LLM 에서도"를 전제로 쓰여 있다.

### 1.3 할 일
| # | 파일 | 지금 | 바꿈 |
|---|---|---|---|
| ① | `AGENTS.md` 머리말 · 3행 | "어떤 IDE(Cursor, VS Code…) · 어떤 LLM(Claude, GPT, Gemini, Codex…)에서도 준수해야 하는 정본" | "Claude Code 세션이 `CLAUDE.md` 다음으로 읽는 절차 문서"로 한 줄. 절 제목의 "(Cursor · Claude · Codex 공통)" · "(모든 도구 공통)" 삭제 |
| ② | `AGENTS.md` "문제 수정 정책" 5줄 | 근본 원인만 · 금지 행위 · 프로세스 · Occam · 예외 없음 | **두 줄로**: "근본 원인을 고친다. 긴급해서 임시 조치를 하면 임시라고 밝히고 후속 계획을 적는다" + "디버깅은 `diagnosing-bugs` 스킬". 나머지 세 줄은 기본 동작이라 삭제 |
| ③ | `AGENTS.md` "프로젝트 기본 정보" | 이름 · 스택 · 배포 · 커밋 줄이 `CLAUDE.md` 와 겹침 | 겹치는 네 줄 삭제(정본은 `CLAUDE.md`). Railway 바깥 문 규칙 · 인코딩 계약 · `claude_master` · 워크플로 단계 이름은 남김 |
| ④ | `AGENTS.md` 세션 worktree 절 | "Cursor=폴더 열기, Codex=`codex exec` cwd", "훅 없는 Codex 창은 ask 가 정상" | Cursor · Codex 구절만 삭제 |
| ⑤ | `CLAUDE.md` 32행 | "서브에이전트 보고는 주장이다 — … 위임 브리프에는 …" | 삭제(기본 동작) |
| ⑥ | `docs/guides/LONG_TASK_PROMPTS.md` | 첫머리 "SDD 는 폐기" 와 끝의 "품질은 SDD 프로토콜이 담당"이 어긋남 | 끝의 문장을 지금 절차(Spec → 승인 → 구현)로 고침 |
| ⑦ | `docs/guides/LONG_TASK_PROMPTS_EASY.md`(169줄) | 본문과 같은 내용을 쉬운 말로 한 번 더 | 삭제 — 사용자 결정 "안 써요, 지워요" |

### 1.4 하지 않는 것
- 푸시 · 승격 절차, 성능 가드, 인코딩 계약, 코딩 규약의 프로젝트 고유 부분(JSONB 수정 패턴 · API 응답 꼴 · 인라인 스타일 금지) — 남긴다.
- `CLAUDE.md` 의 사실 · 취향 줄, 스킬 다섯 개, solapi MCP — 건드리지 않는다.
- 세션 격리 도구 — 설계 변경이라 따로.

## 2. How
- 가지: `deploy` 에서 새 가지 `guideline-trim-1201` → `deploy` 로 PR. 운영에는 사용자가 말할 때만(지금은 하네스 파일이 두 가지에서 같아 충돌 없이 올릴 수 있다).
- 위험: `tests/harness/test_harness_drift_guard.py` 가 `AGENTS.md` · `CLAUDE.md` 의 줄 수 · 겹치는 문장 · 토큰(`APP_OK` 등)을 본다. 시험이 요구하는 토큰은 남기고, 줄 수 상한은 줄어드는 쪽이라 문제없을 것으로 본다 — 구현 때 시험으로 확인한다.
- 앱 코드 변경 없음. 되돌리기는 커밋 하나 `git revert`.

## 3. Steps
- [ ] 1. ① ~ ⑥ 수정(⑦ 은 사용자 답에 따라)
- [ ] 2. `tests/harness` · `tests/contracts` 통과 → 커밋 → PR
- [ ] 3. `DECISIONS.md` 기록

## 4. 검증 기준
- [ ] `APP_OK`, `python -m pytest tests/harness tests/contracts -q` 통과
- [ ] `AGENTS.md` 에 Cursor · Codex · GPT · Gemini 낱말이 남아 있지 않다(옛 기록을 가리키는 날짜 줄 제외)
- [ ] 푸시 · 승격 · 성능 가드 · 인코딩 절은 글자 그대로다(`git diff` 로 확인)

## 5. 참고 자료
- `docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md` · `docs/plans/2026-09-09-harness-ablation-v2-report.md`
