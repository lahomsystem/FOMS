"""영어 표 — 태블릿 날짜 탭(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5 1단계 첫 화면).

여기 두는 것: 왼쪽 날짜 칸(제목 · 이름 · 작은 글 · 숫자 아래 글 · 아래 두 칸 · 색 설명) · 장 머리(제목 · 건수 · 도면 x/n · [도면으로 보기] ·
빈 화면 글) · 묶음 머리(기다림 · 만들 것 · 남의 공장 · 제작 완료 · 시공만 · 취소) · 기다림 칸 까닭(막힌 까닭 · 마감) · 취소 줄 조각.
날짜 탭 밖 화면(도면 판 · 작업 중 · 남은 공정 · 바뀐 것 · 찾기 · 불량 · 창 · 작업 시트 · PC)의 글은 그 화면 파일에 둔다.
여러 화면이 같이 쓰는 낱말(공정 이름 · 상태 · 요일 · 위 줄)은 ``common.py``.
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 왼쪽 날짜 칸 ─────────────────────────────────────────────────
    "출고일 2주": "Ship dates · 2 weeks", "만들 것 / 전체": "To make / All", "없음": "None",
    "지난 7일": "Past 7 days", "지난 7일 {span}": "Past 7 days {span}", "그 뒤": "Later", "{md} 뒤": "From {md}",
    "지난 출고일": "Past ship dates", "{n}일 넘음": "Over {n} days", "지난 출고일 ({n}일 넘음)": "Past ship dates (over {n} days)",
    "출고일 없음": "No ship date", "더 오래된 {n}건은 안 보여요": ("{n} older order is not shown", "{n} older orders are not shown"),
    "{label} {n}건": "{label} {n}", "{n}건 더": "{n} more", "안 온 도면": "No drawing yet",
    "그날을 받는 중이에요…": "Loading this day…",
    # ── 장 머리 · 건수 · 도면 x/n ─────────────────────────────────────
    "출고 {n}": "Shipping {n}", "출고 {n}건": "Shipping {n}", "상차 {n}": "Loading {n}", "시공 {n}": "Install {n}",
    # 별도 시공(설계서 2026-12-03-separate-install-count §9 — 장 머리 · 띠 '별도 n', 줄 종류 배지 separate_install.KIND_LABELS)
    "별도": "Separate", "별도 {n}": "Separate {n}",
    "지방 상차": "Regional loading", "협력사 시공": "Partner install", "외주 시공": "Outsourced install",
    "만들 것": "To make", "도면 {x}/{n}": "Drawings {x}/{n}", "도면 {x}/{n} 내려옴": "Drawings {x}/{n} in",
    "띠 칸: 도면 {x}/{n}": "Dwg {x}/{n}",  # 왼쪽 날짜 띠 칸만(lang.STRIP_SCOPE — 사장님 답 264 "숫자는 보이게")
    "다 내려옴": "all in", "마감 지남": "deadline passed", "마감 {when}": "deadline {when}",
    "도면으로 보기": "View drawings", "이 날은 출고가 없어요.": "No shipping on this day.",
    # ── 묶음 머리 ───────────────────────────────────────────────────
    "도면·컨펌 기다림": "Waiting for drawing or confirm", "도면이 오면 아래로 내려가요": "Moves down when the drawing comes",
    "마감 {md}": "Deadline {md}", "마감 {md} 지났어요": "Deadline {md} passed", "마감 {when} {md}": "Deadline {when} {md}",
    "출고일이 없어 마감이 없어요": "No ship date, so no deadline",
    "작업": "work", "{n}건": ("{n} order", "{n} orders"), "시공 대기": "Waiting for install",
    "지방 상차": "Loading", "AS 제작": "AS jobs",
    "시공만": "Install only", "만들지 않아요": "Do not make",
    "AS": "AS",  # '재시공' · 'AS' 묶음 머리(재시공은 remake.py) — 출고 탭이 그날 시공으로 세는 줄(사장님 2026-12-21)
    # 재시공 줄 사유의 지금 상태 글(shipment/remake_board._STATUS_WORDS — '제작 완료'는 common)
    "접수": "Received", "도면 고치는 중": "Drawing being fixed", "공장으로 넘어감": "Sent to factory", "만드는 중": "Making",
    # 재시공 · AS 줄 도면 칸(revisit_rows.remake_drawing · as_drawing — 사장님 2026-12-21 "재시공, as 도면이 따로 들어가야 돼")
    "도면팀 확인 전": "Drawing team not checked", "도면 수정 필요": "Drawing needs fix", "고친 도면": "Fixed drawing",
    "도면 수정 없음": "No drawing change", "AS 도면": "AS drawing", "AS 도면 없음": "No AS drawing", "AS 내용 없음": "No AS details",
    "AS 기사": "AS technician", "AS 기사 미정": "To do (no AS technician)", "AS 도면 {n}": "AS drawing {n}",
    "외 {n}장": "+{n} more", "도면 {n}": "Drawing {n}",
    # 'AS' 줄 [AS 생산 완료] 칸(home_date_macros.fph_asdone — 사장님 2026-12-22 "완료 버튼 하나는 만들어"). 영어 취소 단추 글 = '생산 완료 취소'
    "AS 생산 완료": "AS production done", "생산 완료": "Production done", "생산 완료 취소": "Cancel done",
    # 'AS · 날짜 미정' 묶음 — AS 도면은 왔고 방문일이 아직 없는 주문(설계서 2026-12-24 5절). PC 머리는 수가 붙은 한 글이다.
    # '미정' 은 어디서나 To do 라 'AS 기사 미정' 과 같은 꼴로 적는다
    "AS · 날짜 미정": "AS · To do (no date)", "AS · 날짜 미정 {n}": "AS · To do (no date) {n}", "날짜 미정": "To do (no date)",
    "방문일이 잡히면 그 날짜로 옮겨집니다": "Moves to that date once the visit is set",
    # 'AS · 영업/택배' 묶음(영업이 전하거나 택배로 보내는 AS)
    "AS · 영업/택배": "AS · Sales / parcel", "AS · 영업/택배 {n}": "AS · Sales / parcel {n}", "전달": "Handover", "택배": "Parcel",
    "전달일 미정": "To do (no handover date)", "전달 담당 미정": "To do (no handover person)",
    "전달일에 보이고, 날짜가 없으면 매일 보입니다": "Shown on the handover day, or every day if there is no date",
    # ── 줄 · 칸 ─────────────────────────────────────────────────────
    # 시공일이 없는 주문(날짜 줄 표 · 카드 · PC 시공일 칸 · 작업 시트 머리) — 사장님 답 261 "\"Install: not set\"" (다른 '미정' = To do 그대로)
    "그 외 {n}건": "{n} more", "공정": "Steps", "시공일 없음": "Install: not set", "함": "done", "지남": "passed",
    "주문 취소": "Order cancelled", "{md} 취소": "Cancelled {md}", "{part}까지 함": "Done up to {part}",
    # ── 기다림 칸 막힌 까닭(drawing_arrival.BLOCKER_LABELS — '도면 수정 중'은 common) ──
    "영업 확인 기다림": "Waiting for sales check", "최종 도면 기다림": "Waiting for final drawing",
    "도면 담당 없음": "No drawing owner", "도면 그리는 중": "Drawing being made",
}

#: 날짜 탭 스크립트(foms-production-home-days.js — 날 장을 못 받았을 때).
SCRIPT: dict[str, object] = {
    "그날을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not load this day. Tap again in a moment.",
    # AS 생산 완료 칸(foms-production-as-done.js) — 실패 글은 재시공 카드와 같은 문장 · 같은 영어
    "AS 생산 완료": "AS production done", "생산 완료": "Production done", "생산 완료 취소": "Cancel done",
    "저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save. Tap again in a moment.",
}
