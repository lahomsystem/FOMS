# AS 첨부 사진 · 도면 나누기 (ASKIND-01)

2026-12-17 · 작업 카드 w-1216-430fecea

## 왜

<가림>(<가림>) 님 AS(#6021) 그림 4장은 사무실(김수아 님)이 ERP AS 칸에 올렸다. 2장은 접수 글('다보X'), 2장은 '12/14 as도면' 글에 붙었고, 두 묶음 모두 현장 사진과 도면 캡처가 섞여 있다.
기사님 폰 AS 상세는 이 넷을 모두 '고객 AS 사진'으로 보여 준다. 첨부에 사진인지 도면인지 적는 칸이 없어서다.

사장님 답(질문 창): **"올릴 때 사무실이 고름"**.

## 무엇을 바꾸나

1. **DB 칸 하나** — `order_attachments.as_kind` (String(16), NULL 허용). `'drawing'` = AS 도면, NULL = 사진(지금까지 올린 것 전부). category 가 `'as'` 일 때만 뜻이 있다. 마이그레이션 `askind_01`(down = `asinst_01`), 칸만 더하고 채우지 않는다.
2. **올리기 API 두 길** — 폼 올리기(`order_routes.py` `api_order_attachments_upload`)와 직접 올리기 complete(`direct_upload.py` `api_order_attachments_complete`)가 `as_kind` 를 받는다. `'drawing'` 이 아니면 NULL. 확인 함수는 `foms/api/files/common.py` `parse_as_kind` 하나.
3. **업로드 함수** — `fomsUploadOrderAttachmentsBatch`(`static/js/runtime/upload-progress.js`)가 `options.asKind` 를 두 길 모두에 싣는다.
4. **사무실이 고르는 자리** — 파일을 고른 미리보기 위에 `[사진] [도면]` 두 칸 단추(기본 사진). 한 번 올리는 묶음 전체에 적용한다.
   - ERP 주문 상세 › AS 접수 창 첨부 (`erp-order-shared.js` 4028)
   - ERP 주문 상세 › 첨부 칸에서 분류 'AS' 로 올리기 (`erp-order-shared.js` 5104)
   - PC AS 탭 › 기록 추가 첨부 · 기록 줄 사진 더하기 · 첨부 창 'AS 사진 추가' (`as-dashboard.js` 1537 · 2044/2094 · 3013)
   - 넣지 않는 곳: 도면팀 부탁 창 · 다시 접수 시트 · 도면팀 작업대 · 시공 대시보드 · 기사님 완료 · 협력사(모두 사진으로 둔다).
5. **이미 올린 것 고치기** — PC AS 탭 기록 사진 묶음의 그림마다 작은 `도면` 표시 단추(누르면 사진 ↔ 도면). `PATCH /api/orders/<id>/attachments/<aid>` 를 넓혀 `as_kind` 를 받는다(category 'as' 만, ERP 수정 권한자만). <가림> 님 건처럼 이미 섞여 올라간 것을 사무실이 바로잡는 길이다.
6. **보여 주기**
   - 기사님 폰 AS 상세: `as_kind='drawing'` 은 'AS 도면' 칸(도면팀 AS 도면 위에 '사무실이 올린 AS 도면'으로), 나머지는 지금처럼 사진 칸. '고객 AS 사진' 칸 이름은 'AS 사진'으로 바꾼다(사무실이 올린 현장 사진도 들어가므로). 칸 설명 줄은 '접수 때 올린 사진'.
   - PC AS 탭 기록 사진 · ERP 주문 상세 AS 칸: 도면인 그림에 작은 '도면' 표시.

## 확인

- 시험: parse_as_kind · 두 올리기 길이 칸을 저장 · PATCH 권한(category 'as' 만, 권한 없는 사람 403) · 폰 상세가 도면을 AS 도면 칸으로 나눔 · 마이그레이션 PG 왕복.
- 화면: 스테이징에서 PC AS 탭에 도면으로 올리기 → 폰 상세 AS 도면 칸에 나오는지 찍어 본다. 이미 올린 사진을 '도면'으로 바꾸기.
- 운영 승격은 사장님 요청 때만.
