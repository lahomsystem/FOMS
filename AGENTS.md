# FOMS 프로젝트 — 작업 절차

Claude Code 세션이 루트 `CLAUDE.md` 다음으로 읽는 절차 문서다. `CLAUDE.md` 는 늘 읽히는 사실 · 취향만 담고, 절차 전문은 여기에 둔다. 문서의 예시 명령은 따로 적지 않으면 PowerShell 5.x 기준이다.

## 일꾼이 알아야 할 것 (일꾼은 이 절만 읽고, 나머지는 브리프가 가리킬 때만 그 절을 찾아 읽는다)

- 할 일은 브리프 한 장이 전부다. 설계서 · 원장을 통째로 읽지 않는다 — 브리프가 가리킨 절 · 줄 범위만 읽는다. 파일 위치는 브리프에 붙은 파일 지도(`python tools/harness/feature_map.py <기능>`)를 먼저 본다.
- 서로 기대지 않는 읽기 · 찾기는 한 요청에 묶어 부른다. 큰 파일은 `offset`/`limit` 이나 `grep -n` 으로 필요한 곳만 읽는다. 셸로 `cat` 통째 읽기는 하지 않는다.
- 근본 원인만 고친다(아래 '문제 수정 정책'). 브리프 밖 파일은 고치지 않고 보고에 적는다.
- 코딩 규약: structured_data(JSONB)는 `copy.deepcopy` → 수정 → 재대입 → `flag_modified(order, 'structured_data')` → commit. API 응답 `{'success', 'data', 'error'}`. jQuery 금지, 인라인 스타일 금지(`static/css/foundation/erp-pro.css`), Jinja→JS 는 `data-*` + `safeJsonParse`.
- 시험은 바꾼 파일에 닿는 것만 돌린다. 전체 시험(`pre_push_smoke.ps1`) · 5분 넘는 명령 · push · 커밋 메시지 정하기는 총괄 몫이다. 종료 코드는 파이프 뒤에서 읽지 않는다.
- 생산 화면 시험을 새로 쓸 때는 날짜 이름 파일을 만들지 말고 같은 기능을 보는 파일에 더한다. 공정 · 주문 · 화면 주소 · 화면 글은 직접 적지 말고 `tests/support/production_*.py` 도구 상자(roles · orders · open_home · open_sheet · press · find · words)를 쓴다.
- 한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. 글을 일꾼(서브에이전트)에게 맡길 때도 이 줄을 그대로 넘긴다. 화면 글(템플릿 · JS 안내 문구 · 알림)도 사장님 · 직원이 평소 쓰는 업무 말로 쓴다. 한자 글자는 쓰지 않는다. 직원이 늘 쓰는 한자말(연결 · 확인 · 보류)은 그대로 쓰고, 순우리말을 새로 지어내지 않는다(CLAUDE.md 와 같은 줄 — 줄이지 말 것).
- 끝나면 20줄 안으로만 보고: 바꾼 파일 · 돌린 시험과 결과 원문 한 줄 · 남은 일 · 확인 못 한 것.

---

## 하네스 정책 단일 기준

- **앱 import 검증 성공 문자열(표준)**: `APP_OK` — `python -c "import app; print('APP_OK')"` 로 확인한다.
- **브라우저**: 화면 확인·수동 재현·QA·디자인 검수는 Playwright(`pyproject.toml` 의 `pytest-playwright`, 처음이면 `python -m playwright install chromium`)로 직접 띄워 화면을 찍고 읽는다. 서비스 워커가 얽힌 문제는 헤드리스만으로 결론 내지 않는다(`docs/guides/DEPLOY_PRODUCTION_STRESS_TEST.md`).
- **훅 fail-open**: 세션을 막지 않기 위해 예외를 삼키는 방식은 실패가 로그 등으로 남는 경우에만 허용한다. 묵시적 무시(조용한 swallow)는 금지한다.
- **작업 레벨**: 코어 변경(DB/Auth/API, 배포 인프라, 하네스 인프라 — Hooks/Rules/Agents/검증 흐름)은 아래 공통 실행 프로토콜을 따른다. 단순 UI 변경·타이포는 바로 코딩한다. 코어 변경 게이트는 pre_push_smoke·branch protection 이 코드로 강제한다.
- **말씀 지키기**: 사장님 말씀은 훅이 창마다 장부에 적고, 대화가 압축된 뒤와 `fixer` · `mockup-judge` 일꾼이 시작할 때 글자 그대로 다시 넣는다. 스테이징에 올리면 푸시 도구가 띄워 볼 화면과 판정 일꾼을 부를 일인지 알려 준다. 판정 일꾼을 부를 때 시안이 있으면 그 경로를 부르는 글에 적는다. 운영에 병합한 뒤에는 어느 말씀이 허락이었는지 보고에 적고, 없었으면 없었다고 적는다. 외울 명령은 없다. 끄려면 `docs/harness/policy/order_gate.json` 의 `mode` 를 `off` 로 바꾼다(말씀은 계속 적힌다). 정본 `docs/specs/2026-12-22-keep-rebuild_SPEC.md`.

