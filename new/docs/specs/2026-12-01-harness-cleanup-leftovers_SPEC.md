# 하네스 걷어내기 3차 묶음 5 — 남은 Cursor 흔적 · 낡은 허용 줄 · 푸시 안내 문구 Spec
> 작성일: 2026-12-01 | 상태: ✅ 완료 (2026-12-01 사용자 승인 · 같은 날 구현)

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
묶음 1~4 뒤에 남은 작은 것 셋을 정리한다. 모두 여기서 고치고 시험으로 확인할 수 있는 것만 골랐다.

### 1.2 할 일
**① 낡은 허용 줄 둘 삭제** — `.claude/settings.json`
- `Bash(python -m pytest tests/harness/test_ai_status_hygiene.py -q)`: 그 시험 파일이 저장소에 없다.
- `Read(//c/Users/USER/AppData/Roaming/Cursor/User/**)`: Cursor 설정 폴더 읽기. 결정 ①("Cursor 는 이제 안 써요") 뒤로 쓸 일이 없다.

**② 지침의 "Cursor browser MCP"** — `CLAUDE.md` 14행 · `AGENTS.md` 10행
- 지금: "탐색·수동 재현 = Cursor browser MCP, 반복 QA·릴리스 스모크 = gstack browse, 디자인 검수 = gstack-design-review".
- 계획: "탐색·수동 재현·반복 QA·릴리스 스모크 = gstack browse, 디자인 검수 = gstack-design-review".
- **실제로 한 것(계획과 다름)**: Cursor 부분만 뺐다 — "반복 QA·릴리스 스모크 = gstack browse, 디자인 검수 = gstack-design-review". 승인 직후 사용자가 "gstack 도 필요 없으면 삭제 검토"를 요청해, gstack 에 일을 더 얹는 문구로 바꾸지 않았다. 이 줄의 나머지는 그 검토 결과에 따라 정한다. `docs/design/REVIEW_ENTRY.md` 244행의 같은 문구도 그때 같이 본다.

**③ 푸시 뒤 안내가 가지를 잘못 말한다** — `.claude/hooks/post_push_watch.py` · `tests/harness/test_post_push_hook.py`
- 지금: `deploy` · `main` · `production` 이 아닌 가지로 푸시해도 "push 감지 (deploy)"라고 하고 CI 확인과 Railway 배포 확인을 시킨다. 실제로는 그 가지 푸시에 CI 가 돌지 않는다(`ci.yml` 은 `deploy` · `main` 푸시와 PR 에서만 돈다). 이 세션에서 `harness-cleanup-1130` 으로 푸시할 때마다 그랬고, 확인해 보니 검사 실행이 0건이었다.
- 바꿈: 가지 이름을 적어 푸시했고 그것이 세 가지가 아니면, 그 이름을 그대로 말하고 "이 가지 푸시에는 CI 가 돌지 않는다. PR 이 열려 있으면 PR CI 를 확인하라"고 안내한다. 가지를 적지 않은 `git push` 는 지금처럼 `deploy` 로 본다.
- 시험: 작업 가지 푸시 → 새 문구, `deploy` 푸시 → 지금 문구 그대로.

### 1.3 하지 않는 것
- 가드 규칙 줄이기 · Stop 훅의 `import app` 문지기 · `verify_result.py` · `pre_push_smoke.ps1` 의 죽은 인벤토리 블록 — PC 의 기록이나 PowerShell 이 있어야 확인할 수 있다.
- `.agents/skills/gstack/`(269개) — PC 의 gstack 이 이 복사본을 쓰는지 여기서 알 수 없다.
- `AI_STATUS.md` · `AI_CHANGELOG.md` 기록 방식 — 따로 정할 일이다. 참고로 2026-09-11 뒤 커밋 2,727건 가운데 558건(20%)이 `AI_STATUS.md` 를 건드렸고, 234건은 이 두 문서만 고친 커밋이다.
- 가드의 임시 폴더 면제가 Windows `c:/tmp` 기준이라 클라우드 세션의 임시 폴더 지우기가 막히는 것 — 가드를 푸는 쪽이라 따로 여쭌다.

## 2. How
- 가지: PR #953 이 먼저 합쳐져(`d0630bfe8`) `deploy` 에서 새로 딴 `harness-cleanup-1201` 에 올린다.
- 영향: 앱 코드 변경 없음. ③은 안내 문구만 바뀌고 막거나 허용하는 동작은 그대로다.
- 되돌리기: 커밋 하나 `git revert`.

## 3. Steps
- [x] 1. ① ② ③ 수정 + ③ 시험
- [x] 2. `tests/harness` 통과 → 커밋 → 푸시

## 4. 검증 기준
- [x] `APP_OK`, `python -m pytest tests/harness tests/contracts -q` — 715 통과 · 1 건너뜀
- [x] ③: 작업 가지 푸시 입력을 넣으면 새 문구, `deploy` · 가지를 적지 않은 푸시 · `production` 은 지금 안내 그대로다. 새 시험은 훅을 고치기 전 1 실패 → 고친 뒤 12 통과
- [x] 저장소 지침(`CLAUDE.md` · `AGENTS.md`)에 "Cursor browser MCP"가 남아 있지 않다

## 5. 참고 자료
- `docs/specs/2026-11-30-harness-cleanup-v3_SPEC.md` §1.3 · §6 ⑤
