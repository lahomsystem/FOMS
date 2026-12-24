# gstack 저장소 복사본 삭제 · 화면 확인 지침을 Playwright 로 Spec
> 작성일: 2026-12-01 | 상태: ✅ 완료 (2026-12-01 사용자 승인 — 복사본 "지워요" · 지침 "Playwright 로 바꿔요" · 같은 날 구현)

## 1. What — 무엇을 하는가

### 1.1 최종 결과물
저장소 안의 gstack 복사본(`.agents/skills/gstack/`, 269개 파일 · 3.1MB)을 지우고, "화면 확인은 gstack 으로"라던 지침을 실제로 쓰는 Playwright 로 바꾼다. PC 에 깔린 gstack(`~/.claude/skills/gstack`)은 저장소 밖이라 건드리지 않는다.

### 1.2 왜 (기준 `origin/deploy` `d0630bfe8`)
- **복사본은 틀뿐이다.** 템플릿(`SKILL.md.tmpl`) 57개만 있고 완성본 `SKILL.md` 는 0개, 실행 파일(`browse/dist` 등)도 없다. `VENDOR.md` 가 적은 쓰임은 Codex 용 설치 입구(`setup --host codex`)다.
- **읽는 도구가 없다.** Claude Code 는 PC 의 설치본을 쓴다(2026-05-30 결정문: 운영 정본은 `~/.claude/skills/gstack` 하나). 9월 11일 뒤 커밋은 Claude 2,683건 · Cursor 6건 · Codex 0건이고, Cursor 는 이제 쓰지 않는다(걷어내기 3차 결정 ①).
- **실행하는 코드가 없고 손댄 적도 없다.** 복사본 파일을 부르는 코드 0곳, 2026-08-02 뒤 고친 커밋 0건. 있는지만 보던 `tools/harness/setup_gstack.ps1` 도 부르는 곳이 없다.
- **지침과 실제가 어긋나 있다.** 9월 11일 뒤 gstack 을 썼다는 기록은 `browse`(9월 29일 · 10월 16~19일)와 `design-review`(9월 29일 한 번)뿐이고 11월 · 12월은 0건이다. 11월의 화면 확인 기록은 Playwright 다. 커밋 메시지 2,700여 건에 gstack 은 0건이다.
- **지금 모델 능력 기준**: PC 에 남긴 9종 가운데 검토 · 디버깅 · QA 절차 스킬은 모델이 스스로 하는 일이고, 저장소에 `diagnosing-bugs` 스킬과 내장 코드 리뷰가 있다. `browse` 는 능력이 아니라 도구인데 같은 일을 하는 Playwright 가 `requirements.txt` 에 있다.

### 1.3 한 일
1. `.agents/skills/gstack/`(269개) · `tools/harness/setup_gstack.ps1` 삭제. `.agents/` 아래에는 gstack 뿐이라 폴더째 없어진다.
2. 딸린 설정: `.gitattributes` 의 복사본 줄 13개 삭제. `.gitignore` 의 복사본 · caveman 사본 규칙 21줄은 `.agents/` 한 줄로 바꿨다 — PC 에 남은 옛 생성물(`node_modules` · `dist` · 만든 `SKILL.md`)이 변경으로 뜨지 않게 하려는 것이다. `.gstack/` 무시 줄은 둔다.
3. 시험: `tests/contracts/runtime/test_ptc_physical_exactness.py` 의 최상위 허용 목록에서 `.agents` 를 뺐다.
4. 지침: `CLAUDE.md` · `AGENTS.md` 의 브라우저 줄을 "Playwright 로 직접 띄워 화면을 찍어 본다"로. `docs/design/REVIEW_ENTRY.md` · `docs/guides/DEPLOY_PRODUCTION_STRESS_TEST.md` · `.claude/skills/perf-audit/references/measurement-ladder.md` 의 같은 문구도 맞췄다.
5. `docs/guides/LONG_TASK_PROMPTS.md` · `LONG_TASK_PROMPTS_EASY.md` 의 `/gstack-plan-ceo-review …` 를 같은 뜻의 말로 바꿨다. 그 스킬은 2026-09-10 에 PC 에서 뺀 48종에 들어, 10월 28일 기록도 "스킬이 없어 Agent 로 했다"고 적는다.
6. `tools/README.md` 의 "Codex/gstack 번들, 프로필" 설명을 지금 있는 것으로 고쳤다.

### 1.4 하지 않는 것
- **PC 의 gstack 설치본** — 저장소 밖이다. 안 쓰실 거면 PC 에서 `~/.claude/skills/gstack` 과 `gstack-*` 폴더를 지우면 된다(9월에 줄일 때의 백업은 `C:/tmp/claude-skills-gstack-removed-20260910-111549`).
- **caveman** — PC 에서 끄신 뒤에 `CLAUDE.md` 의 "caveman 보다 우선" 문장 두 군데와 `skills-lock.json` 을 따로 정리한다. 먼저 지우면 한자 · 토막 난 말이 돌아올 수 있다.
- 옛 계획 · 설계 · 디자인 기록 문서에 남은 gstack 이름 — 그때의 기록이라 그대로 둔다.

## 2. How
- 지우기와 문구 바꾸기만 한다. 앱 코드 변경 없음, DB 마이그레이션 없음.
- 가지: `deploy` 에서 딴 `gstack-copy-removal` → `deploy` 로 PR.
- 영향: PC 에서 받으면 `.agents/skills/gstack/` 의 추적 파일이 사라진다. 그 안에 만들어 둔 생성물이 있으면 디스크에 남지만 `.agents/` 무시 줄 때문에 변경으로 뜨지 않는다. 배포 이미지는 `COPY . .` 라 그만큼 가벼워진다.
- 되돌리기: 커밋 하나 `git revert`.

## 3. Steps
- [x] 1. 삭제 + 딸린 설정 · 시험 · 지침 수정
- [x] 2. 검증 → 커밋 → 푸시 → PR

## 4. 검증 기준
- [x] `APP_OK`
- [x] `python tools/design/ssot_lint.py docs/design` 통과(90개)
- [x] `tests/harness` + `tests/contracts` + `tests/domains/test_docs_facing_registry.py` — 718 통과 · 1 건너뜀(커밋 `2f71383dd` 뒤. 최상위 허용 목록 시험은 커밋된 트리를 보므로 커밋 전에는 빨갛다)
- [x] 복사본 경로(`.agents/skills/gstack` · `setup_gstack`)를 읽는 코드 · 시험 · CI · 지침이 남아 있지 않다. 남은 것은 `.gitignore` 의 설명 줄과 옛 기록 문서뿐이다
- [ ] **여기서 확인 못 한 것**: PC 에서 받은 뒤 `git status` 가 깨끗한지(옛 생성물이 있었다면 `.agents/` 무시로 가려지는지)

## 5. 참고 자료
- `docs/harness/policy/DECISIONS.md` [2026-05-30] gstack 정본은 PC 설치본 하나 · [2026-09-10] 하네스 ablation v2(gstack 57 → 9종)
- `docs/plans/2026-09-09-harness-ablation-v2-drafts/DELETE_LIST.md` §9