## 공통 실행 프로토콜 (핵심 코어 변경 시)

- **Research**: `docs/harness/policy/DECISIONS.md` + `docs/ARCHIVE_INDEX.md` 를 먼저 조사한다.
- **Plan**: `docs/guides/SPEC_TEMPLATE.md` 기준으로 Spec 또는 실행 계획을 먼저 확정하고 사용자 승인을 받는다.
- **Implement**: 승인 후 구현하고, 완료 전 바뀐 파일에 닿는 시험과 `APP_OK` 로 검증한다.

## 절대 규칙: 성능 회귀 원천 차단

코드/기능 추가가 서버·페이지를 느리게 만드는 것을 머지 전에 차단한다.
- **자동 강제**: `tests/performance/test_perf_regression_guard.py`(`scripts/ops/pre_push_smoke.ps1` 포함, exit 0 아니면 push 금지) — G1 `<script>` 는 기본 `defer`/`type=module`, 렌더 차단 동기 스크립트 금지 · G2 외부 CDN 동기 스크립트 금지(무거운 라이브러리는 사용 시점 lazy 로드, 공용 partial 에 페이지 전용 무거운 JS 금지) · G3 서비스워커 network-first fetch 는 timeout+캐시 폴백(무한 대기 금지) · G4 ERP shell fragment 에서 재실행되는 JS 는 idempotent(전역 listener 는 `window.__*_BOUND` 같은 singleton guard). 규칙 본문·사유: `docs/guides/PERFORMANCE_GUARDRAILS.md`.
- **쿼리**: JSONB/text `cast(...).ilike` 인덱스 없이 hot path 금지(부분일치=trigram, id=`@>`). N+1 금지(`in_(ids)` 배치), 매 요청 무거운 계산은 캐시. 마이그레이션 CONCURRENTLY+다중 replica 는 세션 레벨 advisory lock.
- **검증**: 대시보드/리스트/검색/액션 변경은 서버 TTFB 측정 + `EXPLAIN` 으로 Seq Scan 없음 확인(예외: 한두 글자 검색은 주문 표 검색용 칸 하나를 일부러 훑는다 — 설계서 `docs/specs/2026-12-19-short-term-search_SPEC.md`). "느리다"는 서버 TTFB 부터 분리 측정. SW 는 실제 Chrome 에서 검증.
- **점검 스킬**: 정본 `.claude/skills/perf-guard/` · `.claude/skills/perf-audit/`(전역 복제 금지). Claude=`/perf-guard`·`/perf-audit`, 그 밖의 도구는 그 SKILL 을 읽거나 `python tools/perf/perf_scan.py` 를 직접 돌린다. 절차·체크리스트 `docs/guides/PERFORMANCE_GUARDRAILS.md` · `ERP_SLOWDOWN_RADAR.md`.

## 절대 규칙: 문제 수정 정책

- **근본 원인을 고친다**: 증상만 덮는 수정 · 임시 조치 · 워크어라운드는 정식 수정으로 내지 않는다. 긴급해서 임시 조치를 하면 임시라고 밝히고 후속 근본 수정 계획을 바로 적는다.
- **디버깅**: `.claude/skills/diagnosing-bugs/SKILL.md` 의 절차부터.

---

## 프로젝트 기본 정보

