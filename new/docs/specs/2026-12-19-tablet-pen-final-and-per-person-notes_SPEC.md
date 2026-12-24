# 태블릿 펜: 도면팀 최종 도면 저장 · 생산팀 사람마다 기록 · 내 기록으로 수정 요청 — 설계서

- 작성일: 2026-12-19
- 상태: 초안 — §10 물음은 12-19 에 모두 정했고, 시안 ⑥ 판정 하나만 남았다(사장님 승인 뒤에 만든다)
- 등급: 코어 변경(표 변경 · API · 최종 도면 게이트에 닿음) → 설계서 → 승인 → 구현
- 계기: 작업 카드 `docs/harness/runtime/tasks/w-1219-8d79ff11/ORDER.md`(사장님 원문 · 질문 창 답 일곱 개)
- 그림(시안, 사장님이 "이대로 진행"으로 고르심):
  - `docs/design/mockups/tablet-pen-final-multi-1-drawing-handover.html` ① 도면팀 상세 화면
  - `docs/design/mockups/tablet-pen-final-multi-2-drawing-pen.html` ② 도면팀 펜 화면
  - `docs/design/mockups/tablet-pen-final-multi-3-prod-view.html` ③ 생산 · 남의 기록 보기
  - `docs/design/mockups/tablet-pen-final-multi-4-prod-mine.html` ④ 생산 · 내 기록 보기
  - `docs/design/mockups/tablet-pen-final-multi-5-prod-request.html` ⑤ 수정 요청 창
  - `docs/design/mockups/tablet-pen-final-multi-6-drawing-request-card.html` ⑥ 도면팀이 받는 공장 수정 요청 카드(12-19 더함 — 사장님 판정 기다림)
  - 여섯 장을 한 화면에서 탭으로 견주는 곳: `docs/design/mockups/tablet-pen-final-multi-compare.html`
- 기준 코드: `deploy` 58e2c9931, 마이그레이션 머리 `instpay_02`
- 앞 설계서: `docs/specs/2026-11-28-production-pen-record_SPEC.md`(생산 펜 기록 — 이 설계서는 그 위에 얹는다)
- 함께 보는 설계서: `docs/specs/2026-07-27-drawing-tablet-review-station-design.md`(지금 도면 태블릿 화면을 만든 근거 — §12 가 도면 작업실에서 그것을 PC 화면으로 되돌린다)
- 이름은 모두 지어낸 것이다: 생산 박반장 · 김재단 · 최조립, 도면팀 김도면, 고객 정하늘.

---

## 0. 사장님 답

| 물음 | 고르신 답 | 이 설계서에서 뜻하는 것 |
|---|---|---|
| 최종 도면을 정하는 방법 | 펜 저장 + 파일 올리기 둘 다 | 지금 [최종 도면 올리기]는 그대로 두고, 그 옆에 [펜으로 확인하고 저장]을 더한다. 펜으로 저장한 장도 "최종 도면을 올린 장"으로 센다(§4). |
| 여러 사람 기록 | 사람마다 한 장, 이름으로 골라 보기 | 표의 유일 제약을 (주문, 도면, 사람)으로 바꾼다(§3). 머리 줄에 [원본 · 박반장 · 김재단 …] 이름 단추(§6-2). |
| 수정 요청 단추 자리 | 두 군데 다 | 위쪽 머리 줄 [도면팀에 수정 요청](내 펜 기록을 붙임) + 아래 줄 [도면 수정 요청](지금 그대로). |
| 시안 먼저 | 시안 먼저 보고 만들기 | 시안 다섯 장을 그대로 만든다(§8). |
| 시안 다섯 장 | 이대로 진행 | §6 의 화면 글과 단추는 시안 글자 그대로다. |
| 펜 화면 제목 | '최종 확인'으로 줄이기 | 제목 글은 `최종 확인` 하나(시안 ② 26줄). |
| 수정 요청 단추 두 개 | 둘 다 그대로 | 내 기록을 골랐을 때만 위쪽 단추가 나오고, 아래쪽 단추는 늘 지금처럼. |

더해진 지시(같은 날): "+ 테블릿 도면 화면을 PC 와 맞춰"

| 물음 | 고르신 답 | 이 설계서에서 뜻하는 것 |
|---|---|---|
| 어느 화면 | 도면팀 태블릿 화면 | 도면 작업실 목록 · 상세를 태블릿에서 열 때(§12). |
| 맞출 것 | 도면 보이는 크기 · 배치, 단추 · 메뉴, 도면팀 pc화면 그대로 + 최종도면 테블릿으로 올리게 | 태블릿에서만 바뀌던 것(갤러리 · 옆 시트 · 상세 보정 · 왼쪽 메뉴 레일 · 터치 크기 보정)을 도면 작업실에서 끄고 PC 화면을 그대로 보인다. 그 위에서 [펜으로 확인하고 저장]을 쓴다(§12). |

§10 물음에 고르신 답(같은 날):

| 물음 | 고르신 답 | 이 설계서에서 뜻하는 것 |
|---|---|---|
| PC 화면을 누구에게 | 도면팀에게만 (추천) | §12-3 — 도면팀 계정만 PC 화면. 영업이 태블릿에서 쓰는 사진 카드 목록 · 옆 창 · 확정 단추는 그대로 둔다. |
| 그리기 화면(마법사) | 이번엔 그대로 (추천) | 마법사는 손대지 않는다(§12-1). |
| 한 장도 저장 안 했을 때 안내 글 | "컨펌받은 도면 3장을 최종 도면으로 저장해 주세요 · 다 저장하면 [생산으로 넘기기]가 켜져요" (장 수는 실제 수) | §6-1. |
| 도면팀이 받는 요청 카드의 펜 그림 | 시안 한 장 더 보고 정하기 (추천) | 시안 ⑥ 을 만들었다(§6-6). 사장님이 보신 뒤 정한다 — §10 에 하나 남김. |

총괄이 정해 사장님께 이미 알린 것:

- 생산 쓰기 권한은 지금 있는 계정 칸 '펜 기록 쓰기'를 그대로 쓴다.
- 도면팀 펜 저장은 [최종 도면 올리기]를 쓸 수 있는 사람이면 누구나 할 수 있다.
- 지금 있는 기록(한 도면에 한 장)은 마지막에 저장한 사람의 기록으로 옮긴다.
- 도면팀 최종 도면 = 원본 위에 펜을 합친 그림. 원래 도면은 이력에 남는다.
- 이름 단추는 원본이 맨 앞이고, 기록이 없는 사람은 단추가 안 나온다. 내 기록이 없으면 단추 글은 [내 기록 쓰기]다. 위쪽 수정 요청 단추는 내 기록을 골랐을 때만 나온다.

## 0-1. 지시 글과 코드가 다른 곳(찾은 대로 적는다)

| 지시 · 가정 | 코드에서 본 것 | 이 설계서의 처리 |
|---|---|---|
| 수정 요청 알림은 "도면팀 + 관리자" | `foms/api/production/drawing_request.py` 155-156줄 · 237줄: `fan_out_new_notification(..., skip_admins=True)`, 주석 "관리자는 2026-12-14 부터 받지 않음" | 지금처럼 **도면팀만** 받는다(§10-1 정함). |
| 권한 칸 이름 `account_pen_write` | 그것은 함수 이름이다(`foms/services/production/part_constants.py` 304-314). 실제 계정 칸은 `users.production_pen_write`(models.py 2100) · `production_pen_first`(2101) | 칸 이름은 그대로 쓰고 새 칸을 만들지 않는다. |
| 펜을 쓰는 사람은 수정 요청도 보낸다 | 수정 요청은 `can_request_people`(`foms/services/orders/drawing_fix_requests.py` 96) = 관리자 · 반장(VIEW_SUB) · 파트 계정(VIEW_PART)만. 파트도 반장도 아닌 생산 사람은 읽기 전용이다 | 펜 쓰기 칸을 켠 사람이라도 요청 권한이 없으면 [도면팀에 수정 요청]이 안 나온다(§10-2 정함 — 넓히지 않는다). |
| 생산 펜 그림을 수정 요청 사진으로 붙인다 | 요청 사진은 `normalize_revision_files` → `is_revision_reference_key` 를 지나야 하고, 이 검사는 `orders/<id>/drawing_gateway/` 로 시작하는 key 만 받는다. 생산 펜 그림은 `orders/<id>/production/` 에 있다 | 서버가 그 순간의 그림을 `orders/<id>/drawing_gateway/revisions` 로 **복사**해 붙인다(§5-3). 저장소에 copy 함수는 없어서 `read_file_bytes` → `upload_file` 로 한다. |
| 도면팀 합친 그림을 생산 기록처럼 `production/` 에 둔다 | 최종 도면 전달(`materialize_transfer_attachments`, `foms/services/orders/drawing_transfer.py` 267-321)은 `orders/<id>/drawing_wizard/` · `drawing_gateway/` · `drawing/` 만 받는다 | 도면팀 합친 그림은 `orders/<id>/drawing/` 에 둔다(§4-2). |
| 도면팀 펜 저장 = 최종 도면 | 최종 도면 게이트(`foms/services/orders/final_drawing_gate.py`)는 "지금 도면 key 가 모두 `final_upload: True` 인 TRANSFER 이력 줄의 `files[].key` 안에 있나"로만 본다 | 펜 저장은 지금 있는 최종 업로드 길 `perform_drawing_transfer`(`foms/api/drawing/erp_orders_drawing.py` 260)를 그대로 불러 그 이력 줄을 만든다. 게이트 · 확인 창 · 영업 진행 칸은 손대지 않는다. |
| 도면팀 펜 저장 권한 = 최종 도면 올리기 권한 | `can_transfer_drawing`(`foms/services/orders/erp_policy_permissions.py` 127) = 관리자 또는 **그 주문의 지정 도면 담당**만. 도면팀 소속이라고 다 되는 게 아니다 | 같은 함수를 쓴다. 담당이 아닌 도면팀 사람에게는 [펜으로 확인하고 저장]이 꺼져 보인다(지금 올리기 단추와 같다). |

