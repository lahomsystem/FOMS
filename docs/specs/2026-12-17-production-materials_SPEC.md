# 도면별 자재 입력 — 생산 태블릿 · PC (SPEC, 2026-12-17)

- 상태: **설계 — 사장님 승인 기다림**(코어 변경: 새 테이블 2개 · 새 API · 생산 화면)
- 시안(정본): `docs/plans/mockups/2026-12-17-production-materials.html` — 탭 ①~④. 아래 줄 번호는 이 파일 기준이다.
- 스위치: `FOMS_PRODUCTION_MATERIALS` (기본 꺼짐)

## 0. 사장님 지시 원문 · 질문 창 답(글자 그대로)

> 생산 테블릿 & pc
> 각 도면별로 자재 수량 입력 항목 추가
> for 제품별로 자재 소모량 체크
> ㄴ18T MDF / 모델 No · ㄴ15T PB / 모델 No · ㄴ18T PB / 모델 No · ㄴ2.7 MDF / 모델 No · ㄴ기타 / 모델 No
> 생산, 본사 담당 persona로 UI 최적화 해서 목업 만들어 브라우저로 띄워 봐

> 위 자재 말고 추가로 입력 할 수 있게

> 자재가 다양 해 옵션에서 preset으로 추가 할 수 있어야 돼

질문 창 답(2026-12-17):

| 질문 | 답 |
|---|---|
| 본사 자재 목록(④번 화면)은 누가 고칠 수 있게 할까요? | 생산 화면을 쓰는 사람 모두 |
| 1공장과 2공장이 자재 목록을 하나로 같이 쓸까요, 공장마다 따로 둘까요? | 하나로 같이 쓰기 (추천) |
| 자재가 본사 목록에 없으면 공장에서 이름을 직접 적어 넣는 것을 허락할까요? | 허락하고 본사에 모아 보이기 (추천) |
| 자재는 언제 넣게 할까요? | 아무 때나 따로 |

두 번째 질문 창 답(2026-12-17, §13 물음 2~5):

| 질문 | 답 |
|---|---|
| 도면 한 장에 같은 자재(예: 18T MDF)를 두 가지 색(모델 번호)으로 쓰는 일이 있나요? | 있다 — 다른 번호 줄 더하기 (추천) |
| "이 도면은 자재 없음" 단추를 입력 창에 더할까요? | 더한다 (추천) |
| 자재를 넣고 자재 목록을 고칠 수 있는 사람은 누구로 할까요? | 관리자 + 생산팀 (추천) |
| 자재 수량은 어떻게 받을까요? | 판재도 0.5장 단위 |

## 1. 왜 하나 · 코드에서 확인한 사실

목적은 **제품별 자재 소모량을 재는 것**이다. 공장이 도면 한 장마다 판재 몇 장을 썼는지 남기면, 본사가 제품별 평균과 평소보다 많이 쓴 주문을 볼 수 있다.

코드에서 확인한 사실(2026-12-17 deploy `f72f1dc4b`):

- 생산 홈 `/erp/production/home` = `foms/web/production/home.py:330`. 카드의 공정 칸은 태블릿 `templates/production/partials/home_date_macros.html:96`(`fph-dr__steps`), PC `templates/production/partials/home_pc_macros.html:66`(`pc_steps`).
- 도면 장 × 파트 진행은 주문 JSON 밖의 따로 테이블 `production_part_marks`(`models.py:581`)에 둔다. 까닭은 docstring(`models.py:584-588`)에 적혀 있다. 여러 사람이 동시에 누르는데 `structured_data` 를 통째로 다시 쓰면 남의 표시를 지우고, `mutation_version` 이 올라 편집 · 마법사 · 전달이 409 로 깨진다. **자재 기록도 같은 까닭으로 따로 테이블에 둔다.**
- 도면 장의 신원: `fix_ident()`(`foms/services/orders/drawing_fix.py:57`)가 `sheet:<id>` 를 먼저 쓰고, 없으면 `file:<key>` 를 쓴다. 마법사 시트 id 는 다시 보내기 · 한 장 바꾸기 · 확정을 거쳐도 그대로 남는다(`foms/services/orders/drawing_factory.py:9-10`). 직접 올린 파일은 새로 올리면 신원이 바뀐다.
- 생산 쓰기 권한은 한 곳 `can_write_production`(`foms/services/production/write_access.py`)이다. 관리자와 생산팀만 쓰고, CS · 영업 · 도면 · 시공 · 출고는 보기만 한다(2026-11-21 사장님 결정).
- 관리자가 목록을 정해 두는 선례는 협력사 명세서 "빼는 폭" 단추(`foms/services/partners/width_presets.py`, SystemSetting 한 줄)다. 누를 때 값을 기록에 **복사**해서, 단추를 고쳐도 지난 기록은 바뀌지 않는다. 이 설계도 같은 원칙(스냅샷)을 따른다.
- 화면 스위치는 `foms/services/production/screen_flags.py:22` `production_template_flags()` 에 모은다.

