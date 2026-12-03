"""영어 표 — 태블릿으로 연 작업 시트(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5 1단계 — PC 꼴 · 인쇄지는 한글).

여기 두는 것: 머리 줄(생산 · 인쇄 · 상세 · 수정 제작 n회) · 도면 칸(안 내려온 글 · 도면 n / m · 앞뒤 도면 · 파일 열기 · 생산 기록) · 공정 칸 ·
바뀐 기록 보기 · 바뀐 것 칸 · 만들 것 · 특이사항 · 고객 칸(전화 · 지도 · 실측 · 시공팀) · 아래 단추 줄(보류 걸기 · 제작 시작 · 되돌리기 ·
제작 완료 · 수정 제작 · 연결 좋음), 공정 보기 줄 낱말(``lang_sheet.line_words``), [수정 제작] 고르기 창, 작업 시트 스크립트 글.

'취소'가 단추 뜻(되돌리기)인 글([제작 시작 취소] · [완료 취소])은 한글 글은 그대로 두고 영어 갈래만 '… 되돌리기' 열쇠로 부른다(뼈대 낱말
'취소' = 'Cancelled' 는 상태 낱말이다).
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 머리 줄 · 도면 칸 ───────────────────────────────────────────────
    "인쇄": "Print", "상세": "Details", "{n}회": "×{n}", "도면이 아직 안 내려왔어요": "The drawing has not come yet",
    "도면 {i} / {n}": "Drawing {i} / {n}", "이전 도면": "Previous drawing", "다음 도면": "Next drawing",
    "도면 전달본이 아직 없어요.": "No drawing has been sent yet.", "생산 기록": "Production note", "파일 열기": "Open file",
    # ── 공정 · 바뀐 것 · 만들 것 · 고객 ──────────────────────────────────────
    "지금 여기": "Now here", "바뀐 기록 보기 ›": "View change log ›", "변경 알림": "Change alerts", "사유": "Reason",
    "총 자수 {n}": "Total {n}", "규격 정보 없음": "No size info", "특이사항": "Notes", "고객": "Customer", "전화": "Call",
    "지도": "Map", "실측": "Measured", "시공팀": "Install team",
    # ── 아래 단추 줄 ────────────────────────────────────────────────
    "도면 확정 대기": "Waiting for final drawing", "제작 시작": "Start production", "고객 컨펌 전": "Before customer confirm",
    "제작 시작 되돌리기": "Undo start", "— 검수까지 끝나면 눌러요": "— tap after Inspection is done", "완료 되돌리기": "Undo done",
    "연결 좋음": "Online", "연결 끊김": "Offline",
    # ── 공정 보기 줄 낱말(lang_sheet.line_words — 사람 이름 · 때는 그대로) ───────────
    "{when}부터 작업 중": "in progress since {when}", "도면 {x}/{n} · {left}장 미완료": "Drawings {x}/{n} · {left} left",
    "도면 {x}/{n} 완료": "Drawings {x}/{n} done", "{x}/{n} 완료": "{x}/{n} done", "{word} {n}장": "{word} {n}",
    "기본": "Basic", "조립 없음": "No assembly", "작업 시트에서 완료": "Done on the work sheet",
    # ── [수정 제작] 고르기 창 ─────────────────────────────────────────────
    "다시 만들 도면을 골라 주세요": "Pick the drawings to make again", "다시 할 공정을 골라 주세요": "Pick the steps to do again",
    "다음": "Next",
    "다시 만들 도면이 없으면 [완료 취소]를 눌러 주세요.": "If nothing needs to be made again, tap [Undo done].",
    "다시 할 공정이 없으면 [완료 취소]를 눌러 주세요.": "If no step needs to be done again, tap [Undo done].",
}

#: 작업 시트 스크립트(foms-production-sheet-page.js · -sheet-parts.js · -sheet-rework.js · -sheet-factory.js).
SCRIPT: dict[str, object] = {
    "서버 응답을 읽지 못했어요.": "Could not read the server answer.",
    "연결 좋음": "Online", "연결 끊김": "Offline", "저장됨 {hm}": "Saved {hm}", "지금 여기": "Now here",
    "도면 {i} / {n}": "Drawing {i} / {n}", "도면": "Drawing",
    "공정 {n}칸({steps})을 모두 끝내야 제작 완료를 누를 수 있어요.": "Finish all {n} steps ({steps}) before you tap Complete.",
    "남은 공정: {steps}": "Steps left: {steps}",
    "{part} 완료했어요": "{part} marked done", "{part} 완료 취소했어요": "{part} set back to not done",
    "알리는 중…": "Sending…", "불량을 알렸어요": "Defect sent", "최근 불량": "Last defect",
    "공정은 도면에서 작업해요": "Steps are finished on the drawings",
    "도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.": "There is no drawing — mark the steps done or tell an admin.",
    "검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: {steps})":
        "Production can be completed only after Inspection is done. (Steps left: {steps})",
    "{part} {n}장": ("{part} {n} drawing", "{part} {n} drawings"), "미완료가 있어요 — {left}": "Not finished yet — {left}",
    "아직 기록이 없어요.": "No records yet.", "불러오는 중…": "Loading…", "기록을 못 불러왔어요. 다시 눌러 주세요.": "Could not load the records. Tap again.",
    "닫기": "Close", "제작 시작했어요": "Production started", "제작 완료했어요": "Production complete",
    "제작 완료 취소했어요": "Complete undone", "제작 시작 취소했어요": "Start undone", "보류했어요": "Put on hold",
    "보류 해제했어요": "Cleared on hold", "{label}할까요?": "{label}?",
}