## 1. 한눈에

1. **도면팀**: 고객컨펌을 받은 뒤 상세 화면의 기다림 칸에 [펜으로 확인하고 저장]이 생긴다. 누르면 태블릿 펜 화면(생산 펜과 같은 도구)이 열리고, 확인하며 표시한 뒤 [최종 도면으로 저장]을 누르면 그 장이 "원본 + 펜"을 합친 그림으로 바뀌어 최종 도면이 된다. 다 저장하면 [생산으로 넘기기]가 켜진다.
2. **생산팀**: 한 도면에 사람마다 기록 한 장. 머리 줄의 이름 단추로 [원본 · 박반장 · 김재단 · 최조립] 중에서 골라 본다. 내 기록만 고칠 수 있다.
3. **수정 요청**: 내 기록을 고른 상태면 머리 줄에 [도면팀에 수정 요청]이 나온다. 누르면 지금의 수정 요청 창이 열리고, 사유 아래에 "내 펜 기록이 붙어요" 줄이 보인다. 보내면 도면팀이 받는 요청에 내 펜 그림이 함께 붙는다.
4. **도면팀 태블릿 = PC 화면**: 도면팀이 도면 작업실을 태블릿(가로)으로 열어도 PC 와 같은 목록 · 상세 · 단추 · 메뉴가 나온다. 영업 등 다른 사람의 태블릿 화면은 그대로다. 펜 화면은 그 PC 상세 화면 위에 뜨는 창이다(§12).

## 2. 지금 상태(실측, 파일:줄)

- 표 `production_drawing_notes`: `migrations/versions/prodpen_01_pen_record.py`, 모델 `models.py` 750-791 `ProductionDrawingNote`. 유일 제약 `uq_production_drawing_notes_order_key (order_id, drawing_key)` — 한 도면에 한 줄뿐이라 두 사람이 저장하면 뒤 사람이 앞 사람 것을 덮는다(버전 견줌으로 409 를 내고 "○○님이 먼저 저장했어요"를 보인다).
- 생산 API `foms/api/production/drawing_notes.py`(199줄): GET · PUT · DELETE `/api/production/drawing-notes`. PUT 은 multipart `payload` + `ink`(펜만 그린 투명 PNG).
- 저장 서비스 `foms/services/production/drawing_note_write.py`(441줄): `_note_row(db, order_id, key)`(key 로만 찾음) · `_compare` · `winner_message` · `save_note` · `delete_note` · `read_note` · `compose_note_png`. 합친 그림은 `orders/<id>/production/drawing{n}_production.png`, 첨부는 `category='production'` · `도면{n}_생산기록.png`. 다시 저장하면 앞 그림을 `_retire_picture` 로 지운 표시하고 유예 뒤 STORAGE_DELETE.
- 읽기 `foms/services/production/drawing_notes_read.py`(196줄): `fetch_note_heads` 는 `order_id IN (…)` 한 번(objects 안 읽음), `note_fields` 는 key 가 같은 **첫 줄 하나만** 고른다.
- 스위치 `FOMS_PRODUCTION_PEN_RECORD`, 읽는 곳 `foms/services/production/pen_record.py` `enabled()` 하나.
- 수정 요청 `foms/api/production/drawing_request.py`(310줄) `POST /api/orders/<id>/production/drawing-request` `{targets, note, photos?}` + Idempotency-Key. 사진은 3장까지(`drawing_fix_requests.py` 55 `MAX_PHOTOS`).
- 도면팀 기다림 칸 `templates/drawing/partials/workbench_detail_body.html` 1041-1070. 화면 값은 `foms/services/orders/drawing_handover_view.py` `build_handover_view` 가 만든다(`total` · `uploaded` · `missing` · `ready` 가 이미 있다).
- 생산 보기 마크업 `templates/production/partials/home_parts_overlays.html`: 요청 창 40-64, 보기 머리 줄 73-83(이름 단추 자리는 81줄 `[생산 기록 | 원본]`), 쓰는 줄 85-98, 아래 줄 115-128.

## 3. 표 변경 — 사람마다 한 줄

### 3-1. 마이그레이션 `prodpen_02_per_person`(down = `instpay_02`, 만들 때 `alembic heads` 로 다시 확인)

- `production_drawing_notes` 에 칸 둘:
  - `owner_user_id` — FK `users.id`, 처음엔 NULL 허용으로 더한다.
  - `owner_name` String(120) — 이름 단추에 쓸 이름(저장 때마다 지금 이름으로 고쳐 쓴다).
- 옛 줄 채우기: `owner_user_id = COALESCE(updated_by_user_id, created_by_user_id)`, `owner_name = updated_by_name`. 둘 다 비어 있는 줄(있으면 안 되지만)은 지운 표시 없이 **그대로 지운다** — 주인 없는 기록은 이름 단추에 올릴 수 없다. 지운 수는 마이그레이션 로그에 남긴다.
- 그 뒤 `owner_user_id` 를 NOT NULL 로 바꾼다.
- 유일 제약: `uq_production_drawing_notes_order_key` 를 지우고 `uq_production_drawing_notes_order_key_owner (order_id, drawing_key, owner_user_id)` 를 만든다. 앞머리가 `order_id` 라 판의 `order_id IN (…)` 읽기 색인을 그대로 겸한다(새 색인 0).
- FK 의 지움 규칙은 따로 주지 않는다(NO ACTION). 사용자를 정말로 지우는 길은 "가입 거절"(`foms/web/auth/routes.py` 1402, 승인 대기 사용자만) 하나이고, 승인 대기 사용자는 펜 기록을 쓸 수 없다. 퇴사자는 비활성으로 남으니 기록도 이름도 남는다.
- 앞 마이그레이션처럼 `models` 를 import 하지 않는다(표 · 칸 · 제약 이름은 글자로).

### 3-2. 되돌리기(downgrade)

1. 같은 (order_id, drawing_key)에 줄이 여럿이면 `updated_at` 이 가장 늦은 줄만 남기고 나머지 줄을 지운다. 그 줄들의 첨부(`attachment_id`)는 `deleted_at` 을 채워 지운 표시만 한다(저장소 파일은 두고, 뒷정리는 손으로).
2. 새 제약을 지우고 옛 제약을 되살린 뒤, 칸 둘을 지운다.
- **위험**: 되돌리면 사람마다 쓴 기록 가운데 마지막 한 장만 남는다. 되돌리기는 사고 때만 쓰고, 화면은 스위치(§7)로 먼저 끈다.

### 3-3. 모델

`ProductionDrawingNote` 에 `owner_user_id` · `owner_name` 을 더하고 `__table_args__` 의 제약 이름 · 칸을 바꾼다. models.py 는 넓게 닿는 파일이라 smoke 가 전체로 돈다 — 이 단계는 한 번에 끝낸다.

## 4. 도면팀 — 펜으로 확인하고 최종 도면으로 저장

### 4-1. 언제 보이나