- **워크플로 단계**: RECEIVED → HAPPYCALL → MEASURE → DRAWING → CONFIRM → PRODUCTION → CONSTRUCTION → CS → COMPLETED. `app.py` 는 앱 초기화만(라우트 추가 금지, 새 API 는 `foms/api/` Blueprint). 스택 · 배포 · 커밋 규칙은 `CLAUDE.md`.
- **Railway 바깥 문(공개 TCP 프록시) 접근 규칙 (2026-10-22)**: 운영 · 스테이징의 DB 와 Redis 바깥 문은 모두 닫아 둔다(2026-12-23). `DATABASE_PUBLIC_URL` 로는 붙지 못한다. 점검·수정은 ① `railway ssh` 로 컨테이너 안에서 한다(가드 ask, 스테이징은 `-p <FOMS-DEV 프로젝트 ID>` 를 붙인다). 읽기: `railway ssh -s web -e production -- python scripts/maintenance/readonly_probe.py --sql-b64 <base64 SQL>`(스테이징 서비스 이름은 `FOMS`). `tools/ops/` 도구: `railway ssh -s web -e production -- "sh -c 'python tools/ops/<도구>.py … --dsn \$DATABASE_URL'"`(만든 파일은 다음 배포 때 사라지니 바로 내려받는다). `psql`: `railway ssh -s Postgres -e production -- "env -u PGHOST -u PGHOSTADDR -u PGPASSWORD psql -P pager=off -w -h /var/run/postgresql -U postgres -d railway -Atc 'SELECT 1'"`(개발 PC 의 파일과 표준 입력은 넘기지 못한다). ② 바깥 문이 꼭 필요하면 **사용자가** 대시보드 Settings › Networking 에서 TCP 프록시를 만든다(CLI 5.15.0 부터는 `railway tcp-proxy create` 로도 만들 수 있지만, 이것도 사용자 승인을 먼저 받는다) → 작업 → `tcpProxyDelete` 로 지운다. Railway CLI 변경·`.proxy.rlwy.net` 접속·backboard GraphQL mutation 은 가드가 ask 한다(`docs/specs/2026-10-22-railway-api-mutation-guard_SPEC.md`). **운영 변경 승인은 대화에서 받는다 — 가드는 안전띠다.**
- **한글 출력 인코딩 (절대 규칙, 계약 `PS-ENC-01`)**: 한국어 로케일 Windows는 콘솔·프로세스 기본이 cp949다. ① 한글(비-ASCII)을 담은 `.ps1`은 **UTF-8 BOM 필수** — BOM이 없으면 PowerShell 5.1이 소스를 cp949로 디코드해 문자열이 깨지고 파싱 에러까지 난다. ② 같은 스크립트는 상단(`param` 블록 뒤)에서 콘솔 출력을 UTF-8로 강제한다: `$OutputEncoding = New-Object System.Text.UTF8Encoding $false` + `[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false`. ③ python은 `PYTHONIOENCODING=utf-8`·`PYTHONUTF8=1` 전제(Claude Code는 `.claude/settings.json` env에 등재) — 미설정 시 한글 출력이 mojibake가 되고 em-dash(`—`) 같은 비-cp949 문자는 `UnicodeEncodeError`로 스크립트가 죽는다. ④ 파일 입출력은 항상 `encoding="utf-8"` 명시. 강제: `tests/harness/test_powershell_encoding_contract.py` (pre_push_smoke 서브셋 포함).
- **실서버 측정 계정 `claude_master` (전 에이전트 공통 구속)**: 기본 테스트=staging(전 활동 허용), production=사용자 명시 요청 1건당 1회·관측만·기본 잠금(`is_active=false`)·실데이터 불가침(가상 주문 `CLAUDE-TEST-`+더미 연락처, 부하 테스트 금지). 정본: [`docs/guides/REAL_SERVER_TEST_ACCOUNT.md`](docs/guides/REAL_SERVER_TEST_ACCOUNT.md).

## 코딩 규약

