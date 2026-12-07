# 코드 정리 — 설계서 (2026-12-06)

> 승인: 2026-12-06 사장님 "1 ~ 3단계까지" (두 번째 질문 창, 8절). 4단계는 건마다 다시 여쭙니다.
> 작업 자리: 세션 워크트리 `c:\tmp\foms-s-code-cleanup` · 가지 `session/code-cleanup` · 바탕 `origin/deploy` `2b0a6bf0d`
> 원장(승인 뒤 만듦): `docs/plans/2026-12-06-code-cleanup-ledger.md`

## 1. 사장님이 정한 것 (글자 그대로)

- 요청: "코드 정리를 한번도 안해서 죽은 코드, 중복 코드, 비효율적인 코드(길이가 필요없이 긴)등의 코드를 찾아 지금 현재까지 FOMS 프로젝트 코드를 개선하자는 거야"
- 12-06 질문 창 답
  - 어디서부터: "전체 다 진행" — 기준 세우기 · 죽은 코드 지우기 · 겹친 코드 합치기 · 긴 함수 쪼개기 넷 다.
  - 점검 도구: "둘 다 깔기 (추천)" — ruff · vulture.
  - 오래 손대지 않은 묶음: "목록 보고 하나씩 정하기 (추천)"
  - 부르는 화면이 없는 주소: "한 번 확인하기 (추천)" — 운영 접속 기록을 읽기만 한다.
- 12-06 두 번째 질문 창 답: 8절에 적습니다.

## 2. 다시 잰 것 (12-06)

재는 방법은 세 가지입니다. ruff 0.17.6(안 쓰는 import · 변수), vulture 2.16(안 쓰는 함수 · 클래스), 그리고 직접 만든 세는 스크립트(겹침 · 길이 · 누가 부르는지).

**죽은 코드**

- 시험까지 쳐도 아무도 안 쓰는 제품 함수 39개(571줄) · 클래스 7개(193줄) · 메서드 8개(40줄). 합쳐 54개, 800줄 남짓.
- 제품에서는 안 쓰고 시험만 쓰는 제품 함수 · 클래스 · 메서드 81개(1,679줄). 일꾼 큐가 이름 글자로 부르는 것이 섞여 있어 그대로 믿을 수 없습니다.
- 안 쓰는 import 273곳(제품 121곳 57파일 · 시험 108곳 78파일 · tools 19 · scripts 16 · migrations 8 · .claude 1), 안 쓰는 변수 48곳(제품 16 · 시험 28 · 그 밖 4).
- 구문이 깨져 아예 못 도는 파일 1개: `tools/perf/build_layout_shared_bundle.py`(8번째 줄).

**겹친 코드**

- 시험 준비 함수를 파일마다 베껴 쓴 것이 가장 큽니다. `_login` 이 258파일, `_order` 가 236파일, `_make_user` 가 120파일에 있습니다. 이 가운데 글자까지 똑같은 것만 177묶음 519벌, 3,014줄입니다.
- 제품 쪽 겹침은 2단계(죽은 것 지우기)가 끝난 뒤 다시 재서 목록을 만듭니다. 죽은 것이 섞여 있으면 겹침 숫자가 부풀기 때문입니다.

**쓸데없이 긴 코드**

- 100줄 넘는 함수 138개(24,600줄). 그 가운데 400줄 넘는 것이 11개입니다.
- 1,000줄 넘는 파일: 파이썬 37 · JS 23 · CSS 16 · 템플릿 11 · 시험 19.
- 파일 크기를 막는 장치는 이미 있습니다(`tests/harness/test_file_size_ratchet.py` — 파이썬 500줄 · JS 300줄을 넘는 **새** 파일이 생기면 빨개짐. 지금 넘는 파일은 파이썬 175개 · JS 94개로 묶어 둠). 함수 길이를 막는 장치는 없습니다.

**부르는 화면이 없는 주소 — 운영 접속 기록 확인 결과**

운영 web 의 최근 32일(11-04 ~ 12-06) 접속 기록을 한 번 읽었습니다. 배포 277개를 모두 조회했고 그중 기록이 남은 배포는 195개입니다. 읽기만 했고 아무것도 바꾸지 않았습니다.