`build_handover_view` 가 `show=True`(고객컨펌 단계 · 도면 상태 CONFIRMED · 협력사 아님)이고 `ready=False` 일 때 기다림 칸에 [펜으로 확인하고 저장]이 나온다. 켜짐 조건은 지금 [최종 도면 올리기]와 같다(`can_transfer and can_open_transfer`). 아니면 꺼진 단추로 그린다. 새 스위치(§7)가 꺼져 있으면 단추 자체가 없다(마크업 0).

준비됨 칸(`ready=True`, "생산 넘김 준비됨")에는 펜 단추를 두지 않는다 — 시안 ①은 기다림 칸만 바꿨다. 이미 다 저장한 뒤 한 장을 다시 손보려면 지금처럼 [최종 도면 다시 보기]에서 하거나 전달 취소 뒤 다시 한다(§10-6 정함).

### 4-2. 저장하면 서버가 하는 일 — 새 API

`PUT /api/orders/<order_id>/final-pen`(도면 Blueprint, `url_prefix='/api/orders'` 에 붙인다). 몸은 생산 펜 저장과 같은 꼴의 multipart:

- `payload`(JSON): `{key: 지금 도면 key, seen_key: 연 순간의 key}`
- `ink`: 펜 기록만 그린 투명 PNG(생산과 같은 `FomsPenInk` 가 뽑는다)

순서(한 tx):

1. 권한: 로그인 + `can_transfer_drawing(user, order)`. 아니면 403 `PEN_FORBIDDEN`.
2. `lock_order_row` 로 주문을 잠근다. `build_handover_view` 와 같은 조건(고객컨펌 · CONFIRMED · 협력사 아님)이 아니면 409 `NOT_FINAL_STEP`.
3. `key` 가 지금 도면(`resolve_final_drawing_files`) 안에 있고 그림 도면(`is_part_thumb_image`)인지 본다. 아니면 409 `DRAWING_NOT_CURRENT`(PDF 장은 400 `NOT_AN_IMAGE`).
4. `compose_note_png(원본 바이트, ink)` 로 합친다(생산과 같은 함수 — 원본을 흰 바탕에 얹고 펜을 겹친다). 한도도 같다(ink 10MB · 한 변 4096 · 원본 4천만 화소).
5. 합친 그림을 `orders/<id>/drawing/` 에 `drawing{n}_final_pen.png` 로 올린다.
6. `perform_drawing_transfer(db, order, order_id, user, user_id, note='펜으로 최종 확인', mode='', files=[{key: 새 key, filename: '도면{n}_최종.png', replace_of: 옛 key, sheet_id: 옛 sheet_id}])` 를 부른다. 이 함수가 `is_final_upload` 를 판정해 TRANSFER 이력 줄에 `final_upload: True` 와 `previous_current_files`(원래 도면)를 남긴다 → 게이트가 그 장을 "올린 장"으로 센다.
   - 함수가 성공이 아니면 5번에서 올린 파일을 지우고 그 응답을 그대로 돌려준다.
7. 응답 `{success, data: {handover: {total, uploaded, missing, ready}, current_key}, error}`.

정한 것:

- **펜 원본(선 목록)은 저장하지 않는다.** 다시 열면 합친 그림 위에 새로 쓴다. 최종 도면은 그림 한 장이면 되고, 생산 기록처럼 고쳐 쓸 일이 없다.
- `sheet_id` 는 이어받는다. 생산 카드와 장 번호가 sheet_id 로 이어지기 때문이다. 대신 마법사에서 그 장을 다시 보내면 마법사 원본(펜 자국 없음)으로 바뀐다 — 새 판이 나간 것이니 맞는 동작이다.
- 되돌리기는 지금 있는 전달 취소 길(`erp_orders_drawing.py` 821 `final_cancel`)을 그대로 쓴다.
- 알림은 지금 최종 업로드와 같다(영업 · 고객에게 안 보낸다, 527줄).
- 이 API 는 `erp_orders_drawing.py`(1,179줄)에 넣지 않고 새 파일 `foms/api/drawing/final_pen.py` + 서비스 `foms/services/orders/final_pen_save.py` 로 둔다(500줄 래칫).

### 4-3. 어디에 띄우나

도면팀 상세 화면(작업실 `workbench_detail_body.html`)에 새 조각 `templates/drawing/partials/workbench_final_pen.html` 을 include 한다. 시안 ② 9줄 주석대로 `.foms-prod-page` 겉틀 안에 `pp-view pp-view--pen is-pen-edit` 를 두어 `parts.css` · `pen-record.css` 색 값을 그대로 받는다. CSS 두 장은 [펜으로 확인하고 저장]을 처음 누를 때 받는다(첫 화면 값 0).

JS 는 생산 펜 엔진을 다시 쓴다: `pen-live` → `pen-ink` → `pen-erase` → `pen-touch` → `pen-mag-fwd` → `pen-mag` → `pen-native`. 생산 `foms-production-pen.js` 는 저장 주소(`/api/production/drawing-notes`)와 생산 카드 고치기가 박혀 있어 쓰지 않고, 새 얇은 제어 파일 `static/js/drawing/foms-drawing-final-pen.js` 를 만든다. 이 파일은 `window.FomsPen` 과 같은 꼴(`editing()` · `inking()`)을 내놓아야 한다 — `pen-touch.js` 43줄이 그것을 본다. 돋보기는 `window.FomsPartsZoom` 을 찾는다(`pen-mag.js` 99줄) — 없으면 건너뛰는지 1단계 일꾼이 먼저 확인한다.

## 5. 생산팀

### 5-1. API 바뀌는 것

- `GET /api/production/drawing-notes?order_id&key[&owner]`: `owner` 가 없으면 나, 있으면 그 사람 기록(선 목록 포함). 읽기 권한은 지금과 같다(`can_view_production_home` + 주문 읽기 범위). 쓸 때 다시 읽는 용도라 판에서는 부르지 않는다.
- `PUT` · `DELETE`: 늘 **내 줄만** 다룬다(`owner_user_id = 나`). 몸에 owner 를 받지 않는다 — 남의 기록은 고칠 길이 아예 없다.
- `_note_row(db, order_id, key)` → `_note_row(db, order_id, key, owner_id)`. `_compare` · `winner_message` 도 내 줄끼리만 견준다. 이제 남이 저장해도 내 저장이 409 로 막히지 않는다. 같은 사람이 두 태블릿에서 동시에 저장할 때만 409 `NOTE_CHANGED`.
- 저장 이벤트 `PRODUCTION_DRAWING_NOTE_SAVED` 에 `owner_user_id` 를 더한다.
- 첨부 이름: `도면{n}_생산기록_{이름}.png`(주문 상세 첨부 목록에서 누구 것인지 보이게).

### 5-2. 판 · 카드 재료(성능)

- `fetch_note_heads` 는 그대로 쿼리 한 번이다. 고르는 칸에 `owner_user_id` · `owner_name` 만 더한다. 장마다 여러 머리가 와도 쿼리 수는 늘지 않는다(N+1 0).
- `note_fields` 는 첫 줄 하나 대신 목록을 만든다. 카드 `data-*` 재료:
  `notes: [{owner_id, by, at, version, view_url}]` — `at` 이 늦은 순.
- 처음 열 때 보이는 쪽(`attach_sheet_notes` · 카드 작은 그림):
  - `production_pen_first` 가 켜진 사람 → **내 기록, 없으면 가장 최근 기록**.
  - 꺼진 사람 → 원본(지금과 같다).
  - 이 규칙은 §10-3 에서 정했다.
- `tests/domains/test_production_home_query_count.py` 의 쿼리 수 한도는 그대로 지켜야 한다.

### 5-3. 수정 요청에 내 펜 기록 붙이기

- `POST /api/orders/<id>/production/drawing-request` 몸에 `pen_note: {note_id}` 를 더한다(없으면 지금과 한 글자도 같다).
- 서버 검사(`_parse` 뒤, 쓰기 tx 안):
  1. 그 줄의 `owner_user_id` 가 나인가. 아니면 403 `PEN_FORBIDDEN`.
  2. 그 줄의 `drawing_key` 가 고른 targets 안에 있는가. 아니면 400 `BAD_REQUEST`.
  3. 합친 그림이 살아 있는가(첨부 `deleted_at` 없음). 아니면 409 `NOTE_CHANGED`("기록이 바뀌었어요. 다시 열어 주세요.").