- **Python**: 함수 50줄 이하·한 가지 역할. docstring(목적·파라미터·반환값)·타입 힌트 필수(신규 함수). bare except 금지(구체적 예외 명시), 하드코딩 비밀키 절대 금지. API 응답 형식 통일 `{'success': True/False, 'data': ..., 'error': ...}`.
- **새로 쓴 구역(`foms/areas/<구역>/` · foms 아래 core 폴더 · `frontend/<구역>/` · `templates/<구역>/`)**: `python -X utf8 tools/qa/clean_area.py` 의 기준을 예외 없이 지킨다(CI 가 막는다). 화면 · API 는 `routes.py`, 업무 규칙은 `service.py`, DB 읽기는 `queries.py`, 들어오는 값 검사는 `schemas.py`. 다른 구역은 `service.py` 만 부른다. 화면 코드의 시험은 `tests/frontend/<구역>/` 에 쓰고 `npm test` 로 돌린다. 설명글은 무엇을 하는지와 왜 그런지만 짧게 쓴다. 날짜 · 정한 사람 · 바뀐 이력은 커밋 메시지에 적는다. 꼭 필요한 예외는 그 줄에 `# noqa: 규칙 — 까닭`.
- **옛 코드와 새 코드가 함께 있는 동안 (2026-12-25 부터)**: 새 기능도 급한 수정도 평소처럼 한다. 다만 새 코드가 이미 있는 구역의 옛 코드를 고치면 새 코드도 함께 고친다. 빠뜨리면 `python -X utf8 tools/qa/in_step.py` 가 어느 파일인지와 맞추는 명령을 알려 준다(CI 도 막는다). 파일이 어느 구역인지는 `python -X utf8 tools/qa/areas.py --list 정산` 처럼 본다. 다 옮기면 이 줄을 지운다.
- **structured_data(JSONB) 수정 패턴 (필수)**:
  ```python
  import copy
  from sqlalchemy.orm.attributes import flag_modified
  sd = copy.deepcopy(order.structured_data or {})
  # ... 수정 ...
  order.structured_data = sd
  flag_modified(order, 'structured_data')
  db.commit()
  ```
- **Frontend**: 인라인 스타일 금지 → `static/css/foundation/erp-pro.css` 체계(ratchet 테스트 `tests/harness/test_harness_drift_guard.py` 가 개수 증가를 막는다). jQuery 금지 → `querySelector`·`fetch()`(try/catch + `data.success` 검증 필수). 인라인 script 300줄 초과 시 `.js` 분리, 템플릿 800줄 초과 시 partial 분리. Jinja2→JS 데이터는 `JSON.parse('{{ x|tojson }}')` 금지 → `data-*` 속성 + `safeJsonParse`. CSS · JS 주소는 `{{ asset_url('css/…') }}` 로 쓰고 `?v=` 숫자를 손으로 적지 않는다 — 파일을 고치면 주소가 저절로 바뀐다(막는 시험 `tests/contracts/assets/test_hand_pins.py`, 병합하다 `?v=` 줄에서 부딪히면 `asset_url` 쪽을 남긴다).
- **사진 · 동영상 올리기는 줄여서 올린다 (필수, 2026-12-28 사장님 지시)**: 사진이나 동영상을 올리는 기능을 새로 만들거나 고칠 때는 줄이기를 꼭 함께 넣는다. '증거로 쓸 사진이라서', '크게 봐야 해서'는 줄이지 않을 까닭이 되지 않는다.
  - 사진: 긴 변 1920px, 품질 0.8 안팎. 한 장씩 보내면 `compressImageFile(file, { quality: 0.8, pngToJpeg: true })`, 여러 장이면 `fomsUploadOrderAttachmentsBatch`(둘 다 `static/js/runtime/upload-progress.js`), 새 화면 코드는 `frontend/shell/bridges/photos.ts`, 협력사 화면은 `PartnerShrink` 를 쓴다. 브라우저가 못 여는 아이폰 HEIC 는 서버가 `foms/services/files/heic_convert.py` 로 줄인다. 줄이기를 새로 짜지 않는다.
  - 동영상: 사진과 똑같이 줄여서 올린다. 다만 같이 쓰는 줄이기 도구가 아직 없어서 지금 있는 화면은 원본을 올린다. 동영상을 받는 기능을 새로 만들 때는 줄이기까지 설계에 넣고, 넣을 수 없으면 만들기 전에 사장님께 여쭙는다.
  - 줄이지 않는 것: 도면(가는 선), 로고, 서명, 화면을 갈무리한 PNG, 사진이 아닌 파일. 여기에 새로 더하려면 사장님께 먼저 여쭙는다.
  - 막는 시험: `tests/domains/test_upload_compression_surface_contracts.py` · `test_upload_screens_coverage.py`(줄이지 않는 사진 길이 생기면 실패한다. 동영상은 시험이 보지 못하니 사람이 챙긴다).
- **Database**: PostgreSQL 15+, SQLAlchemy 2.0 ORM, Alembic. 마이그레이션은 autogenerate 후 수동 검토 + `downgrade()` 포함. 칸 · 표 지우기 · 이름 바꾸기 · NOT NULL 은 두 번에 나눠 낸다 — 먼저 그 칸을 안 쓰는 코드, 다음 배포에 스키마(`tests/contracts/runtime/test_migration_backward_compat.py` 가 강제, 예외는 `# compat: old-code-safe — <까닭>`). CONCURRENTLY 는 `migrations/ddl_helpers.py` 의 `run_concurrently` · `unbounded_autocommit_block` 으로만 낸다. 리비전은 하나씩 따로 커밋되므로 중간에 실패해도 앞 리비전은 DB 에 남는다 — 되돌리는 배포에서도 이미 올라간 리비전 파일은 지우지 말고, autocommit 문은 두 번 돌려도 같은 결과가 나오게 쓴다.

