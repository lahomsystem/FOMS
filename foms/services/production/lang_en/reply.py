"""영어 표 — 서버가 다 만든 문장(막힘 칸 글 · 까닭 글 · 생산 API 의 안내 · 거절 글, 설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-3).

이 파일의 열쇠는 :mod:`foms.services.production.lang_reply` 가 **꼴 맞추기**에도 쓴다 — 자리를 채운 뒤 돌려받은 한글 문장
("도면 3장이 미완료예요. …")을 이 열쇠 꼴과 맞춰 자리 값을 뽑고 문장째 영어로 바꾼다(숫자는 그대로, '재단' 같은 표 낱말은 영어, 이름 · '2공장'은 그대로).
그래서 여기 두는 열쇠는 **서버 문장 그대로**여야 한다(상수 글 · f-글의 꼴). 저장되는 글(감사 · 바뀐 기록 · 알림)은 두지 않는다.
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── [끝] 자리 막힘 칸 · 까닭(home_step_panel · factory_scope · drawing_fix · part_mark_gates) ─────────
    "{factory} 작업": "{factory} job",
    "{factory}에서 작업하는 도면이에요.": "This drawing is made at {factory}.",
    "도면 {nums} 수정 중": "Drawing {nums} being fixed",
    "{part} {x}/{n} · {left}장 미완료": "{part} {x}/{n} · {left} left",
    "도면 수정 중이라 지금은 못 눌러요. 새 도면이 오면 다시 돼요.":
        "The drawing is being fixed, so you cannot tap this now. It works again when the new drawing comes.",
    "도면 {left}장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요.":
        "Drawings not done: {left}. When they are done, this step is marked done by itself.",
    "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요.": "For an order with drawings, finish it in [View drawings].",
    "'도면 없음'이 미완료예요. 완료하면 자동으로 작업 완료 처리돼요.":
        "'No drawing' is not finished. When it is, this step is marked done by itself.",
    "도면을 모두 완료해서 작업 완료된 공정이에요. 취소하려면 그 파트 도면에서 [{label} 완료 취소]를 눌러 주세요.":
        "This step is done because all drawings are done. To undo, tap [Undo {label} done] on that part's drawing.",
    "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요.": "This order is on hold. Ask a lead to clear it.",
    "보류 중인 주문이에요. 작업 시트에서 [보류 해제]를 눌러 주세요.": "This order is on hold. Tap [Clear on hold] on the work sheet.",
    # ── 공정 칸 잠금(part_access.steps_lock — 판 상태 줄 · 공정 API 403) ─────────────────────────────
    "공정은 도면에서 작업해요": "Steps are finished on the drawings",
    "반장으로 지정된 계정만 작업할 수 있어요.": "Only accounts set as a lead can do this.",
}