- 그 순간의 합친 그림을 `read_file_bytes` 로 읽어 `upload_file` 로 `orders/<id>/drawing_gateway/revisions` 에 **복사**한다. 까닭: 다시 저장하면 앞 그림이 `_retire_picture` 로 지워지기 때문에, 요청에는 보낸 그 순간의 그림이 얼어 있어야 한다.
- 요청 줄에는 사진과 따로 `pen: {key, filename, by, at, drawing_no}` 로 싣는다. 사진 3장 한도와 따로 센다(시안 ⑤ — 펜 줄 아래 사진 칸 글이 여전히 "3장까지").
- 도면팀이 보는 요청 카드(`templates/drawing/partials/workbench_fix_requests.html` · `photo_rows`)는 펜 그림을 사진 줄 맨 앞에 "펜 기록" 딱지와 함께 보인다. 모양은 시안 ⑥(§6-6) 그대로(사장님 12-19 "이대로 (추천)").
- 같은 Idempotency-Key 로 다시 오면 복사를 또 하지 않는다(지금 REV-00 묶음 안에서 처리).
- 알림은 지금 그대로(도면팀만, §0-1).

## 6. 화면 — 시안 그대로

### 6-1. 도면팀 기다림 칸 — 시안 ① 43-54줄

| 자리 | 지금(`workbench_detail_body.html`) | 바뀐 뒤(시안 ①) |
|---|---|---|
| 안내 글 | "컨펌받은 도면 {{ hv.total }}장 · 최종 도면을 다 올리면 [생산으로 넘기기]가 켜져요" | 48줄 "컨펌받은 도면 3장 중 2장을 최종 도면으로 저장했어요 · 다 저장하면 [생산으로 넘기기]가 켜져요"(3=`hv.total`, 2=`hv.uploaded`). 한 장도 저장하지 않았을 때(`hv.uploaded == 0`)는 사장님 글 그대로 "컨펌받은 도면 3장을 최종 도면으로 저장해 주세요 · 다 저장하면 [생산으로 넘기기]가 켜져요"(3=`hv.total`). |
| 단추 | [최종 도면 올리기] · [생산으로 넘기기](꺼짐) | 50줄 [펜으로 확인하고 저장](`dw-fh-btn dw-fh-btn--lg dw-fh-btn--pen`, `data-handover-pen`) → 51줄 [최종 도면 올리기] → 52줄 [생산으로 넘기기](꺼짐) |
| CSS | — | 시안 24-26줄 `.dw-fh-btn--pen`(흰 바탕 · 보라 `#7c3aed` 2px 테두리 · 글 `#6d28d9`, 누름 · 초점 `#f5f3ff`)을 `static/css/contexts/drawing/workbench-final-handover.css`(374줄)에 옮긴다. 색은 그 파일의 토큰 꼴을 따른다. |

스위치가 꺼져 있으면 안내 글 · 단추가 지금과 한 글자도 같아야 한다(시험으로 못 박는다).

### 6-2. 도면팀 펜 화면 — 시안 ② 22-41줄

머리 줄 한 줄(왼쪽부터): [취소] · `최종 확인`(26줄) · [도면 1 · 도면 2 · 도면 3](27줄, 최종 저장한 장은 보라 점 `pp-pdot` + aria-label "도면 N · 최종 저장함" — `pp-pdot` 은 `pen-record.css` 72줄에 이미 있다) · 도구 다섯 [펜 · 형광펜 · 텍스트 · 화살표 · 지우개] · [돋보기](30줄) · 되돌리기 · 다시 하기 · 색 셋 · 굵기 밀대(1~9, 0.5칸) · [100%] · [최종 도면으로 저장](37줄, `pp-pb pp-pb--pri`).

- 도면 조각 단추로 장을 옮길 때 쓴 것이 있으면 생산과 같은 "쓴 것을 버릴까요?" 묻는 줄(`home_parts_overlays.html` 99-105)을 쓴다.
- 지우개를 고르면 굵기 밀대 자리에 [작게 · 보통 · 크게](0438c4678 과 같다).
- 저장이 끝나면 그 장 단추에 보라 점이 붙고, 아직 안 한 다음 장으로 넘어간다. 다 했으면 창을 닫고 기다림 칸이 준비됨 칸으로 바뀐다(화면을 다시 그린다).

### 6-3. 생산 보기 머리 줄 — 시안 ③ 22-34줄 · ④ 22-34줄

`home_parts_overlays.html` 81줄 `[생산 기록 | 원본]` 두 칸짜리를 이름 단추로 바꾼다:

- `<span class="pp-seg" role="group" aria-label="누구 기록" data-pp-pshow>` 안에 [원본] + 기록 있는 사람마다 [이름](시안 ③ 32줄). 단추는 `data-pp-show="orig"` 또는 `data-pp-show="<owner_id>"`(시안의 `pbj` 같은 글은 꾸민 값이다).
- 이름 순서: 원본 맨 앞, 그다음 늦게 저장한 사람부터(§10-3 정함).
- 처음 열 때 고른 단추: 계정 칸 '기록 먼저 보기'(`production_pen_first`)를 켠 사람은 내 기록, 내 기록이 없으면 가장 늦게 저장한 기록. 끈 사람은 지금처럼 원본(§10-3 정함).
- `pp-pmeta`(시안 ③ 31줄)는 고른 기록의 "이름 월/일 시:분". 원본을 고르면 숨긴다.
- 오른쪽 단추:
  - 남의 기록 또는 원본을 골랐을 때: 내 기록이 있으면 [내 기록 고치기], 없으면 [내 기록 쓰기](`pp-pb--pri`, 시안 ③ 33줄).
  - 내 기록을 골랐을 때: [도면팀에 수정 요청](`pp-pb`, `data-pp-note-req`) + [내 기록 고치기](시안 ④ 32줄). 요청 권한(`part_board.can_request`)이 없는 사람에게는 [도면팀에 수정 요청]을 그리지 않는다.
- [내 기록 고치기]를 누르면 **내 기록**이 열린다(지금 보고 있는 남의 기록 위에 쓰는 것이 아니다). 내 기록이 화면에 보이도록 고르기도 함께 바꾼다.
- 아래 줄(시안 35-45줄)은 지금 그대로다. [도면 수정 요청]은 지금처럼 사진과 사유만 보낸다.

### 6-4. 수정 요청 창 — 시안 ⑤ 62-80줄

`home_parts_overlays.html` 49-50줄(사유)과 51줄(사진 칸) 사이에 한 칸을 더한다:

```
<div class="pp-rq__pen" data-pp-rq-pen hidden>
  <span class="pp-rq__label">내 펜 기록이 붙어요</span>
  <span class="pp-rq__thumb"><img alt=""></span>
  <span class="pp-rq__pen-cap">도면 2 · 김재단 12/19 14:20</span>
</div>
```

- 위쪽 [도면팀에 수정 요청]으로 열었고, 고른 도면에 내 기록이 있을 때만 보인다. 다른 도면을 고르면 그 도면의 내 기록으로 바뀌고, 내 기록이 없는 도면이면 숨는다.
- 아래쪽 [도면 수정 요청]으로 열면 이 줄은 늘 숨는다(사장님 답 "둘 다 그대로").
- CSS 는 시안 ⑤ 25-28줄(`.pp-rq__pen{display:flex; gap:12px}` · `.pp-rq__thumb{width:auto}` · `.pp-rq__pen-cap` 15px 700 `var(--fph-text2)`)을 옮긴다. 글자 크기는 `calc(15px * var(--foms-fs, 1))` 로 쓴다.

### 6-5. 거절 코드와 화면 글

| 코드 | HTTP | 화면 글 |
|---|---|---|
| PEN_FORBIDDEN | 403 | 쓸 수 있는 권한이 없어요. |
| NOTE_CHANGED | 409 | 다른 곳에서 먼저 저장했어요. 다시 열어 주세요. |
| DRAWING_NOT_CURRENT | 409 | 도면이 바뀌었어요. 다시 열어 주세요. |
| NOT_FINAL_STEP(새것) | 409 | 지금은 최종 도면을 저장하는 단계가 아니에요. |
| NOT_AN_IMAGE | 400 | 그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요. |
| NOTE_TOO_LARGE | 413 | 기록이 너무 커요. 조금 줄여서 다시 저장해 주세요. |
| BAD_REQUEST | 400 | 보낸 값이 맞지 않아요. 다시 해 주세요. |
| SAVE_FAILED | 500 | 저장하지 못했어요. 잠시 뒤 다시 해 주세요. |