## 푸시 전 로컬 검증 (deploy/main)

`deploy` 에 올릴 때는 **`python tools/harness/deploy_push.py`** 한 줄이다(2026-12-09): 최신 받기 → 맞추기 → 남의 커밋 섞임 검사 → 규칙 검사와 ruff(줄 서지 않음) → 큰 시험 차례 받기 → 그 사이 deploy 가 바뀌었으면 맞추고 규칙 검사 다시 → 고른 시험 → 잠금 안에서 받기 · 맞추기 · 남의 커밋 섞임 검사 · `git push origin HEAD:deploy` → 차례 넘기기. 모든 화면에 닿는 파일(models.py 등)을 고쳤으면 고른 시험 대신 임시 브랜치 `deploy-check/…` 로 GitHub 검사 셋을 먼저 통과시키고, PC 는 GitHub 가 못 하는 시험만 돈다(2026-12-24, 끄려면 `FOMS_GITHUB_FIRST=off`, 설계서 `docs/specs/2026-12-23-pc-github-tests_SPEC.md`). 거절되거나 GitHub 연결이 끊기면 두 번까지 다시 시도한다. 종료 코드 0=올림 · 1=실패(smoke 실패 포함) · 2=맞추다 부딪힘(풀지 말고 멈춤) · 3=남의 세션 커밋이 섞임. 맞추다 멈추면 되돌리기 전에 고쳐진 파일의 사본을 `docs/harness/runtime/rebase-keep/` 에 뜨고(14일 뒤 치움), 그 사이 다른 창이 고친 상관없는 파일은 폴더에 그대로 둔다. 글이 또 바뀐 파일은 사본을 덮지 않고 같은 사본 폴더 안에 판을 나눠 따로 남긴다. 되돌리지 못했다는 알림이 나오면 거기 적힌 명령만 하고 `git rebase --abort` 는 쓰지 않는다(2026-12-22, `tools/harness/rebase_keep.py` · `rebase_keep_copy.py` · `rebase_keep_notice.py`, 설계서 `docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md`). 세션 id 는 환경 변수 `CLAUDE_CODE_SESSION_ID` 에서 자동으로 읽고(메인 체크아웃에서는 꼭 필요, 없으면 `--session-id` — 환경 변수와 다르면 거절), 진행 중인 rebase · merge · 떨어진 HEAD · 커밋 안 한 변경이 있으면 아무것도 안 하고 멈춘다, `--skip-smoke` · `--dry-run` 을 줄 수 있다. **커밋과 `deploy_push.py` 는 따로 부른다** — 커밋은 git `post-commit` 훅이 그 순간 세션 레저에 적지만(2026-12-22), 훅이 아직 안 깔린 폴더나 훅이 못 적은 커밋은 Bash 한 번이 다 끝난 뒤에야 적힌다. 그럴 때 `git commit … && python tools/harness/deploy_push.py` 를 한 줄로 묶으면 방금 만든 내 커밋을 "레저 밖"으로 보고 exit 3 으로 멈춘다(2026-12-09 실제로 겪음, 지금은 smoke 를 돌리기 전에 멈춘다). 줄 서기를 끄려면 `FOMS_PUSH_NO_LOCK=1`. smoke 단독 실행은 `powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1` — **가벼운 smoke**(2026-12-22): ① 규칙 검사(파일 · 함수 길이, 상태 문서 글자 수, 불러오기 규칙 — 머리에 `# smoke-select: rule-first` 를 단 시험)를 맨 먼저 돌려, 걸리면 그 자리에서 멈춘다. ② APP_OK, SSOT lint, ruff(CI 와 같은 명령). ③ 바뀐 파일에 닿는 시험만 골라 돌린다(`tools/harness/smoke_select.py`). 앱 시험을 전부 도는 것은 모든 화면에 닿는 파일(models.py · app.py · db.py · run.py · pyproject.toml · uv.lock · pytest 설정 · tests/conftest.py · foms/platform 의 `__init__.py` · `app_factory.py` · `http.py`)이 바뀌었을 때뿐이다. `-Full` 또는 `FOMS_SMOKE_FULL=1` 이면 옛 전체 스위트(`-n auto`). **전체 확인은 CI 몫이다.** 설계서 `docs/specs/2026-12-23-push-faster-2_SPEC.md`(앞선 것 `docs/specs/2026-12-22-push-faster_SPEC.md` · `docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md`). **UI/CSS/템플릿 변경 시** 기본 게이트는 PNG visual regression이 아니라 **`test_p1_mockup_*` 구조 테스트**(subset 포함). win32 PNG `--update-snapshots`·`-Visual`은 UI 안정기에만 선택. `tests/harness` 는 하네스를 고치면 그 파일과 관계있는 시험만, 그 밖에는 `# smoke-select: repo-guard` 표시가 붙은 시험만 돈다. 전부는 CI 가 푸시마다 돈다(2026-12-23). 일꾼은 8(`FOMS_SMOKE_WORKERS` 로 낮춤). **git push 시 자동 실행 아님**(날 `git push` 는 이 smoke 를 건너뛴다) — GitHub Actions `test` job이 담당(PNG visual job 비활성). 상세: [`docs/guides/PRE_PUSH_SMOKE.md`](docs/guides/PRE_PUSH_SMOKE.md). (2026-11-07) 푸시 전에 직접 확인할 때는 `python tools/harness/smoke_select.py --run`(고친 파일에 닿는 시험만 골라 돌린다)이나 시험 파일 이름을 적은 `pytest` 로만 하고, production 승격 가지(cherry-pick)는 PR CI 가 전체를 도니 충돌·건너뛴 커밋이 있을 때만 관련 시험을 돌린다. 같은 PC 의 큰 시험(xdist 2개 이상)은 `tests/_big_run_lock.py` 가 한 번에 하나씩 온 차례대로 줄 세우고(푸시가 늘 먼저다. 30분을 기다렸고 메모리가 넉넉하면 함께, 60분이면 그냥 시작한다), 시험 파일을 700개 넘게 부르거나 `tests/harness` 를 통째로 부르는 실행은 시작하지 않는다(`tests/_whole_run_guard.py`. 꼭 필요하면 `FOMS_RUN_ALL=1`). 가상 태블릿은 낮은 순위로 켜고(PowerShell `(Get-Process qemu-system*).PriorityClass = 'BelowNormal'`), 다 쓰면 바로 끈다(2026-12-23). `docs/` 와 `.md` 만 바뀐 푸시는 앱 켜기와 ruff 를 건너뛰고 그 문서 이름 · 경로 · 폴더가 코드 글자로 적힌 시험과 `# smoke-select: doc-guard` 표시 시험만 돈다(`tools/harness/smoke_select.py` · `smoke_docs_only.py`, 설계서 `docs/specs/2026-12-20-push-smoke-doc-tests-narrow_SPEC.md`). 설계서 `docs/specs/2026-11-07-test-run-speed_SPEC.md`.

