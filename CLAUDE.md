# FOMS 프로젝트 — Claude Code 세션 규칙 (v3, ablation v2 2026-09-10)

## 응답 (사용자 취향)
- 중간 보고 · 완료 보고는 한글로(2026-12-06 사장님 "중간, 완료 보고만 한글로 하면 돼"). 한자 글자는 쓰지 않는다. 직원이 늘 쓰는 한자말(연결 · 확인 · 보류)은 그대로 쓰고, 순우리말을 새로 지어내지 않는다(고유명사·코드·API 이름 예외). 요청 단위가 끝나면 다음 진행 선택지를 AskUserQuestion 으로 묻는다(초등학생도 알기 쉬운 표현).
- 한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. 글을 일꾼(서브에이전트)에게 맡길 때도 이 줄을 그대로 넘긴다.
- 커밋 메시지는 한글. UTF-8 파일로 저장해 `git commit -F <파일>` (Windows cp949 — `-m "한글"` 금지), 커밋 후 임시 파일 삭제.

## 프로젝트 사실 (저장소에서 유도 불가)
- FOMS 가구 주문 관리 ERP. Flask + SQLAlchemy 2.0 + PostgreSQL(JSONB) + Jinja2 + Vanilla JS. 코드는 `foms/`(api·services·web·persistence·platform), 모델 `models.py`, 템플릿 `templates/`, 정적 `static/`. 새 라우트는 `foms/api/`(JSON·API·webhook)·`foms/web/`(HTML) Blueprint, 등록 정본 `foms/platform/blueprints.py`. 새로 쓰는 구역은 `foms/areas/<구역>/` 에 두고 기준은 AGENTS.md §코딩 규약. 상수는 도메인 모듈 옆에 둔다(예 `foms/services/orders/erp_policy_constants.py`) — 루트 단일 상수 모듈은 없다.
- 배포 Railway + Cloudflare R2. 브랜치 `deploy`(스테이징) → `production`(운영). Railway 서비스는 web·WORKER·FOMS-cron·SIDEFX 4종이고 환경변수가 서비스마다 다르다.
- 여러 창이 같은 워킹트리와 `deploy` 를 공유한다. 동시 2+창 코드 편집이면 `python tools/harness/session_worktree.py create`(핫파일 예외·함정은 AGENTS.md). 작업 폴더를 `git worktree add` 로 직접 만들면 가드가 막는다(2026-12-08).
- Windows 11. Claude Code 셸은 Git Bash, `python` 은 PATH. 한글 출력은 UTF-8 강제(계약 PS-ENC-01, AGENTS.md).
- 실서버 측정 계정 `claude_master`: staging 은 자유, production 은 사용자 명시 요청 1건당 1회·측정만·기본 잠금·실데이터 불가침(가상 주문 `CLAUDE-TEST-`, 정본 `docs/guides/REAL_SERVER_TEST_ACCOUNT.md`).
- 브라우저: 화면 확인 · 재현 · QA · 디자인 검수 · 시안 비교 = Playwright 로 직접 띄워 화면을 찍어 본다(절차 AGENTS.md). Aside 는 "진짜 브라우저에서만 나는 문제" 확인과 바깥 사이트 조사에만 쓴다.
- MCP 정본 = 루트 `.mcp.json`(postgres·context7·solapi).
- 세션 시작에 `docs/AI_STATUS.md` 상단 40줄을 읽는다. 상태가 바뀌면 갱신한다(상단 4,000자 예산은 테스트가 강제). 작업 기록은 커밋 메시지와 PR 본문에 남긴다(따로 이력 문서를 쓰지 않는다 — `docs/AI_CHANGELOG.md` 는 2026-12-01 까지의 보관본). 결정 `docs/harness/policy/DECISIONS.md`.
- 앱 import 검증 표준 문자열 `APP_OK` — `python -c "import app; print('APP_OK')"`.