지금 생산 쪽 글이 이미 있으면 그 글을 그대로 쓴다(새로 쓰는 것은 NOT_FINAL_STEP 와 NOT_AN_IMAGE 의 도면팀 글뿐).

### 6-6. 도면팀이 받는 요청 카드 — 시안 ⑥ 111-168줄(사장님 판정 기다림)

`templates/drawing/partials/workbench_fix_requests.html` 27줄 `render_gateway_file_gallery(r.photos, ...)` 자리에서, 요청에 `pen` 이 있으면 사진 줄 맨 앞에 한 칸을 더한다. 칸 모양은 지금 사진 칸(`workbench_detail_body.html` 72-100줄 `drawing-gateway-thumb-wrap`)과 같고, 다른 것은 셋뿐이다.

- 왼쪽 위 딱지 "펜 기록"(시안 121줄) — 지금 '수정완료' 딱지(74-75줄)와 같은 자리 · 크기, 바탕은 펜 보라 `#7c3aed`(시안 ① ② 와 같은 색).
- 칸 테두리 2px 보라(시안 89줄), 아래 이름 "펜 기록 · 김재단"(시안 135줄, 글 `#6d28d9` 굵게).
- 누르면 지금 사진과 같이 크게 보기(`openDrawingGatewayImageViewer`, 같은 group_key 의 0번).

CSS 는 시안 88-90줄을 `static/css/contexts/drawing/workbench-fix.css` 의 `.dfr-*` 옆에 옮긴다(인라인 스타일 금지 — 지금 '수정완료' 딱지의 인라인 값도 건드리지 않는다). 펜 기록 없이 온 요청(시안 170줄 아래)은 지금과 한 글자도 같다. 사장님이 ⑥ 을 보고 고치라고 하시면 이 절을 고친 뒤에 만든다.

## 7. 스위치 · 권한

| 무엇 | 스위치 | 기본 | 꺼지면 |
|---|---|---|---|
| 생산 사람마다 기록 + 이름 단추 + 내 기록으로 요청 | 지금 `FOMS_PRODUCTION_PEN_RECORD` 그대로 | 지금 값 | 지금처럼 펜 기록 화면 전체가 없다 |
| 도면팀 펜으로 최종 저장 | 새 `FOMS_DRAWING_FINAL_PEN`(읽는 곳 `foms/services/orders/final_pen_save.enabled()` 하나) | 꺼짐 | 기다림 칸에 펜 단추 0, API 404 |
| 도면팀 태블릿 = PC 화면(§12) | 새 `FOMS_DRAWING_TABLET_PC`(web 만) | 꺼짐 | 표식 `dw-pc-same` 이 안 붙어 지금 태블릿 화면(갤러리 · 옆 시트 · 레일) 그대로. 켜져도 도면팀 계정에만 붙는다(§12-3) |

- 사람마다 기록은 표가 바뀌는 일이라 옛 동작(한 장 덮어쓰기)으로 돌아갈 스위치를 두지 않는다. 화면만 끄려면 지금 스위치를 끈다.
- 권한 정리:
  - 생산 쓰기 = `pen_record.can_write(user)`(스위치 + `can_write_production` + 계정 칸 `production_pen_write`) — 그대로.
  - 생산 보기(남의 기록 포함) = 지금 생산 홈을 볼 수 있는 사람 모두 — 그대로.
  - 내 기록으로 수정 요청 = 쓰기 권한 **그리고** `can_request_entry`(관리자 · 반장 · 파트 계정, 반장 · 파트는 자기 공장만).
  - 도면팀 펜 저장 = 스위치 + `can_transfer_drawing`.
- `FOMS_DRAWING_FINAL_PEN` · `FOMS_DRAWING_TABLET_PC` 는 web 서비스에만 넣는다(WORKER · cron · SIDEFX 는 안 읽음). 둘은 따로 켠다 — 화면 맞추기를 먼저 켜고, 그 위에 펜을 켠다.

## 8. 시안 대조 절차

단계마다 시안과 실제 화면을 같은 크기(태블릿 1280×800, 도면팀은 PC 1440×900 도 한 번)로 Playwright 로 나란히 찍어 맞춘다. 서비스 워커는 막는다(`service_workers='block'`).

| 화면 | 시안 파일 · 줄 | 실제 화면 · 상태 | 맞출 것 |
|---|---|---|---|
| ① 기다림 칸 | `-1-drawing-handover.html` 43-54 | 도면팀 상세, 3장 중 2장 저장 | 안내 글 글자 · 단추 셋 순서 · 보라 테두리 색 |
| ② 펜 화면 | `-2-drawing-pen.html` 22-41 | 도면팀 상세 → [펜으로 확인하고 저장] | 머리 줄 한 줄에 다 들어가는지 · 제목 `최종 확인` · 보라 점 · [최종 도면으로 저장] |
| ③ 남의 기록 | `-3-prod-view.html` 22-45 | 생산 홈, 김재단으로 로그인, 박반장 기록 고름 | 이름 단추 · pmeta · [내 기록 고치기] · 아래 줄이 지금과 같음 |
| ④ 내 기록 | `-4-prod-mine.html` 22-45 | 같은 화면, 김재단 기록 고름 | [도면팀에 수정 요청]이 [내 기록 고치기] 앞 |
| ⑤ 요청 창 | `-5-prod-request.html` 62-89 | ④에서 [도면팀에 수정 요청] | 펜 줄이 사유와 사진 사이 · 글 "내 펜 기록이 붙어요" · 사진 칸 글 그대로 |
| ⑥ 도면팀이 받는 요청 | `-6-drawing-request-card.html` 111-168 | 도면팀 상세 → 요청사항 칸, 김재단이 펜 기록을 붙여 보낸 요청 하나 + 펜 없는 요청 하나 | '펜 기록' 딱지 자리 · 보라 테두리 · 아래 이름 · 펜 없는 줄은 지금과 같음(사장님 판정 뒤) |
| 태블릿 = PC(§12) | 시안 대신 PC 화면이 기준 | 같은 주문을 PC 1440×900(마우스)과 태블릿 1280×800 가로(`has_touch=True`, `foms_ptr=coarse` 쿠키, 도면팀 코호트 계정 — 영업 계정으로 한 번 더)로 목록 · 상세 · 기다림 칸 · 펜 화면 넷 | 칸 · 단추 · 메뉴의 개수와 순서가 같음 · 왼쪽 레일 없음 · 갤러리 · 옆 시트 없음 · 상세 칸 비율 1.7:1 |

찍은 그림은 `docs/design/mockups/` 의 비교 페이지(`tablet-pen-final-multi-compare.html`)와 함께 판정 일꾼(`mockup-judge`)에게 넘긴다.

## 9. 단계 · 일꾼 · 시험

같은 파일을 둘이 고치지 않게 나눈다. 1 → 2 는 차례로, 3 · 4 는 2 뒤에 함께, 5 는 마지막. 6(태블릿 = PC)은 표 · 생산 쪽과 겹치는 파일이 없어 1과 같이 시작해도 되지만, `workbench_detail_body.html` 을 5와 함께 고치므로 **6 을 5 보다 먼저** 끝낸다(6 은 바깥 칸에 표식 한 개, 5 는 1045-1070 기다림 칸).

