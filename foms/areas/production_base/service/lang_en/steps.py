"""steps.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    # ── 공정 줄 · 곧 올 것 ─────────────────────────────────────────────
    "{part}에 와 있는 주문이 없어요.": "No orders at {part}.",
    "곧 올 것": "Coming next", "{part} 중": "At {part}", "— 작업 시트에서 [제작 시작]": "— tap [Start production] on the work sheet",
    "받는 중이에요…": "Loading…", "다시 해 보기": "Try again",
    # ── 오른쪽 판 ───────────────────────────────────────────────────
    "도면 크게 보기": "View drawing large", "눌러서 크게": "Tap to enlarge", "색": "Color", "앞 공정": "Previous step",
    "다음 공정": "Next step", "보류 해제": "Release hold", "보류 걸기": "Put on hold", "불량 알리기": "Report a defect", "불량 사유": "Defect reason",
    "최근 불량": "Last defect", "끝내면 다음은": "Next after this",
    "제작 시작함": "Production started", "손잡이 {handle}": "Handle {handle}", "{label} · 파일": "{label} · file",
}

#: '남은 공정' 스크립트(foms-production-home-steps.js · foms-production-home-steppane.js).
SCRIPT: dict[str, str | tuple[str, str]] = {
    "재단": "Cutting", "엣지": "Edging", "조립": "Assembly", "검수": "Inspection",
    "다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요.": "Someone else changed this first. Tap [Refresh].",
    "저장하는 중…": "Saving…",
    "{name} {part} 완료": "{name} · {part} done",
    "취소하는 중…": "Undoing…",
    "취소하지 못했어요.": "Could not undo.",
    "취소했어요. {name} — 다시 {part} 줄로 가요": "Undone. {name} goes back to {part}.",
    "이 주문은 그사이 다른 공정으로 옮겨졌어요. [다시 받기]를 눌러 주세요.": "This order moved to another step. Tap [Refresh].",
    "받는 중이에요…": "Loading…",
    "다시 받기": "Refresh",
    "다시 해 보기": "Try again",
    "{part} 완료 취소": "Cancel {part} done",
}
