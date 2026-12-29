"""영어 표 — 태블릿 '남은 공정' 탭(공정 줄 · 곧 올 것 · 오른쪽 판 · 누른 뒤 상태 줄, 설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5).

여기 두는 것: 공정 탭 · 줄 · 빈 화면 글 · '곧 올 것' 머리 · 판 칸 이름(색 · 앞 공정 · 다음 공정) · 그림 칸 글 · [<공정> 완료] ·
'끝내면 다음은' · 앞 공정 줄 낱말(``home_step_panel._prev_line``) · 손잡이 머리말 · 받는 중 글, 스크립트(home-steps.js · home-steppane.js)의
저장 · 되돌리기 · 판 받기 글. 막힘 칸 글 · 서버 거절 글(문장째 — ``lang_reply``)은 ``reply.py``, 불량 사유 이름은 ``defects.py``.

'취소'가 단추 뜻(되돌리기)일 때는 한글 화면 글은 그대로 두고 영어 갈래에서만 '되돌리기' 열쇠로 부른다 — 뼈대 낱말 '취소' = 'Cancelled'(상태)와
뜻이 달라서다(``{part} 완료 되돌리기`` → 'Undo {part} done'). [보류] 단추도 같은 까닭으로 영어 갈래만 '보류 걸기'('Put on hold').
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 공정 줄 · 곧 올 것 ─────────────────────────────────────────────
    "{part}에 와 있는 주문이 없어요.": "No orders at {part}.",
    "곧 올 것": "Coming next", "{part} 중": "At {part}", "— 작업 시트에서 [제작 시작]": "— tap [Start production] on the work sheet",
    "받는 중이에요…": "Loading…", "다시 해 보기": "Try again",
    # ── 오른쪽 판 ───────────────────────────────────────────────────
    "도면 크게 보기": "View drawing large", "눌러서 크게": "Tap to enlarge", "색": "Color", "앞 공정": "Previous step",
    "{name} 보류 중": "{name} on hold", "{n}일째": ("{n} day", "{n} days"), "오늘부터": "from today",
    "다음 공정": "Next step", "보류 해제": "Release hold", "보류 풀기": "Release hold", "보류 걸기": "Put on hold", "불량 알리기": "Report a defect", "불량 사유": "Defect reason",
    "최근 불량": "Last defect", "끝내면 다음은": "Next after this",
    "제작 시작함": "Production started", "손잡이 {handle}": "Handle {handle}", "{label} · 파일": "{label} · file",
}

#: '남은 공정' 스크립트(foms-production-home-steps.js · foms-production-home-steppane.js).
SCRIPT: dict[str, object] = {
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