| 단계 | 일꾼 | 고치는 파일(이 단계만) | 끝 기준 |
|---|---|---|---|
| 1. 표 | fixer(Sonnet high) | 새 `migrations/versions/prodpen_02_per_person.py`, `models.py`(ProductionDrawingNote 만) | 올리기 · 내리기 왕복 PG 시험 통과, 옛 줄 owner 채움 시험 |
| 2. 생산 서비스 · API | fixer(Opus high) | `drawing_note_write.py`(500줄 넘으면 `drawing_note_owner.py` 로 나눔), `drawing_notes_read.py`, `foms/api/production/drawing_notes.py` | 두 사람이 같은 도면에 저장해도 둘 다 남음 · 남의 줄 PUT/DELETE 불가 · 판 쿼리 수 그대로 |
| 3. 생산 화면 | fixer(Opus high) | `home_parts_overlays.html` 73-83 · 49-51, 새 `static/js/production/foms-production-pen-owners.js`(이름 단추 · 고르기), `pen-record.css`. `parts-viewer.js`(299) · `pen-ink.js`(299) · `drawing-request.js`(298)는 한 줄도 못 늘리니 새 파일에서 이벤트로 잇는다 | 시안 ③ ④ ⑤ 대조 |
| 4. 수정 요청에 펜 붙이기 | fixer(Sonnet high) | `foms/api/production/drawing_request.py`, `drawing_fix_requests.py`, 새 `foms/services/production/request_pen_copy.py`, `workbench_fix_requests.html` | 복사본 key 가 `drawing_gateway/revisions` · 다시 저장해도 요청 그림 그대로 · 사진 3장과 따로 셈 · 도면팀 카드의 펜 칸은 시안 ⑥ 대조(사장님 판정 뒤, CSS 는 `workbench-fix.css`) |
| 5. 도면팀 펜 | fixer(Opus high) | 새 `foms/api/drawing/final_pen.py` · `foms/services/orders/final_pen_save.py` · `templates/drawing/partials/workbench_final_pen.html` · `static/js/drawing/foms-drawing-final-pen.js`, `workbench_detail_body.html` 1041-1070, `workbench-final-handover.css`, `foms/platform/blueprints.py` 등록 | 펜 저장한 장이 게이트에서 "올린 장" · 다 저장하면 [생산으로 넘기기] 켜짐 · 전달 취소로 원본 복귀 · 시안 ① ② 대조 |
| 6. 도면팀 태블릿 = PC | fixer(Sonnet high) | `static/css/foundation/foms-tablet-drawing-gallery.css` 46-60 · `foms-tablet-drawing-detail.css` 19-48 · `foms-tablet-rail.css` 18-56 · `foms-tablet-landscape.css`(앞머리만), 부모 `foms-tablet-bundle.css` 자식 핀 + `layout_head.html` 368 핀, `workbench_dashboard_body.html` 429-431(갤러리 조건)과 목록 바깥 칸 표식, `workbench_detail_body.html` 20(상세 바깥 칸 표식), 스위치 읽는 곳 한 군데(`foms/services/drawing/` 아래 새 작은 모듈), `erp_policy_permissions.py` 의 `is_drawing_team_member`(§12-3), 목록 · 상세 라우트가 `dw_pc_same` 넘기기(`workbench.py`) | 스위치 켬 + 도면팀이면 갤러리 마크업 0 · 표식 있음, 영업 · 관리자 · 스위치 꺼짐이면 지금과 같음 · §8 PC/태블릿 나란히 대조 통과 |
| 검토 | reviewer(Opus high) | 고치지 않음 | 1~6 묶음 검토, 큰 결함이 나오면 Fable 검토 한 번 더 |

새 시험(단계별):

- 1: `tests/postgres/test_production_pen_record_pg.py` 에 사람별 유일 제약 · 옛 줄 옮김 · downgrade 에서 최근 한 줄만 남음. `tests/postgres/test_migration_chain.py` 머리 갱신.
- 2: `test_production_drawing_notes_api.py` — 두 사람 저장, 남의 줄 403, 같은 사람 두 태블릿 409. `test_production_drawing_notes_read.py` — 장마다 목록, 늦은 순. `test_production_home_query_count.py` — 쿼리 수 그대로.
- 3: `test_production_pen_record_screen.py` — 스위치 꺼짐이면 마크업 0, 켜짐이면 이름 단추 · [내 기록 쓰기]/[내 기록 고치기] 글. `tests/support/production_pen_node_checks.js` 에 이름 단추 고르기 node 시험.
- 4: 새 `tests/domains/test_production_request_pen_note.py` — 남의 기록 403, targets 밖 400, 복사 key 접두, 같은 Idempotency-Key 복사 한 번.
- 5: 새 `tests/domains/test_drawing_final_pen.py` — 권한(담당 아님 403), 단계 아님 409, PDF 400, 저장 뒤 `final_drawing_progress` 의 uploaded +1, 이력 `previous_current_files` 에 원본, 스위치 꺼짐 404 · 마크업 0. `test_p1_mockup_*` 꼴 구조 시험에 시안 ① 단추 순서.
- 6: 새 `tests/domains/test_drawing_tablet_pc_same.py` — 스위치 켬 + 도면팀 + 코호트 + coarse 쿠키면 목록에 갤러리 0 · PC 표 있음 · 바깥 칸 `dw-pc-same`, 영업 계정 · 꺼짐이면 지금과 같음. `is_drawing_team_member` 참 · 거짓 표. CSS 네 파일의 숨김 · 보정 규칙이 모두 `:not(:has(.dw-pc-same))` 아래인지 글자 확인. 기존 `test_tablet_drawing_workshop_contract.py` · `test_drawing_tablet_review_rows.py` · `test_tablet_rail_contract.py` · `test_tablet_landscape_surfaces.py` · `test_tablet_touch_targets_zoom.py` 가 그대로 통과해야 한다(글자 확인 시험이면 바뀐 앞머리에 맞춰 함께 고친다).

래칫: Python 500줄 · JS 300줄을 넘기지 않는다. 인라인 스타일 0. 새 CSS 는 파일에 넣고 `@import` 자식이면 부모 번들 핀도 함께 올린다.

## 10. 정한 것(12-19 사장님 답 · 총괄이 추천대로 정함)

사장님이 고르신 것과, 사장님이 맡기셔서 총괄이 추천대로 정한 것을 한데 적는다. 남은 물음은 없다(12-19 시안 ⑥ · 관리자 · 승인까지 답을 받음).

1. **수정 요청 알림**: 지금처럼 도면팀만 받는다. 관리자는 넣지 않는다(12-14 결정 그대로).
2. **수정 요청 권한**: 지금 규칙 그대로 — 관리자 · 반장 · 파트 계정. 펜 쓰기 칸을 켰어도 이 셋이 아니면 [도면팀에 수정 요청]이 안 나온다.
3. **처음 보이는 기록**: '기록 먼저 보기'를 켠 사람은 내 기록, 내 기록이 없으면 가장 늦게 저장한 기록. 끈 사람은 지금처럼 원본. 이름 단추는 원본 다음에 늦게 저장한 사람부터(§6-3).
4. **한 장도 저장 안 했을 때 안내 글**(사장님 글): "컨펌받은 도면 3장을 최종 도면으로 저장해 주세요 · 다 저장하면 [생산으로 넘기기]가 켜져요" — 3은 실제 장 수(§6-1).
5. **도면팀이 받는 요청 카드의 펜 그림**: 사장님이 "시안 한 장 더 보고 정하기"를 고르셨다. 시안 ⑥ 을 만들었고(§6-6) 사장님이 "이대로 (추천)"을 고르셨다.
6. **다 저장한 뒤(준비됨 칸)**: 펜 단추를 두지 않는다. 다시 손볼 땐 지금 [최종 도면 다시 보기].
7. **PDF 도면 장**: 지금처럼 파일로 올린다. 펜 화면에서 그 장 단추는 꺼 두고 "그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요." 글을 보인다.
8. **태블릿 세로**: 지금 휴대폰 화면 그대로. PC 와 맞추는 것은 가로만이다(§12-2).
9. **그리기 화면(마법사)**: 이번엔 그대로(사장님 답). 손가락용 큰 단추를 건드리지 않는다.
10. **PC 화면을 누구에게**: 도면팀에게만(사장님 답). 영업의 태블릿 사진 카드 목록 · 옆 창 · 확정 단추는 그대로 둔다(§12-3).
11. **다른 화면의 왼쪽 메뉴 줄**: 그대로 둔다. 도면팀이 도면 작업실에 있을 때만 사라진다.
12. **단추 크기**: PC 크기 그대로(사장님 "도면팀 pc화면 그대로"). 태블릿 44px 보정을 도면 작업실에서 뺀다.

13. **시안 ⑥**: "이대로 (추천)". 14. **관리자 태블릿**: "관리자도 PC 화면 (추천)". 15. **만들기**: "승인, 만들기 시작 (추천)"(12-19).

## 11. 위험 · 확인하지 못한 것