- **push 후 CI green 확인이 "push 완료"의 정의다— 단, 확인은 논블로킹**: `deploy`/`production` 반영 후 `python tools/harness/ci_watch.py`(기본 HEAD·deploy; production은 `... HEAD production`)로 CI 완료를 감시한다. GitHub 검사를 먼저 통과한 커밋이 그대로 올라갔으면 성능 검사와 스테이징 반영만 본다(명령은 `deploy_push.py` 가 알려 준다). deploy CI(ci · harness-ci · postgres-lane)는 커밋마다 끝까지 돈다(다음 push 가 앞 커밋 CI 를 취소하지 않음). perf-gate 만 스테이징 하나를 재서 취소될 수 있고, 그때 ci_watch 는 같은 가지 뒤 커밋의 push perf-gate 결과로 대신 본다. exit 0=green, **exit 1=코드 실패 → 근본 수정 → pre_push_smoke → 재푸시까지가 한 작업 단위**, exit 2=자동 재실행(재폴링), exit 3=gh 미설치/미인증. **블로킹 완주 대기 금지** — 백그라운드 실행하거나 `--quick`(폴링 없이 단발 조회: exit 0/1/3 + **4=진행 중**)으로 즉시 상태만 보고 작업을 계속한다. Claude Code는 push 감지 시 `post_push_watch` 훅이 논블로킹 안내를 주입하고. **CI green 은 배포 반영과 다른 질문이다** — green 뒤 `python tools/ops/check_deploy_drift.py`(읽기 전용, exit 0=일치·1=누락·2=판정 불가)로 Railway 가 그 커밋을 실제로 배포했는지 대조한다. 2026-09-22 에 PR #414 머지 이벤트를 Railway 가 흘려 CI 도 브랜치도 정상인 채 **1시간 13분간 운영이 옛 코드로 돌았다**(앞뒤 머지는 2초 만에 배포됐고 머지 커밋에 `railway-app` 체크수트도 있었다 — 저장소에는 아무 신호가 없다).