- 한 번도 안 불린 주소 10개
  - `/api/address_suggestions` · `/api/add_address_learning` · `/api/validate_address` (`foms/api/erp_map.py`)
  - `/api/upload-drafts/<번호>/cancel` · `/api/upload-drafts/<번호>/finalize` (`foms/api/files/upload_intent.py`) — `/api/upload-drafts` 로 시작하는 주소 전체가 0번입니다.
  - `/api/admin/partners/<번호>/price-lists/import` (`foms/api/partner_price_list.py`)
  - `/erp/api/users/list` (`foms/api/notifications/__init__.py`)
  - `/admin/test-r2` (`foms/web/admin/routes.py`)
  - `/__build` (`foms/platform/http.py`)
  - `/api/ops/backup-heartbeat` (`foms/web/admin/backup_status.py`)
- 살아 있는 것으로 확인돼 목록에서 뺀 주소 1개: `/channel/wam/cs-draft/app-handoff.js` — 화면 틀이 부르고, 기록에도 56번(11-11 ~ 11-20) 있습니다. 도구가 죽었다고 한 것이 틀린 예입니다.
- 이 확인의 한계: 숫자가 든 주소 셋은 POST 기록 43,559줄을 넘겨 읽어 셌습니다(가장 많은 두 주소는 빼고 읽음). 기록은 바깥에서 들어온 접속만 남기므로, 서비스끼리 안쪽 길로 부른 것은 보이지 않습니다. 한 달보다 드물게 쓰는 기능도 잡히지 않습니다.
- 따로 볼 것: `/api/ops/backup-heartbeat` 은 바깥 백업 작업이 "백업 성공"을 알리는 자리인데 32일 동안 0번입니다. 죽은 주소라기보다 **백업 성공 알림이 안 오고 있을 수 있다**는 신호입니다. 지우지 않고, 백업 상황판(`/admin/backup-status`)이 최신인지 따로 확인해야 합니다.

**오래 손대지 않은 묶음**

- `tools/` · `scripts/` 스크립트 212개 가운데, 실행 설정이 부르는 것 21개 · 다른 코드가 부르는 것 93개 · 시험만 부르는 것 29개 · **문서에만 이름이 남은 것 51개(5,195줄)** · **아무도 안 부르는 것 18개(1,281줄)**.
- `Add In Program/` 세 프로그램: FOMSBrainDesigner(48파일 10,766줄, 5월 17일 이후 손 안 댐) · WDPlanner(45파일 14,432줄, 8월 31일) · WDCalculator(5파일 175줄, 1월 20일). 저장소의 코드 · 설정 · 배포 어디서도 이 폴더를 부르지 않고 문서만 가리킵니다.

## 3. 지키는 원칙

1. **동작을 바꾸지 않습니다.** 정리만 합니다. 정리하다 버그를 보면 고치지 않고 따로 적어 보고합니다.
2. **도구가 죽었다고 해도 건마다 확인합니다.** 지우기 전에 세 가지를 모두 봅니다 — ① vulture 가 안 쓴다고 함 ② 그 이름이 저장소 글자(파이썬 · 템플릿 · JS · 설정 · 워크플로)에 다시 안 나옴 ③ 이름 글자로 부르는 길(일꾼 큐 작업 이름 · 템플릿이 부르는 함수 · 주소 이름)이 아님. 앞서 "안 쓰는 모듈 21개" 가운데 17개가 살아 있었습니다.
3. **작게 나눠 묶음마다 커밋합니다.** 일꾼 한 명에게 파일 다섯 개 안팎, 묶음 하나가 커밋 하나. 잘못되면 그 커밋 하나만 되돌립니다.
4. **시험은 바뀐 파일에 닿는 것만 돌리고, 전체 시험은 올리기 직전 한 번**(`scripts/ops/pre_push_smoke.ps1`)입니다.
5. **스테이징(`deploy`)에 묶음별로 올립니다.** 이 설계서를 승인하시면 `deploy` 에 올리는 것까지 승인하신 것으로 봅니다. 운영(`production`)은 사장님이 따로 말씀하실 때만 올립니다.
6. **이미 돌린 DB 이력(`migrations/`)은 건드리지 않습니다.**

## 4. 단계

### 1단계 — 기준 세우기 (다시 지저분해지지 않게)