- **운영 스위치 값**: `FOMS_PRODUCTION_PEN_RECORD` 가 운영에서 켜져 있는지, 운영에 기록이 몇 줄 있는지 이 설계서에서는 재지 않았다. 1단계 전에 읽기 전용으로 잰다(옛 줄 옮김 수 · 주인 없는 줄 수).
- **최종 업로드에 한 장만 보낼 때**: `perform_drawing_transfer` 가 `replace_of` 한 장만 바꾸고 나머지 장을 그대로 두는지 코드로만 보았다(`collect_picks` · `manual_picks` · `plan_transfer_files`). 5단계 첫 시험으로 못 박는다.
- **펜 엔진을 도면 화면에서 다시 쓰기**: `pen-touch.js` 는 `window.FomsPen`, `pen-mag.js` 는 `window.FomsPartsZoom` 을 찾는다. 생산 홈 밖에서 돋보기와 손가락 확대가 그대로 도는지 5단계에서 먼저 띄워 본다. 안 되면 손가락 확대만 빼고 돋보기를 살리는 쪽을 먼저 여쭌다.
- **도면팀 기기**: 작업실은 PC 와 태블릿을 같이 쓴다. PC 에서는 마우스로도 쓸 수 있다(생산 엔진은 마우스를 펜으로 친다). PC 80% 배율에서 머리 줄 한 줄이 넘치지 않는지 대조에서 함께 본다.
- **래칫이 꽉 찬 파일**: `parts-viewer.js` 299 · `pen-ink.js` 299 · `drawing-request.js` 298 · `part_board.py` 499 · `home.py` 499. 이 파일들은 고치지 않는 것을 원칙으로 하고, 꼭 닿아야 하면 같은 줄 수 안에서 바꾼다.
- **되돌리기 손실**: §3-2 대로 사람마다 기록이 마지막 한 장만 남는다.
- **운영 도면팀 계정이 태블릿 화면을 보는지 모른다**: 태블릿 화면은 모바일 셸 코호트(`ERP_MOBILE_V2_ENABLED` · `FOMS_V3_SHELL_COHORT`)에게만 나온다. 운영 도면팀 계정이 코호트 밖이면 지금도 태블릿에서 PC 화면을 보고 있고, 6단계는 운영에서 할 일이 없다. 6단계 전에 운영 env 와 도면팀 계정을 읽기 전용으로 잰다.
- **한 주소가 사람마다 두 모양**: 도면팀에게만 PC 화면을 보이므로(§10-10), 같은 도면 작업실 주소가 도면팀은 PC 표, 영업은 사진 카드로 나온다. 화면을 함께 보며 말할 때 "내 화면엔 그 단추가 없다"가 생길 수 있다. 영업의 태블릿 판정 창(2026-07-27 설계서 E1 · E3)은 그대로 남는다.
- **관리자 태블릿**: 관리자도 도면팀과 같은 PC 화면을 본다(사장님 12-19 답 "관리자도 PC 화면 (추천)"). 판정은 `is_drawing_team_member(user) or role == 'ADMIN'` 이다.
- **`:has()` 에 기댄다**: 레일이 이미 같은 기능을 쓰므로 태블릿 브라우저에서 돈다고 보았다. `:has` 를 모르는 옛 브라우저면 표식이 무시되어 지금 태블릿 화면이 그대로 나온다(깨지지는 않는다).
- **sheet_id 이어받기**: 마법사로 그 장을 다시 보내면 펜 자국 없는 마법사 원본이 나간다. 새 판이므로 맞는 동작이라고 보았지만, 도면팀이 "펜 자국이 사라졌다"고 느낄 수 있다.

## 12. 도면팀 태블릿 = PC 화면(12-19 더해진 지시)

사장님 원문 "+ 테블릿 도면 화면을 PC 와 맞춰", 질문 창 답 "도면팀 태블릿 화면" / "도면 보이는 크기 · 배치,단추 · 메뉴,도면팀 pc화면 그대로 + 최종도면 테블릿으로 올리게".

### 12-1. 지금 태블릿과 PC 가 갈리는 곳(실측)

갈림을 정하는 문은 두 겹이다.

- **서버 문**: 모바일 셸 코호트 `erp_mobile_v2_enabled`(`foms/services/context_processors.py` 247 — 환경 변수 `ERP_MOBILE_V2_ENABLED` + 코호트 `FOMS_V3_SHELL_COHORT`, `foms/services/feature_flags.py` 428-441). 코호트 밖 사용자는 태블릿에서도 지금 이미 PC 화면을 본다. 그 위에 쿠키 `foms_ptr` 로 정하는 `coarse_pointer_surfaces`(`feature_flags.py` 177)와 화면 폭으로 정하는 `wide_viewport_surfaces` 가 더해진다.
- **CSS 문**: `@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)`(= 터치 태블릿 가로). 세로(또는 폭 992 미만)는 아예 모바일 화면이다.

| # | 갈리는 곳 | 파일:줄 | 태블릿에서 보이는 것 |
|---|---|---|---|
| A | 태블릿 CSS 묶음 | `templates/partials/shared/layout_head.html` 368(코호트면 `foms-tablet-bundle.css` 를 싣는다), 묶음 `static/css/foundation/foms-tablet-bundle.css` 8-20 | 아래 B · D · E · F 를 모두 끌고 온다 |
| B | 목록: PC 표 대신 갤러리 | `templates/drawing/partials/workbench_dashboard_body.html` 429-431(코호트 + coarse + 넓은 화면이면 `tablet_gallery_body.html` 을 넣는다), `static/css/foundation/foms-tablet-drawing-gallery.css` 46-60(PC 단계 지도 `.dw-process-map` · PC 검색 · 표 카드 `.erp-drawing-dashboard-desktop-card` · `.foms-drawing-legacy-table` 을 `!important` 로 숨기고 갤러리를 보임), JS `tablet-drawing-gallery.js` · `tablet-drawing-review.js`(갤러리 181-182줄) | PC 표 · 필터 · 단계 지도가 사라지고 사진 카드 갤러리 |
| C | 목록 카드 누르면 옆 시트 | `static/js/foms/tablet-side-sheet.js` 83(카드 누름을 가로채 옆 시트를 연다) · 416-418(그림 누름은 큰 그림 보기), 시트 라우트 `foms/web/drawing/tablet_sheet.py` 176, 본문 `templates/drawing/partials/tablet_sheet_body.html`(125줄 — 작은 그림 줄 · 자동 채움 · 버전 이력 · [시트 전달] · [마법사 열기]) | 상세 화면으로 가지 않고 오른쪽 시트. 상세는 시트의 "원 주문 열기"(21줄)로만 간다 |
| D | 상세: 칸 비율 · 크기 보정 | `static/css/foundation/foms-tablet-drawing-detail.css` 19-48(도면 · 결정 칸 비율 `1fr / 1.15fr` — PC 는 `workbench_detail_body.html` 115줄 `1.7fr / 1fr`, 작은 그림 150×112, 결정 단추 · 접는 칸 머리 높이 44px) | 같은 PC 상세지만 칸 비율 · 그림 크기 · 단추 높이가 다르다 |
| E | 왼쪽 메뉴 레일 | `templates/partials/shared/layout_nav.html` 242-243(코호트 + `/erp` 면 `foms_tablet_rail.html` 을 넣는다), `static/css/foundation/foms-tablet-rail.css` 18-56(72px 레일을 보이고 `#main-content` 를 72px 민다) | PC 위 메뉴에 더해 왼쪽 아이콘 레일. 레일은 `#main-content` 밖이라 탭을 옮겨도 남는다 |
| F | 터치 크기 보정 | `static/css/foundation/foms-tablet-landscape.css` 31-75 등(`.erp-pro-btn` · `.erp-pro-nav-item` 높이 44px, 입력칸 44px · 16px) | PC 메뉴 · 단추가 더 크다 |
| G | 세로 · 좁은 화면 | `workbench_detail_body.html` 16-20(코호트면 `workbench_mobile_handoff.html` 을 넣고 PC 상세는 `d-none d-lg-block`), `workbench_mobile_handoff.html` 45(`d-lg-none`), `static/css/components/foms-drawing-mobile.css` 77(폭 992 미만 또는 coarse 세로) | 완전히 다른 모바일 화면(아래 단추 줄). 최종 도면 칸 `dw-fh-m`(115-125줄)에는 글만 있고 올리기 단추가 없다 |

마법사(`static/css/contexts/drawing/wizard.css` 의 coarse 규칙 1712 · 1727 · 2286 · 2467 · 2489 · 2890)는 그리기 도구라서 "도면 화면"으로 보지 않고 이번 범위에서 뺀다(§10-9 — 사장님 "이번엔 그대로").

### 12-2. 어떻게 없애나

한 표식으로 모두 끈다. 도면 작업실 목록 · 상세의 가장 바깥 칸에 `dw-pc-same` 클래스를 붙인다(서버가 스위치와 도면팀인지를 보고 붙인다 — §12-3). 태블릿 CSS 는 그 표식이 있으면 물러난다.

