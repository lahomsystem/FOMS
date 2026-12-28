"""영어 표 — 태블릿 '불량' 탭 · 불량 알리기 창 · 불량 사유 이름(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §2-1 · §5).

여기 두는 것: 불량 사유 넷(화면 글만 — 저장 값 ``_PRODUCTION_DEFECT_REASONS`` 는 한글 그대로, 시안 표 '자재 불량' 은 뼈대 낱말 '불량' =
'Defect' 를 지켜 'Material defect') · '불량' 탭 머리 · 날 묶음 머리 · 같은 주문 몇 번째 · 알린 사람 역할 · [처리했어요] · 처리 표시 ·
빈 화면 글, 불량 알리기 창(제목 · 물음 · 사진 · 메모 · 단추), 확인 창 겉 단추, 스크립트(foms-production-defects.js ·
foms-production-defect-report.js)의 누른 뒤 글.

'처리 취소'(단추 — 되돌리기 뜻)는 한글 글은 그대로 두고 영어 갈래에서만 '처리 되돌리기' 열쇠('Undo')로 부른다(뼈대 낱말 '취소' = 상태).
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 불량 사유(저장 값은 한글 — 화면 글만) ─────────────────────────────────
    "자재 불량": "Material defect", "가공 오류": "Machining error", "파손": "Damage", "기타": "Other",
    # ── '불량' 탭 ──────────────────────────────────────────────────
    "최근 {days}일": "Last {days} days", "불량 {n}건": ("{n} defect", "{n} defects"),
    "최근 {days}일 {total}건 넘음 · 앞 {total}건만 보여요": "Over {total} defects in the last {days} days · showing the first {total}",
    "최근 {days}일 동안 알린 불량이 없어요.": "No defects reported in the last {days} days.",
    "{name} 불량 사진 크게 보기": "View defect photo large · {name}",
    "이 주문 {n}번째": "{n} for this order",
    "관리자": "Admin", "생산팀": "Production team", "도면팀": "Drawing team", "영업팀": "Sales team", "실측팀": "Measuring team",
    "시공팀": "Install team", "출고팀": "Shipping team", "CS팀": "CS team",
    "{name} 처리": "Resolved by {name}", "처리": "Resolved", "처리했어요": "Mark resolved", "처리 취소": "Cancel resolved",
    # ── 불량 알리기 창 · 확인 창 겉 ──────────────────────────────────────
    "어떤 불량인가요?": "What kind of defect?", "사진 넣기": "Add photo", "넣은 사진": "Added photo", "빼기": "Remove",
    "메모": "Note", "한 줄로 적어 주세요 (안 적어도 돼요)": "One line (optional)", "알리기": "Send", "닫기": "Close", "확인": "OK",
}

#: '불량' 탭 · 불량 알리기 창 스크립트.
SCRIPT: dict[str, object] = {
    "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save. Tap again in a moment.",
    "처리 취소": "Cancel resolved", "처리했어요": "Mark resolved", "{name} 처리": "Resolved by {name}", "처리": "Resolved",
    "{name} 불량을 처리했어요": "{name} · defect resolved", "불량을 처리했어요": "Defect resolved",
    "{name} 불량 처리를 취소했어요": "{name} · defect set back to open", "불량 처리를 취소했어요": "Defect set back to open",
    "불량 사진": "Defect photo",
    "사유를 골라 주세요.": "Pick a reason.",
    "사진을 올리지 못했어요. 다시 누르거나 사진을 빼고 알려 주세요.": "Could not upload the photo. Tap again, or remove the photo and send.",
    "사진을 다시 찍어 주세요.": "Please take the photo again.",
    "이미 알린 불량이에요. 바꾼 내용은 들어가지 않았어요.": "This defect was already sent. Your changes were not saved.",
    "알리지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not send. Tap again in a moment.",
    "사진 올리는 중…": "Uploading photo…", "알리는 중…": "Sending…", "알리기": "Send", "불량을 알렸어요": "Defect sent",
    "연결 끊김": "Offline", "연결 좋음": "Online", "최근 불량": "Last defect",
    "저장됨 {hm}": "Saved {hm}",
    "자재 불량": "Material defect", "가공 오류": "Machining error", "파손": "Damage", "기타": "Other",
}