## 2. 무엇을 만드나(한눈에)

| 화면 | 누가 | 시안 |
|---|---|---|
| ① 자재 입력 창(태블릿 · PC 같은 창) | 생산 쓰기 권한이 있는 사람 | 탭 ① `:190-231` |
| ② 생산 홈 카드의 "자재" 칸 | 생산 화면을 보는 모든 사람 | 탭 ② `:233-282` |
| ③ 자재 소모 집계 | 본사(보기) | 탭 ③ `:284-346` — **2단계** |
| ④ 자재 목록(프리셋) 관리 | 생산 쓰기 권한이 있는 사람 | 탭 ④ `:348-384` |

## 3. 저장 꼴 — 새 테이블 2개

### 3-1. `production_materials` — 자재 목록(프리셋)

목록은 하나다(1·2공장 같이 씀, 답 2). 누구나 고치므로 줄마다 마지막에 고친 사람을 남긴다(답 1). 별도 테이블로 둔다. SystemSetting 한 줄로 두면 여러 사람이 동시에 고칠 때 줄 전체가 부딪히고, 기록에서 자재를 id 로 가리킬 수 없기 때문이다.

| 칸 | 꼴 | 뜻 |
|---|---|---|
| id | BIGINT PK | |
| name | VARCHAR(40) NOT NULL | "18T MDF". 켜진 것끼리 이름이 겹치지 않는다(대소문자 · 띄어쓰기 무시, 부분 유일 색인) |
| category | VARCHAR(16) NOT NULL | `BOARD`(판재) · `EDGE`(엣지) · `GLASS`(유리·거울) · `HARDWARE`(철물) · `ETC`(기타) |
| unit | VARCHAR(8) NOT NULL | `장` · `m` · `개` · `롤` · `통` |
| models | JSONB NOT NULL DEFAULT '[]' | 모델 번호 목록 `["LX 클린화이트 ES-W01", ...]`(최대 30개 · 각 40자) |
| pinned | BOOLEAN NOT NULL DEFAULT false | 태블릿에 늘 보이기 |
| active | BOOLEAN NOT NULL DEFAULT true | 쓰기(끄면 목록에서 숨김, 지난 기록은 그대로) |
| sort_order | INTEGER NOT NULL | 순서 |
| updated_by_user_id | FK users SET NULL | |
| updated_by_name | VARCHAR(120) | 스냅샷 |
| updated_at · created_at | TIMESTAMP | |

줄은 지우지 않는다. 끄기(active=false)만 있다.

첫 자료(마이그레이션이 넣음): 사장님 원문 다섯 가지 `18T MDF` · `15T PB` · `18T PB` · `2.7 MDF`(BOARD · 장 · pinned) · `기타`(ETC · 장 · pinned). 모델 번호는 비운 채로 넣는다 → **§13 물음 1**.

### 3-2. `production_material_uses` — 도면 장마다 넣은 자재

한 줄이 "이 주문 · 이 도면 장에서 이 자재(모델)를 몇 개 썼다"이다.