## 브랜치·푸시 권한 (절대 규칙)

- **기본 푸시 대상은 `deploy`(스테이징, lahom-dev)** 다. 흐름은 `deploy`(스테이징) → 사용자 검증·승인 → `production`(운영) 승격이다.
- **운영(`production`) 브랜치로의 push·force-push·reset은 사용자가 명시적으로 "production 푸시/배포"를 요청했을 때만** 수행한다. 어떤 도구·모델도 임의로 `production`에 푸시하지 않는다.
- **production 승격 기본 = 세션 자기 커밋 cherry-pick (절대 규칙)**: 사용자가 "커밋 모두 푸쉬", "전체 푸쉬", "deploy 전체 승격" 등 전체 반영을 **명시**하지 않는 한, production 승격은 **해당 LLM 작업 창(세션)이 이번 작업에서 만든 커밋만 cherry-pick**해 반영한다. deploy HEAD 전체 merge·push 금지. 여러 창이 같은 워킹트리·`deploy` 브랜치를 공유하므로 deploy HEAD에는 타 세션의 미검증 커밋이 섞여 있다 — 전체 승격은 스테이징/운영 구분을 붕괴시키고 운영을 오염시킨다.
- **cherry-pick 승격 절차**: ① 세션이 만든 커밋 SHA 목록을 `git log`로 직접 확정(타 세션 커밋 혼입 검사) ② **baseline 완전성 사전검사** — `python tools/harness/promote_completeness.py --shas <sha…>` (파일 교집합 × `git cherry +`만 missing; cherry-pick 동등 `-`는 제외). incomplete면 의존 포함/PC-only/중단을 사용자에게 확인 ③ `git fetch` + `git ls-remote`로 `origin/production` 정본 확인 ④ 짧은 경로(`c:/tmp`) worktree를 production 기반으로 생성 ⑤ 확정 SHA만 `git cherry-pick` ⑥ `gh pr create --base production` (직접 `HEAD:production` 푸시 금지) ⑦ 합치기 바로 전에 `python tools/ops/release_watch.py --target production points --save var/before.json` 으로 되돌아갈 배포를 저장하고, 합치자마자 `… watch <병합 커밋>`, 끝나면 `… check`, 다음 날 아침 `… night-job` 으로 본다. 되돌리기는 `python tools/ops/release_rollback.py` 이고 실행할 때마다 먼저 묻는다. 헬퍼: `python tools/harness/promote_own_to_production.py --session-id <id>` (또는 `--shas`). 운영은 아직 `?v=` 손 숫자라(deploy 는 `asset_url`) 이 헬퍼가 바뀐 화면 파일의 숫자를 올린다 — 손으로 cherry-pick 하면 기기가 옛 화면을 하루까지 쓴다(2026-12-24, 버전 전환 커밋은 의존으로 함께 올리지 않는다). **cherry-pick 충돌은 타 세션 커밋 의존 신호 → 임의 해결 금지**, 의존 커밋 포함 여부를 사용자에게 먼저 확인한다. 설계: `docs/specs/2026-07-22-promote-completeness-design.md`.
- **"deploy 푸쉬"는 절대 `production`을 포함하지 않는다.** 모호하면 푸시 전 사용자에게 대상 브랜치를 확인한다.
- **deploy push 세션 격리 (ask)**: `deploy_push.py` 는 훅 밖에서 푸시하므로 같은 기준(`deploy_push_scope`)을 직접 검사해 남의 커밋이 섞이면 exit 3 으로 멈춘다. 날 `git push … deploy` 는 공유 워킹트리에서 시 `origin/deploy..HEAD`에 타 세션/미확인 커밋이 있으면 훅이 **ask** 한다(클라우드 세션에서는 답할 사람이 없어, 가드가 묻는 자리마다 까닭을 말하고 거절한다). 어디로 올라가는지는 적힌 글자가 아니라 실제 브랜치로 본다 — `git push origin HEAD` 는 지금 브랜치로 풀어 보고, 읽을 수 없거나 여러 브랜치를 한꺼번에 올리는 꼴은 묻는다. `deploy` 의 강제 푸시와 지우기는 GitHub 설정에서도 막아 두었다(2026-12-25). 사용자 선택: (1) **전체 포함 승인** — 기존 push / (2) **자기 몫만** — `python tools/harness/push_own_session_commits.py --session-id <id>` (임시 worktree + cherry-pick, production 승격과 대칭). 커밋 시 세션 레저(`docs/harness/runtime/session_commit_ledger.json`)에 SHA가 기록된다(`commit` · `revert` · merge 커밋 = 내 것, `cherry-pick` = 들여온 것 — 메인 체크아웃 푸시에서는 둘 다 통과). 적는 곳은 둘이다(2026-12-22): git `post-commit` 훅(`tools/harness/record_post_commit.py`)이 커밋 그 순간 적고, Bash 명령 뒤 훅이 빠진 커밋을 메운다(다른 창 것으로 이미 적힌 커밋은 건너뛰고, 명령에 적힌 커밋 수보다 주인 없는 커밋이 많으면 적지 않고 `session_commit_ledger.log` 에 남긴다). 훅은 창을 열거나 `session_worktree.py create` 를 돌릴 때 깔린다. 묻기 전에 원격 `deploy` 를 한 번 받아 와 이미 올라간 커밋은 빼고 센다(2026-12-02). 설계: `docs/specs/2026-07-16-deploy-push-session-isolation-design.md`.
- **세션 worktree 격리 (선택 표준, 2026-07-27 Phase 1 · 직접 만들기는 2026-12-08 부터 막음)**: 동시 2+창 코드 편집 시 `python tools/harness/session_worktree.py create` → 생성된 `c:/tmp/foms-s-*` 에서 작업한다(`cd` 후 실행). 작업 폴더를 직접 `git worktree add` 로 만드는 명령은 가드가 deny 한다(`tools/harness/worktree_add_policy.py` — 승격 가지 `-b promote/…` · `.claude/worktrees/` · 다른 저장소는 통과). 깨끗한 폴더에서 smoke 를 돌리려면 `create` 로 만든 폴더에서 자기 커밋을 `git cherry-pick` 한다. deploy 반영은 `git push origin HEAD:deploy`, 종료 시 `cleanup`(dry-run 확인 → `--remove`). **강제 아님** — 단일 창·한 줄 수정·핫파일(tablet 계약테스트 2종·`layout_head.html`)은 공유 트리 유지, 동시 권장 상한 2–3. 플랜: `docs/plans/2026-07-27-session-worktree-isolation-phase1.md`. 함정:
  - own=allow(ledger union 판정)는 명령이 실제로 도는 worktree 기준이다 — 메인 세션에서 `cd <worktree> && git push` · `git -C <worktree> push` 도 그 worktree 로 판정한다(2026-11-02).
  - 푸시 판정은 명령이 도는 폴더 원장과 메인 원장을 같이 읽고, rebase 뒤 새 SHA 는 모든 작업 폴더 원장에 이어 적힌다(2026-12-08, 설계서 `docs/specs/2026-12-08-push-guard-rebase-ledger_SPEC.md`).
  - 남이 고쳐 쓴 커밋은 한 번 묻는다(2026-12-09, 설계서 `docs/specs/2026-12-09-guard-wrapper-and-ledger-attribution_SPEC.md` F2): amend 는 돌린 세션이 옛 주인일 때만, rebase 는 내용이 같거나(`git patch-id`, 주변 줄 없이) 돌린 세션이 옛 주인일 때만 새 번호를 이어 적는다. 아니면 누구 것도 아니라서 올릴 때 "타 세션 커밋 포함"으로 묻는다. 기록은 메인 폴더 runtime 로그(record_rewrite_ledger.log)의 `[skip]` 줄.
  - non-fast-forward 는 `session_worktree.py sync`(ledger 밖 커밋은 refuse — cherry-pick/merge 유입 세탁 차단).
  - worktree 에서는 alembic·dev 서버 startup DDL 이 코드 수준에서 차단된다. 메인 트리의 미커밋·미추적 파일은 worktree 로 넘어가지 않는다. worktree push 뒤 메인 트리 작업 전 `git pull --ff-only origin deploy`.
- `production` 강제푸시·히스토리 리라이트(reset)는 고위험이므로, 명시 승인과 함께 정확한 타깃 커밋·영향 범위를 먼저 보고하고 `--force-with-lease`로만 수행한다.