- `requirements-dev.txt`(새 파일): `ruff==0.17.6` · `vulture==2.16`. 운영 이미지는 `requirements.txt` 만 깔기 때문에(`Dockerfile` 18~22줄) 운영에는 들어가지 않습니다.
- `ruff.toml`(새 파일): 안 쓰는 import · 안 쓰는 변수 · 같은 이름 두 번 정의, 이 셋만 켭니다. 시험의 fixture import 꼴(1,634곳)은 틀린 경고라 시험 폴더에서는 그 규칙을 끕니다. `Add In Program` · `docs` · `node_modules` · `backups` 는 보지 않습니다.
- `tools/harness/code_health.py`(새 파일): 죽은 후보 · 겹친 준비 함수 · 긴 함수 · 안 쓰는 import 수를 한 장에 찍는 도구. 이번에 저장소 밖에서 쓴 세는 스크립트들을 정리해 옮깁니다. 막는 장치가 아니라 **보는 도구**입니다(vulture 는 틀린 경고가 많아 막는 데 쓰지 않습니다).
- `tests/harness/test_function_length_ratchet.py` + 기준선 파일(새 파일): 지금 100줄 넘는 함수 138개를 묶어 두고, **새로** 100줄 넘는 함수가 생기면 빨개집니다. 이미 긴 함수가 줄어드는 것은 벌하지 않습니다(파일 크기 장치와 같은 방식).
- CI(`.github/workflows/ci.yml`)에 ruff 한 줄을 넣습니다. 켜는 때는 2단계에서 안 쓰는 import 를 0으로 만든 **뒤**입니다(먼저 켜면 다른 창들의 올리기가 모두 막힙니다).
- 끝났다고 보는 기준: 도구가 저장소에서 돌고, 일부러 101줄 함수를 넣으면 시험이 빨개지며, CI 가 초록입니다.

### 2단계 — 죽은 것 지우기 (가장 안전한 것부터)

1. **안 쓰는 import · 변수**(321곳): ruff 가 자동으로 지우고, 영역별로 커밋합니다(제품 → 시험 → tools · scripts). `app.py`(15곳)처럼 import 자체가 일을 하는 파일(모델 등록 · 주소 등록)은 자동으로 지우지 않고 하나씩 봅니다.
2. **아무도 안 쓰는 제품 함수 · 클래스 54개**(800줄 남짓): 3절 원칙 2의 세 가지를 확인한 뒤 지웁니다.
3. **한 달 동안 안 불린 주소**: 8절에서 정하신 대로 합니다.
4. **시험만 쓰는 제품 코드 81개**(1,679줄): 검토 일꾼이 "진짜 죽음(시험과 함께 지움) · 이름 글자로 불림(남김) · 판단 필요" 셋으로 갈라 목록을 만들고, 판단이 필요한 것은 사장님께 보여 드린 뒤 지웁니다.
5. **쉬는 스크립트 묶음 · `Add In Program/`**: 8절에서 정하신 대로 합니다. 지우는 스크립트를 가리키는 문서 줄도 같이 고칩니다.
6. 구문이 깨진 `tools/perf/build_layout_shared_bundle.py` 는 아무도 안 부르므로 지웁니다.

- 끝났다고 보는 기준: ruff 경고 0 · 확인된 죽은 후보 0 · 지운 줄 수 보고 · smoke 종료 코드 0 · 스테이징에서 주요 화면 확인.

### 3단계 — 겹친 것 합치기

1. **시험 준비 함수**: 글자까지 똑같은 177묶음(519벌 3,014줄)부터 시험 공용 자리(`tests/support/`)로 모읍니다. 조금씩 다른 것(`_login` 258파일 등)은 다른 꼴이 몇 가지인지 먼저 세고, 두세 가지로 모을 수 있을 때만 합칩니다. 억지로 하나로 만들지 않습니다.
2. **제품 쪽 겹침**: 2단계 뒤 다시 재서 목록을 만들고, 묶음마다 "무엇을 어디로 모으는지" 한 장을 보여 드린 뒤 합니다.

- 끝났다고 보는 기준: 글자까지 같은 준비 함수 묶음 177 → 0(남긴 것은 이유와 함께 목록).

### 4단계 — 긴 것 쪼개기

- 400줄 넘는 함수 11개부터 큰 순서로 합니다. **건마다 짧은 설계서를 따로 써서 승인받습니다** — 쪼개기는 지우기 · 모으기와 달리 실수가 동작을 바꿀 수 있기 때문입니다.
- 쪼개기 전에 그 함수에 닿는 시험과 화면을 잡아 두고, 쪼갠 뒤 같은지 견줍니다(화면은 Playwright 로 직접 띄워 봅니다).
- 이 설계서의 승인 범위는 **순서와 방법까지**입니다. 실제 쪼개기는 건별 승인을 받습니다.