| 칸 | 꼴 | 뜻 |
|---|---|---|
| id | BIGINT PK | |
| order_id | FK orders CASCADE NOT NULL | |
| drawing_ident | VARCHAR(520) NOT NULL | `fix_ident()` 값(`sheet:<id>` 또는 `file:<key>`) |
| drawing_key | VARCHAR(500) NOT NULL | 넣을 때의 확정 도면 key 스냅샷(도면이 바뀌었는지 알아보는 데 쓴다) |
| material_id | FK production_materials SET NULL, NULL 허용 | 직접 적은 자재는 NULL |
| material_name · category · unit | 스냅샷 | 목록이 바뀌어도 기록은 그대로(§1 스냅샷 원칙) |
| model_no | VARCHAR(40) NULL | |
| qty | NUMERIC(8,1) NOT NULL, > 0 | 장은 0.5 단위(0.5 · 1 · 1.5 …), 개 · 롤 · 통은 정수, m 는 소수 첫째 자리까지 받는다(API 가 검사, 답 "판재도 0.5장 단위") |
| factory | SMALLINT NOT NULL | 넣을 때 그 도면 장의 공장(1·2) 스냅샷. 집계를 공장별로 나눌 때 쓴다 |
| created/updated_by_user_id · _name · _at | | |

색인: `(order_id, drawing_ident)`, `(material_id)`, `(updated_at)`.

도면 장에 자재를 하나도 쓰지 않을 때(운임 · 철거 같은 장)를 위한 표지 테이블 `production_material_none(order_id, drawing_ident, by_name, at)` — PK `(order_id, drawing_ident)`. 이 표지가 없으면 그런 장은 카드에서 영원히 "미입력"으로 남는다.

## 4. 입력 창(시안 ①)

- **여는 곳**: 카드의 자재 칸(시안 `:247`). 재단 · 조립과 상관없이 아무 때나 연다(답 4). 생산 쓰기 권한이 없으면 같은 창을 보기 전용으로 연다(± 단추 · 저장 단추 없음).
- **왼쪽 도면 목록**(`:200-207`): 지금 확정 도면 장 순서대로 나온다. 장마다 배지는 셋 중 하나다. "아직 안 넣음" · "넣음 · 판재 N장 + M종" · "자재 없음". 그 장의 도면이 넣은 뒤에 바뀌었으면(`drawing_key` 가 다르면) 배지 옆에 "도면 바뀜 — 다시 확인"을 붙인다.
- **오른쪽 줄**(`:210`):
  1. `pinned · active` 자재 줄을 sort_order 순서로 보여 준다.
  2. 그 장에 이미 넣은 다른 자재 줄을 보여 준다.
  3. 직접 적은 줄을 보여 준다.
  - 모델 번호는 목록 단추로 고른다. 첫 단추는 미리 골라 둔다. "+ 다른 번호"는 그 기록에만 쓰고 목록에는 넣지 않는다.
- **+ 자재 추가**(`:212-223`): 본사 목록을 종류별로 묶어 보여 준다(단위는 목록이 정함). 목록에 없으면 이름과 단위를 직접 적고, "자재 목록에도 넣기"를 고를 수 있다(답 1 · 3).
- **같은 자재 다른 모델**: 한 장에 18T MDF 를 두 색으로 쓰는 경우가 있을 수 있다. 데이터는 한 장에 같은 자재 여러 줄을 받게 두고, 화면은 줄 밑에 "+ 같은 자재 다른 번호" 작은 단추를 둔다(답 "있다 — 다른 번호 줄 더하기"). 누르면 같은 자재 줄이 하나 더 생기고 모델 번호만 다르게 고른다. 같은 장에서 자재 + 모델 번호가 같은 줄 둘은 저장 때 합친다.
- **앞 도면과 같게 · 이 도면은 자재 없음**(`:209`): 앞 장의 줄을 그대로 복사한다(저장 전까지는 화면에만 있다).
- **이 도면은 자재 없음**: 새 단추(답 "더한다"). 누르면 그 장의 줄을 비우고 `production_material_none` 표지를 남긴다. 그 장은 배지가 "자재 없음"이 되고 카드의 k 에 들어간다. 줄을 하나라도 넣어 저장하면 표지는 지운다.
- **± 단추 한 번에 오르는 양**: 장 0.5 · 개 · 롤 · 통 1 · m 0.5(직접 적으면 0.1 까지).
- **저장**(`:224-229`): 지금 장 한 장을 통째로 바꿔 저장한다(그 장의 옛 줄을 지우고 새 줄을 넣는 것을 한 트랜잭션으로). 다른 장으로 옮기거나 창을 닫을 때 저장하지 않은 것이 있으면 묻는다. 넣다 말아도 저장한 장까지 남는다.