1. **B 목록 갤러리**: 서버가 `dw-pc-same` 이면 갤러리를 넣지 않는다(`workbench_dashboard_body.html` 429 조건에 `and not dw_pc_same`). 갤러리 CSS 46-60 의 숨김 규칙 앞머리 `body.erp-mobile-v2-layout` 을 `body.erp-mobile-v2-layout:not(:has(.dw-pc-same))` 로 바꿔 PC 표 · 단계 지도 · 필터가 그대로 보이게 한다. 갤러리 JS 두 개도 갤러리와 함께 빠진다(48KB 덜 받는다).
2. **C 옆 시트**: 갤러리가 없으니 가로챌 카드가 없다. PC 표의 줄을 누르면 PC 처럼 상세로 간다. 시트 라우트와 템플릿은 지우지 않고 둔다(스위치를 끄면 돌아와야 한다).
3. **D 상세 보정**: `foms-tablet-drawing-detail.css` 19-48 의 네 규칙 앞머리를 같은 꼴(`:not(:has(.dw-pc-same))`)로 바꾼다. 그러면 칸 비율 1.7:1, 작은 그림, 단추 높이가 PC 와 같아진다.
4. **E 메뉴 레일**: 레일은 탭을 옮겨도 남는 바깥 틀에 있어서 서버가 쪽마다 넣고 빼면 어긋난다(다른 탭에서 넘어오면 남는다). 그래서 CSS 로만 끈다 — `body:has(.dw-pc-same) .foms-tablet-rail { display: none; }`, 밀어내기 규칙 `body:has(.foms-tablet-rail) #main-content` 를 `body:has(.foms-tablet-rail):not(:has(.dw-pc-same)) #main-content` 로. `:has` 는 레일이 이미 기대고 있는 기능이라 새 위험이 아니다.
5. **F 터치 크기 보정**: `foms-tablet-landscape.css` 의 `body.erp-mobile-v2-layout` 앞머리 규칙들에 같은 `:not(:has(.dw-pc-same))` 를 붙인다. 다른 화면(생산 · 시공 · 실측)은 표식이 없으니 그대로다.
6. **G 세로**: 세로 태블릿(폭 800 안팎)에는 PC 상세의 두 칸이 들어가지 않는다(안의 `<style>` 이 992px 아래에서 한 칸으로 접는다). 이번에는 **가로만 PC 와 맞추고 세로는 지금 모바일 화면 그대로** 둔다(§10-8 정함).

정리: 서버 고침은 표식 하나와 갤러리 넣는 조건 한 줄, 나머지는 CSS 앞머리 바꾸기다. 마크업을 새로 만들지 않는다. 바꾸는 CSS 파일 넷(`foms-tablet-drawing-gallery.css` · `foms-tablet-drawing-detail.css` · `foms-tablet-rail.css` · `foms-tablet-landscape.css`)은 모두 `foms-tablet-bundle.css` 의 `@import` 자식이라 자식 핀과 부모 묶음 핀(`layout_head.html` 368 `?v=`)을 함께 올린다.

### 12-3. 누구에게 적용하나 — 도면팀에게만(사장님 답)

- **대상**: 도면팀 계정. 영업 · 관리자 · 그 밖의 사람은 지금 태블릿 화면(사진 카드 목록 · 옆 창 · 그림 위 확정 · 수정 요청, 2026-07-27 설계서 E1 · E3)을 그대로 본다.
- **서버가 도면팀을 가르는 술어**: 이미 있는 `can_set_sheet_factory`(`foms/services/orders/erp_policy_permissions.py` 149-166)의 도면팀 판정을 그대로 쓴다 — 활성 · 협력사 아님이고, `role` 이 STAFF · MANAGER 이면서 `team_has_capability(team, ("DRAWING",))`(166줄). 단 이 함수는 `role == 'ADMIN'` 이면 먼저 참을 돌려주므로(164-165줄) 그 줄은 빼야 한다. 그래서 같은 파일에 관리자 줄만 뺀 작은 술어 `is_drawing_team_member(user)` 를 만들고, `can_set_sheet_factory` 는 "관리자 또는 `is_drawing_team_member`" 로 바꿔 판정이 한 곳에만 있게 한다(동작은 그대로). PC 화면 대상은 "관리자 또는 `is_drawing_team_member`" 다(사장님 12-19 답 "관리자도 PC 화면 (추천)") — 결국 `can_set_sheet_factory` 와 같은 판정이다.
  - 같은 뜻의 글자 비교가 작업실 라우트에 두 번 더 있다: `foms/web/drawing/workbench.py` 1242-1244(목록 줄 만들기)와 1574-1576(상세 단추 권한), 둘 다 `(team or '').strip() == 'DRAWING'`. 이 둘은 단추 노출 축이라 이번에 바꾸지 않는다. 다만 `team_has_capability` 는 겸직 팀(도면 능력을 가진 다른 팀 코드)도 참이라서, 겸직 계정은 PC 화면이 나오되 단추 축은 지금과 같다 — 차이는 시험 한 줄로 못 박는다.
- **표식을 붙이는 곳**: 목록 라우트 `erp_drawing_workbench_dashboard`(`foms/web/drawing/workbench.py` 1017)와 상세 라우트가 템플릿에 `dw_pc_same = 스위치 켬 and is_drawing_team_member(current_user)` 를 넘긴다. 목록 본문의 갤러리 넣는 조건(`workbench_dashboard_body.html` 429)과 두 화면의 바깥 칸 클래스가 이 값 하나만 본다. 탭을 옮겨 본문만 다시 받아 와도(fast-tab) 같은 값이 다시 계산된다.

### 12-4. 펜 화면은 PC 화면 위의 창

§4-3 그대로다. 펜 화면 `.pp-view` 는 `position: fixed; inset: 0; z-index: 1065`(`static/css/contexts/production/parts.css` 282)라서 PC 상세 위에 화면 가득 뜬다. 위 메뉴(1020) · 레일(1040)보다 위, 확인 창(1070)보다 아래라 저장 확인 창도 그 위에 뜬다. 상세의 기다림 칸(`workbench_detail_body.html` 1045-1070)은 가로 태블릿에서 이미 PC 그대로 보이므로, §6-1 의 [펜으로 확인하고 저장]이 태블릿에서도 같은 자리에 같은 모양으로 나온다. 코드와 어긋나는 곳은 찾지 못했다.

세로 태블릿 · 폰의 모바일 칸 `dw-fh-m`(G)에는 지금도 올리기 단추가 없다. 그래서 펜 단추도 넣지 않는다(§10-8 정함).

### 12-5. 스위치 · 시험 · 대조

- 스위치: 새 `FOMS_DRAWING_TABLET_PC`(기본 꺼짐, web 만). 꺼지면 표식이 붙지 않아 지금과 한 글자도 같다. 펜 스위치(`FOMS_DRAWING_FINAL_PEN`)와 따로 둔다 — 화면 맞추기는 펜보다 먼저 켜서 볼 수 있다.
- 시험(새 `tests/domains/test_drawing_tablet_pc_same.py`):
  - 스위치 켬 + 코호트 + coarse 쿠키면 목록 응답에 `tablet_gallery_body` 표식이 없고 PC 표 카드가 있다. 꺼짐이면 지금과 같다.
  - 도면팀 계정이면 상세 · 목록 바깥 칸에 `dw-pc-same` 이 붙는다. 영업 · 관리자 계정이면 안 붙고 갤러리가 그대로 나온다(음성 대조).
  - `is_drawing_team_member`: 도면팀 STAFF · MANAGER 참, 관리자 · 영업 · 협력사 · 비활성 거짓. `can_set_sheet_factory` 의 기존 시험은 그대로 통과.
  - CSS 네 파일에서 숨김 · 보정 규칙이 모두 `:not(:has(.dw-pc-same))` 아래 있는지 글자로 확인.
  - 기존 `tests/domains/test_tablet_drawing_workshop_contract.py` 는 스위치 꺼짐 기준으로 그대로 통과해야 한다.
- 대조(§8 에 더함): Playwright 로 같은 주문을 PC(1440×900, 마우스)와 태블릿(1280×800 가로, `has_touch=True`, `foms_ptr=coarse` 쿠키, 코호트 계정)에서 나란히 찍는다. 목록 · 상세 · 기다림 칸 · 펜 화면 넷. 태블릿 쪽 계정은 도면팀 코호트 계정이다. 보이는 칸 · 단추 · 메뉴의 개수와 순서가 같아야 하고, 레일이 없어야 한다. 같은 태블릿 조건으로 영업 계정을 한 번 더 찍어 사진 카드 목록이 그대로인지 본다. 픽셀이 같을 수는 없다(화면 폭이 다르다) — 칸 비율과 글 · 단추 목록으로 판정한다.
