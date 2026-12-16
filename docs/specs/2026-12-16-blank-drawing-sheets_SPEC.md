# 빈 도면 시트 빼기 · 품목 "도면 없음" 표시 설계서 (2026-12-16)

## 왜
외부 시공 · 운임추가 · 철거비 같은 품목도 도면 마법사가 시트를 하나씩 만들고, 그 시트가 그림 없이
공장(생산) 화면에 빈 도면 카드로 뜬다. 사장님이 두 길을 다 고르셨다(12-16 "둘 다").

## 사장님 결정(질문 창 답, 12-16)
- 자리표와 제목 칸만 있는 장을 일부러 보낼 때 → "없다, 늘 빼도 됨"
- 이미 뜬 빈 카드 → "건수부터 세고 치우기"
- "도면 없음" 표시는 도면 확정 뒤 → "확정 뒤에는 잠그기"
- "도면 없음" 품목은 공장 카드 품목 목록에서도 → "빼기"

## 빈 시트 정의(한 곳에서만 정한다)
`objects` 가 비었거나, 모든 object 가 `type == 'text'` 이고 앞뒤 공백 · 줄바꿈을 지운 글이
자리표(`[SR]` `[EP]` `[DOOR]` `[옷봉]` `[마이다]`, wizard.js:63 PRESETS) 가운데 하나인 시트.
제목 칸(`form`)은 보지 않는다. JS `static/js/drawing/blank-sheet.js` 와 파이썬
`foms/services/orders/drawing_blank_sheet.py` 가 같은 사례 JSON(tests 아래)으로 함께 시험받는다.

## (A) 빈 시트를 보내지 않는다
1. 마법사: save-send.js:181(그리고 '전체' 길 :114 · :231), wizard.js saveAll 에서 빈 시트를 뺀다.
   뺀 것이 있으면 "그림이 없는 시트 N장(이름…)은 보내지 않았어요" 를 띄운다. save-send.js 는 300줄 상한(지금 298) — 판정은 blank-sheet.js 로.
2. 서버: erp_orders_drawing.py:639 pending_files 와 transfer-pending(wizard.py) 에서 한 번 더 거른다.
   남는 게 없으면 400 "보낼 도면이 없어요. 그림이 없는 시트는 보내지 않아요."
3. 이미 뜬 카드: `tools/ops/exclude_blank_drawing_sheets.py`
   - 기본은 미리 보기(CSV: 주문 · 상태 · 시트 이름 · 파일 key). `--apply` 는 한 거래 안에서
     drawing_current_files → drawing_excluded_files(이유 `blank_sheet`), stop_excluded_sheets · sync_steps_in_drawing_write 호출. `--revert <묶음>` 으로 되돌린다.
   - 건너뜀: 빈 시트를 빼면 0장이 되는 주문 · 끝난 주문(COMPLETED · AS_COMPLETED · DELETED) · sheet_id 없는 손 업로드.
   - 카드 PNG 는 보낸 순간의 그림이라 그 뒤 시트를 비웠으면 판정이 틀린다 → 적용 전 PNG 를 눈으로 맞춰 본다.
   - drawing_confirm_partial_view.py:75 `_EXCLUDE_LABELS` 에 `blank_sheet: '그림 없는 장'` 을 더한다.

## (B) 품목 "도면 없음"
- `structured_data.items[].no_drawing = true`. 주문 입력 제품명 줄(erp-order-shared.js:1875 근처)에 "도면 없음" 체크.
  모으는 쪽(:2463)은 `checked` 를 읽는다. structured_diff.py:129 ITEM_FIELDS 에 더한다.
- 도면 확정 뒤에는 서버가 옛 값을 지킨다(바꾸려 해도 그대로).
- 마법사: 해당 품목을 흐리게 보이고 시트를 만들지 않는다.
- 공장 카드 품목 목록에서 뺀다(따로 커밋). 주문 · 견적 · 출고 화면은 그대로.

## 운영 실측(12-16, 읽기 전용)
확정 도면 중 빈 시트 카드 25장 / 21건. 진행 중(생산 · 도면 · 시공) 11장: 운임 4 · 철거비 · 시스템선반 외주 ·
기존장 옷봉추가 · 원포스트 시스템장 2 · 무몰딩여닫이 2. 빈 도면만 남는 주문 0건. 그림(image)이 2~3개인 시트는 빈 시트가 아님을 확인.

## 아직 모르는 것(만들며 확인)
- 고객 공유 링크 · 포장 장 번호가 도면 순번을 저장해 두는지(빼면 번호가 밀리는지)
- drawing_fix_marks 번호 어긋남
- 주문 저장이 모르는 품목 칸(no_drawing)을 지우는지

## 순서
1 판정 쌍 + 시험 → 2 마법사 · 서버 거르기 → 3 치우기 도구(미리 보기만) → 4 "도면 없음" 입력 · 잠금 →
5 마법사 흐리게 → 6 공장 카드 품목 빼기. 스테이징 먼저, 운영 승격과 운영 치우기(--apply)는 사장님께 따로 여쭌다.