## 5. 카드의 자재 칸(시안 ②)

- 태블릿 `fph-dr__steps` 끝, PC `pc_steps` 끝에 칸 하나를 붙인다(시안 `:247 · :262 · :277`). 다른 칸은 바꾸지 않는다.
- 상태는 세 가지다.
  - 노랑 점선: "미입력 · 도면 0/N"
  - 노랑 점선: "도면 k/N 넣음"
  - 민트: "다 넣음"이면 많이 쓴 판재 셋까지 "18T MDF 6 · 15T PB 3 · …"
  - 여기서 N = 지금 확정 도면 장 수, k = 기록이 있거나 "자재 없음" 표지가 있는 장 수.
- 빠진 장(지금 확정 도면에 없는 ident)의 기록은 k 에 세지 않고 지우지도 않는다. 이미 재단한 판재는 실제로 쓴 것이라 집계에는 넣는다(§7).
- 상태 배지 색은 무채색을 쓰지 않는다(메모 `feedback_no_achromatic_badges`).
- **읽기 성능**: 생산 홈 한 화면에 쿼리 **1번**만 더한다. 보이는 주문 id 묶음으로 `GROUP BY order_id, drawing_ident` 를 읽는다(N+1 금지, pre_push_smoke 성능 가드).

## 6. 자재 목록 관리(시안 ④)

- 주소: `/erp/production/materials`. 생산 홈 위쪽 도구 줄에 "자재 목록" 단추를 둔다(보기 전용 사용자에게도 보이고, 들어가면 보기만 된다).
- 새 자재 넣기(`:354`), 목록 표(`:368`)에서 이름 · 종류 · 단위 · 모델 번호 · 늘 보이기 · 쓰기를 고치고 ▲▼ 로 순서를 바꾼다. 줄마다 "마지막에 고친 사람"을 보여 준다.
- **공장에서 직접 적은 자재**(`:375`): `material_id IS NULL` 기록을 `lower(trim(material_name)), unit` 으로 묶어 이름 · 단위 · 횟수 · 마지막을 보여 준다. "목록에 넣기"를 누르면 자재를 만들고, **같은 이름 · 같은 단위의 옛 기록에 material_id 를 이어 준다**(이름 스냅샷은 그대로 둔다).
- 단위를 바꿔도 옛 기록의 unit 스냅샷은 그대로다. 집계는 기록의 unit 으로 나눠 센다.
- 고칠 때 부딪힘: 줄마다 `updated_at` 을 함께 보내고, 그 사이 남이 고쳤으면 409 와 함께 "다른 사람이 방금 고쳤어요. 새로 불러올게요"를 보여 준다.

## 7. 집계 화면(시안 ③) — 2단계

1단계가 운영에서 2주쯤 쌓인 뒤에 만든다. 기록이 없으면 화면이 비어서 쓸모를 잴 수 없기 때문이다.

- 2-a: 기간 · 공장 고르기, 자재별 합계와 지난 기간 비교(`:296`), 모델 번호별 사용량(`:330`), 입력률(넣은 장 / 확정 장). 기록만 있으면 만들 수 있다.
- 2-b: **제품별 1개당**(`:306`)과 **평소보다 많이 쓴 주문**(`:320`). 도면 장마다 "무슨 제품인지"를 알아야 한다. 지금 도면 장에 제품 이름이 붙어 있는지는 확인하지 못했다. 2단계를 시작할 때 따로 조사한다(마법사 시트의 제품 칸, 아니면 주문 품목 줄과 잇기). 시안의 "1m 당 합계" 칸은 무엇으로 나눌지 정하지 않았으니 2-b 설계 때 사장님께 묻는다.

## 8. 권한