## Git (절대 규칙 — 코드 가드가 함께 강제)
- 기본 push 대상은 `deploy`. **production push 는 사용자가 명시 요청할 때만.** "deploy 푸쉬" 는 절대 production 을 포함하지 않는다. 예외 하나: 사용자 말 맨 앞이나 맨 끝에 `핫픽스` 또는 `hotfix` 가 있으면(글 가운데는 아님. 맨 끝의 `hotfix 해` · `hotfix로 하자` 처럼 짧은 말이 붙은 것도 핫픽스다. `hotfix 하지 마` 처럼 말리는 글과 묻는 글은 아니다) 그 수정의 운영 승격 요청을 겸한다(절차 `docs/guides/LONG_TASK_PROMPTS.md` ⑤, 2026-12-06 · 12-22 · 12-23 넓힘).
- production 승격 = 이 세션이 만든 커밋만 cherry-pick + PR(`python tools/harness/promote_own_to_production.py --session-id <id>`). 승격을 요청받은 일이면 deploy 푸시 바로 뒤에 PR 도 열어 두 CI 를 함께 돌리고, 둘 다 초록이고 스테이징에서 확인한 뒤에만 병합한다. deploy 전체 merge 는 "전체 푸쉬" 명시 시에만. cherry-pick 충돌 = 타 세션 의존 신호, 임의 해결 금지.
- deploy 는 `python tools/harness/deploy_push.py` 로 올린다(가벼운 smoke · 줄 서기 · 거절 시 재시도 · exit 0 이 완료 조건; `-Full`/`FOMS_SMOKE_FULL=1` 은 옛 전체, 전체 확인은 CI, 승격 가지는 PR CI 몫). push 뒤 CI green 까지가 완료(훅이 안내). 세션 격리 훅이 ask 하면 "전체 포함" 승인 또는 자기 몫만(`push_own_session_commits.py`).
- 절차 전문·헬퍼·워크트리 함정: `AGENTS.md` §브랜치·푸시.

## 코딩 규약 (프로젝트 고유)
- structured_data(JSONB) 수정은 `copy.deepcopy` → 수정 → 재대입 → `flag_modified(order, 'structured_data')` → commit (코드 전문 AGENTS.md).
- API 응답 `{'success', 'data', 'error'}`. 프런트: jQuery 금지, `fetch` 는 try/catch + `data.success` 검증, Jinja→JS 는 `data-*` + `safeJsonParse`. 인라인 스타일 금지 → `static/css/foundation/erp-pro.css`(ratchet 테스트가 강제).
- 사진 · 동영상을 올리는 기능은 새로 만들든 고치든 반드시 줄여서(리사이징) 올린다. 증거용 사진도 예외가 아니다. 쓰는 도구와 줄이지 않는 것(도면 · 로고 · 서명)은 AGENTS.md §코딩 규약.
- 성능 가드(pre_push_smoke 가 강제)·문제 수정 정책(근본 원인만)·마이그레이션 규약 전문: `AGENTS.md`. 디버깅은 `diagnosing-bugs` 스킬부터.

## 작업 방식
- 코어 변경(DB/Auth/API·배포·하네스)은 Spec → 승인 → 구현. 단순 UI·타이포는 바로 코딩. 스킬은 온디맨드로만 부르고, git 관련 스킬보다 위 Git 규칙이 우선한다.
- 일꾼 배정(모델 · effort · 올리기 · 동시 수)은 전역 `~/.claude/CLAUDE.md` 한 줄이 정본이다. 이 저장소 일꾼 이름: 설계 · 큰 계획 `planner`(Fable) · 고치기 `fixer`(Sonnet) · 검토 · 원인 `reviewer`(Opus) · 찾기 `Explore`.

# Compact instructions
압축 시 보존 우선순위: 작업 브랜치·HEAD SHA, 검증 명령과 마지막 결과 원문, 미해결 실패, 편집 파일 경로, 사용자 승인·결정. 탐색성 read/grep 출력은 버린다.
사장님 말씀은 압축된 뒤 훅이 글자 그대로 다시 넣으니 옮겨 적지 않아도 된다. 요약에는 말씀마다 어디까지 했는지(끝냄 · 하는 중 · 아직)와 시안 파일 경로 · 줄을 적는다.