## 5. 하지 않는 것

- 다른 언어로 옮기기, 틀(프레임워크) 바꾸기, 속도 올리기 — 이번 일이 아닙니다.
- 이름 바꾸기 · 폴더 구조 바꾸기 — 정리 범위가 끝없이 커집니다.
- `migrations/` 정리, DB 표 · 칸 지우기(안 쓰는 주소를 지워도 그 뒤의 표는 남깁니다).
- CSS · 템플릿 · JS 의 죽은 코드 — 파이썬과 시험을 끝낸 뒤 따로 잽니다(재는 방법이 다릅니다).

## 6. 일하는 방식

- 큰 작업 규칙(`docs/guides/LONG_TASK_PROMPTS.md`)대로 합니다. 이 창은 지휘만 하고, 고치기는 `fixer`, 검토는 `reviewer`, 찾기는 `Explore` 일꾼에게 맡깁니다(동시 4명까지). 일꾼의 보고는 이 창이 직접 확인한 뒤에만 믿습니다.
- 묶음이 끝날 때마다 커밋하고 원장에 적습니다. 단계가 끝나면 새 창에서 이어 갑니다.
- 순서와 크기 어림: 1단계 묶음 2개 → 2단계 묶음 8~10개 → 3단계 묶음 10~15개 → 4단계는 건별.

## 7. 위험과 막는 법

- **이름 글자로 부르는 코드를 죽은 줄 알고 지움** → 3절 원칙 2. 일꾼 큐 작업 · 템플릿 함수 · 주소 이름은 지우기 전 글자 검색.
- **제품 소스 글자를 읽는 시험 512개(14만 1천 줄)** → 지운 뒤 닿는 시험을 돌립니다. 시험이 "지운 것이 있어야 한다"고 하면 그 시험이 지키려는 뜻을 보고, 뜻이 없어졌으면 같이 지우고 뜻이 남았으면 멈춥니다.
- **줄 번호를 적어 둔 목록 파일**(줄이 밀리기만 해도 CI 가 빨개짐) → 묶음을 커밋하기 전에 목록을 다시 만듭니다.
- **다른 창과 겹침** → 워크트리에서 일하고, 다른 창이 고치는 중인 파일은 뒤로 미룹니다. 묶음이 작아 부딪혀도 다시 하기 쉽습니다.
- **운영 사고** → 스테이징에서 주요 화면을 훑은 뒤에만 운영 승격을 여쭙니다. 묶음이 커밋 하나라 되돌리기는 그 커밋 하나를 되돌리면 됩니다.

## 8. 12-06 두 번째 질문 창에서 정한 것 (글자 그대로)

### 8.1 `Add In Program` 세 프로그램

- 사장님 답: "브레인 디자이너, wd 플래너는 더이상 안 써. wd 계산기는 뭐야?"
- 풀이(Claude 가 읽은 뜻): 브레인 디자이너(`Add In Program/FOMSBrainDesigner`) · WD 플래너(`Add In Program/WDPlanner`)는 저장소에서 뺍니다. 다만 "지워라"라는 글자는 아니었으므로 지우기 직전에 한 번 더 여쭙니다. 빼도 git 기록에는 그대로 남습니다.
- WD 계산기 폴더(`Add In Program/WDCalculator`, 5파일 175줄)가 무엇인가: 견적 계산기 **본체가 아니라** 옛날에 내 컴퓨터에서 계산기를 띄우던 바로가기입니다. 실행 파일 둘(`start_wdcalculator.bat` · `start_wdcalculator_auto.bat` — 내 컴퓨터에서 FOMS 를 켜고 계산기 화면을 여는 것), 표 만드는 아홉 줄짜리 스크립트 둘(내용이 서로 같고, 같은 일을 하는 `scripts/ops/init_wdcalculator_db.py` 가 따로 있음), 설명서 하나입니다. 지금 직원들이 쓰는 견적 계산기는 FOMS 안(`foms/api/wdcalculator` · `foms/services/wdcalculator` · `static/js/wdcalculator`)에 있고 이 폴더와 상관없이 돕니다. → 뺄지 남길지는 사장님께 여쭙니다.
- 뺄 때 같이 고칠 곳: `.gitignore` · `foms/README.md` · `tests/contracts/runtime/foms_namespace_surface_tests.py` · `tests/contracts/runtime/test_ptc_physical_exactness.py` · `docs/` 안에서 이 폴더를 가리키는 줄.