- **기록 넣기 · 고치기**와 **자재 목록 고치기**는 `can_write_production`(관리자 + 생산팀)을 쓴다. 파트 계정(재단 · 조립 등)도 생산팀이라 쓸 수 있다. 자재는 공정 파트가 아니라서 `writable_parts` 규칙을 걸지 않는다.
- PC 의 "보기 전용 / 고치기" 단추(`production_screen_flags`, `edit_on` 2시간)를 그대로 따른다. PC 에서는 [고치기]를 켜야 자재도 넣는다.
- 보기: 생산 홈을 볼 수 있는 사람(`can_view_production_home`)은 자재 칸과 창을 보기 전용으로 본다.
- 문지기 정책은 새로 `PRODUCTION_MATERIALS_EDIT` 를 만들지 않고 `PRODUCTION_EDIT` 를 쓴다.
- 답 1 "생산 화면을 쓰는 사람 모두"는 **관리자 + 생산팀**으로 정했다(두 번째 질문 창 답 "관리자 + 생산팀"). CS · 영업 · 회계는 보기만 한다.

## 9. API(모두 `{'success','data','error'}`)

| 메서드 · 주소 | 하는 일 | 권한 |
|---|---|---|
| GET `/api/production/materials` | 자재 목록(끈 것 포함, `active` 표시) | 보기 |
| POST `/api/production/materials` | 자재 만들기 | 쓰기 |
| PATCH `/api/production/materials/<id>` | 고치기(`updated_at` 확인, 409) | 쓰기 |
| POST `/api/production/materials/reorder` | 순서 `[id,...]` | 쓰기 |
| GET `/api/production/materials/free-names` | 직접 적은 자재 묶음 | 보기 |
| POST `/api/production/materials/promote` | 직접 적은 이름 → 목록에 넣고 옛 기록 잇기 | 쓰기 |
| GET `/api/orders/<id>/production/materials` | 이 주문의 도면 장 목록 + 장마다 기록 · 없음 표지 · 바뀜 여부 | 보기 |
| PUT `/api/orders/<id>/production/materials/<ident>` | 한 장 통째로 저장 `{lines:[{material_id?, name?, unit?, model_no?, qty}], none: bool}` | 쓰기 |

- `<ident>` 는 URL 에 넣을 때 인코딩한다. 서버는 그 ident 가 **지금 확정 도면에 있는 장인지** 확인하고, 없으면 409 "도면이 바뀌었어요. 새로 불러올게요"를 돌려준다.
- 주문 `structured_data` 는 건드리지 않는다. 그래서 `mutation_version` 도 올라가지 않는다.
- 이벤트 기록: 저장마다 주문 이벤트 한 줄 "자재 입력 — 도면 2 · 18T MDF 5장 외 2"를 남긴다(기존 생산 이벤트 기록 방식을 따른다).

## 10. 화면 규약

- 인라인 스타일 금지, CSS 는 `static/css/contexts/production/` 에 새 파일 `materials.css`. 글자 크기는 `calc(Npx * var(--foms-fs, 1))`(메모 `project_ui_zoom_css_traps`). PC 글자 · 단추를 줄이지 않는다(PC 80% 배율).
- 태블릿 단추는 펜과 손가락 모두 고려해 높이 56px 이상(시안 `.step button` 58px).
- 생산 화면의 한/EN 전환(`flag_production_lang`)을 따른다. 화면 글은 둘 다 만든다. 자재 이름 · 모델 번호는 사람이 넣은 그대로 보여 준다.
- `fetch` 는 try/catch + `data.success` 검증, Jinja→JS 는 `data-*` + `safeJsonParse`. jQuery 금지.
- 관리 화면을 태블릿 v2 셸에서 열려면 문이 두 개다. `layout.html` 몸 class 와 `layout_head.html` CSS 를 둘 다 열어야 한다(메모 `project_mobile_shell_two_gates`).

## 11. 일꾼 나누기 · 순서

지금(12-17) 다른 창이 `models.py` · `foms/platform/blueprints.py` · `static/js/production/foms-production-home.js` · `static/css/contexts/production/home.css` · `templates/production/partials/home_*.html` 을 고치는 중이다. **그 창이 push 한 뒤에 시작하거나, `python tools/harness/session_worktree.py create` 로 따로 작업 폴더를 만든다.** 마이그레이션은 워크트리에서 alembic 이 막히니(AGENTS.md) 메인에서 돌린다.

1단계(한 PR, 스위치 꺼진 채 운영 반영 → 스테이징에서 켜고 확인 → 운영에서 켬):

| 차례 | 일 | 일꾼 |
|---|---|---|
| A | 모델 2+1 테이블 · 마이그레이션(`prodmat_00`) · 첫 자료 5줄 · PG 왕복 시험 | fixer |
| B | 서비스 `foms/services/production/materials.py`(목록 · 기록 · 집계 함수, 순수 검사 포함) + API(`foms/api/production/materials.py`) + 권한 · 시험 | fixer |
| C | 입력 창(태블릿 · PC 공통 JS `foms-production-materials.js`) + 카드 칸(두 매크로) + read model 쿼리 1번 | fixer |
| D | 관리 화면 `/erp/production/materials` | fixer (C 와 함께 해도 된다, 파일이 겹치지 않음) |
| E | 검토(권한 · 동시성 · 성능 · 시안 대조) | reviewer |

각 단계마다 시안 탭과 실제 화면을 Playwright 로 나란히 찍어 맞춰 본다(태블릿 1280×800 · PC 2131×1096 80% 배율).

2단계: §7.

## 12. 시험 · 확인

- DDL PG 왕복(`production_part_marks` 선례와 같은 시험)
- 권한: 생산팀 · 관리자 = 저장 성공, CS · 영업 · VIEWER · 협력사 = 403, PC 보기 전용(edit_on 꺼짐)은 화면에 단추 없음
- 스냅샷: 자재 이름 · 단위를 바꾸거나 끈 뒤에도 옛 기록이 그대로 읽힌다
- 도면 바뀜: 같은 sheet_id 로 다시 보내면 기록이 이어지고 "도면 바뀜 — 다시 확인"이 뜬다. 빠진 장은 k 에서 빠지고 기록은 남는다. 직접 올린 파일을 새로 올리면 새 장으로 센다
- 검사: 장은 0.5 단위가 아니면 거절(1.3 거절 · 1.5 통과), 개 · 롤 · 통 소수 거절, qty ≤ 0 거절, 이름 40자 · 모델 30개 한도, 켜진 것끼리 이름 겹침 거절
- **음성 대조군**: 스위치가 꺼져 있으면 생산 홈 HTML 이 지금과 바이트 단위로 같다. 스위치를 켜도 자재 기록이 없는 주문은 공정 칸 셋이 지금과 같고 자재 칸만 하나 더 생긴다
- 성능: 생산 홈 쿼리 수가 1만 늘어난다(쿼리 수 세기 시험)
- 동시성: 두 사람이 같은 장을 동시에 저장하면 나중 저장이 이긴다(장 단위 통째 저장이라 반쯤 섞이지 않는다). 다른 장은 서로 안 부딪힌다

## 13. 사장님께 여쭐 것

1. **모델 번호 목록**: 18T MDF · 15T PB · 18T PB · 2.7 MDF 에 지금 쓰는 모델 번호를 알려 주시면 첫 자료로 넣겠습니다. 없으면 빈 채로 시작하고, 현장에서 넣게 하겠습니다. (아직 답 없음)
2. ~ 5. 두 번째 질문 창에서 답을 받았다(§0).

## 14. 위험

- 현장이 안 넣으면 집계가 비어 쓸모가 없다. 카드 노란 칸이 빠진 것을 보여 주지만 막지는 않는다(답 4). 입력률을 2단계 화면 맨 위에 둔다.
- 누구나 목록을 고치면 이름만 다른 같은 자재가 생길 수 있다("9T 합판" · "합판 9T"). 이름 겹침 검사는 띄어쓰기 · 대소문자만 무시한다. 합치기 기능은 실제로 생기면 만든다.
- 직접 올린 도면 파일은 새로 올리면 신원이 바뀌어 기록이 옛 장에 남는다(카드 k 에서 빠짐). 기존 진행 표시와 같은 한계다.