### 8.2 쉬는 스크립트

- 사장님 답: "끝난 한 번짜리 작업 (추천), 옛 손 시험 · 빈 껍데기 (추천)" — 이 두 묶음만 지웁니다. '비상 운영 도구' 22개 · '점검 · 관리 도구' 12개는 고르지 않으셨으므로 그대로 둡니다.
- 지우기 전에 건마다 정말 아무도 안 부르는지 다시 확인하고, 하나라도 걸리면 지우지 않고 남긴 이유를 원장에 적습니다.
- 끝난 한 번짜리 작업(24개, 딸린 시험 포함):
  - `scripts/maintenance/`: `fix_geocode_status_inconsistency.py` · `erp_beta_placeholder_backfill.py` · `backfill_erp_stage_updated_at.py` · `backup_order_schedule_dates.py` · `restore_order_schedule_dates.py` · `diagnose_measurement_date_missing.py` · `create_naver_ingest_accounts.py` · `backfill_phase4_dates.py`(시험 딸림) · `geocode_backfill.py`(시험 딸림)
  - `scripts/migrations/`: `migrate_blueprint_field.py` · `migrate_as_orders.py` · `migrate_attachment_user.py` · `migrate_local_attachment_user.py` · `migrate_local_to_remote.py` · `migrate_wdcalculator_from_separate_db.py` · `railway_migrate_team.py` · `migrate_local_uploads_to_r2.py` · `safe_schema_migration.py`(시험 딸림)
  - `scripts/ops/`: `backfill_order_field_changes.py`(시험 딸림)
  - `tools/ops/`: `backfill_naver_link_marker.py` · `partner_premeasure_revert.py` · `backfill_happy_call_from_notes.py`(시험 딸림) · `triage_orphan_drawing_uploads.py`(시험 딸림) · `backfill_partner_order_manager.py`(시험 딸림)
- 옛 손 시험 · 빈 껍데기(18개):
  - `scripts/ops/`: `erp_order_text_parser.py` · `foms_address_converter.py` · `foms_map_generator.py` · `load_test_map.py` · `visual_erp_linux_stale.py` · `railway_reset_admin.py`
  - `tools/design/`: `migrate-tokens.py` · `token-coverage-report.py`
  - `tools/smoke/`: `tools_test_erp_attachments.py` · `tools_test_policy_templates.py` · `tools_test_structured_events.py` · `tools_test_auto_tasks.py` · `tools_test_erp_dashboard.py` · `tools_test_tasks_events_api.py`
  - `scripts/migrations/`: `test_migration.py`
  - `tools/perf/`: `browser_primary_9x10_real_chrome.py` · `build_layout_shared_bundle.py`(구문이 깨져 있음) · `merge_stress_final.py`

### 8.3 부르는 화면이 없는 주소

- 사장님 답: "확실한 다섯 개만 (추천)"
- 지우는 다섯: `/api/address_suggestions` · `/api/add_address_learning` · `/api/validate_address`(`foms/api/erp_map.py`) · `/erp/api/users/list`(`foms/api/notifications/__init__.py`) · `/admin/test-r2`(`foms/web/admin/routes.py`). 지운 뒤 아무도 안 부르게 되는 안쪽 함수도 같은 세 가지 확인을 거쳐 함께 지웁니다.
- 남기는 다섯과 이유: `/__build`(배포 확인용) · `/api/ops/backup-heartbeat`(백업 성공 알림을 받는 자리 — 0번인 것은 지울 이유가 아니라 **백업 알림이 안 오고 있다는 신호**일 수 있어 따로 확인) · `/api/upload-drafts/<id>/cancel` · `/finalize`(올리기 초안 기능과 묶여 있음) · `/api/admin/partners/<id>/price-lists/import`(11-03 에 들어온 새 기능).

### 8.4 진행 범위

- 사장님 답: "1 ~ 3단계까지" — 1단계(기준 세우기) · 2단계(죽은 것 지우기) · 3단계(겹친 것 합치기)를 진행합니다. 동작은 바꾸지 않고, 묶음마다 커밋해 스테이징(deploy)에만 올리며, 운영은 따로 말씀하실 때만 올립니다. 4단계(긴 함수 쪼개기)는 건마다 다시 여쭙니다.
