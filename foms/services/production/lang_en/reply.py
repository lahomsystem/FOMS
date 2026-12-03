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
    # ── 생산 API 안내 · 거절 글(orders · defects · factory_done — foms/api/production/lang_reply 가 응답 몸에서 바꾼다) ─────────
    "로그인이 필요해요.": "Please log in.", "다시 로그인해 주세요.": "Please log in again.",
    "주문을 찾을 수 없어요.": "Order not found.",
    "key 또는 done 값이 올바르지 않아요.": "The key or done value is not valid.",
    "불량 사유 값이 올바르지 않아요.": "The defect reason is not valid.",
    "active 값(bool)이 올바르지 않아요.": "The active value is not valid.",
    "status 값이 올바르지 않아요.": "The status value is not valid.",
    "공장 값이 올바르지 않아요.": "The factory value is not valid.",
    "보류 중인 주문이에요.": "This order is on hold.",
    "보류 중인 주문이에요. (사유: {reason})": "This order is on hold. (Reason: {reason})",
    "이미 제작 중인 주문이에요.": "This order is already in production.",
    "제작 대기일 때만 제작을 시작할 수 있어요.": "You can start production only before it has started.",
    "제작이 시작됐어요.": "Production started.",
    "제작 완료일 때만 수정 제작을 시작할 수 있어요.": "You can start rework only after production is complete.",
    "제작 중일 때만 제작 시작을 취소할 수 있어요.": "You can undo the start only while in production.",
    "제작 시작 전 주문은 취소할 수 없어요.": "An order that has not started cannot be undone.",
    "제작을 취소했어요. (제작 대기 복귀)": "Start undone. (Back to not started)",
    "제작 완료일 때만 완료 취소할 수 있어요.": "You can undo done only after production is complete.",
    "완료를 취소했어요. (제작 중 복귀)": "Completion undone. (Back to in production)",
    "검수까지 끝나야 제작 완료할 수 있어요.": "Production can be completed only after Inspection is done.",
    "미완료가 있어요": "Some drawings are not finished",
    "미완료가 있어요 — {left}": "Not finished yet — {left}",
    "{part} {n}장": ("{part} {n} drawing", "{part} {n} drawings"),
    "도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.": "There is no drawing — mark the steps done or tell an admin.",
    "[완료 취소]는 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can undo completion.",
    "[수정 제작]은 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can start [Rework].",
    "[제작 시작]은 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can [Start production].",
    "[제작 시작 취소]는 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can undo the start.",
    "[보류]는 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can put an order on hold.",
    "[보류 해제]는 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can clear on hold.",
    "[제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요.": "Only a lead, an admin or the inspection staff can [Complete].",
    "생산 일은 관리자와 생산팀만 할 수 있어요. 이 화면은 보기만 돼요.": "Only admins and the production team can do production work. This screen is view only.",
    "생산 화면을 볼 수 있는 사람만 확인할 수 있어요.": "Only people who can open the production screen can mark this as seen.",
    "다시 만들 도면을 골라 주세요. 화면을 새로 고친 뒤 [수정 제작]을 다시 눌러 주세요.":
        "Pick the drawings to make again. Refresh the screen, then tap [Rework] again.",
    "다시 할 공정을 골라 주세요. 화면을 새로 고친 뒤 [수정 제작]을 다시 눌러 주세요.":
        "Pick the steps to do again. Refresh the screen, then tap [Rework] again.",
    "공정 값이 올바르지 않아요.": "The step value is not valid.",
    "도면이 바뀌었어요. 화면을 다시 열어 주세요.": "The drawing changed. Open the screen again.",
    "도면이 바뀌었어요. [다시 받기]를 눌러 주세요.": "The drawing changed. Tap [Refresh].",
    "생산 단계 주문이 아니에요. [다시 받기]를 눌러 주세요.": "This order is not in production. Tap [Refresh].",
    "그사이 다른 사람이 바꿨어요. [다시 받기]를 눌러 주세요.": "Someone else changed this just now. Tap [Refresh].",
    "그 사이 이 주문이 바뀌었어요. 다시 확인해 주세요.": "This order changed in the meantime. Please check again.",
    "수정 제작을 시작했어요.": "Rework started.",
    "지금은 불량 처리를 쓸 수 없어요.": "Defect handling is off right now.",
    "불량 처리는 반장과 관리자만 할 수 있어요.": "Only a lead or an admin can resolve defects.",
    "불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요.": "Defect record not found. Tap [Refresh].",
    "처리 값이 올바르지 않아요.": "The value is not valid.",
    "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save. Tap again in a moment.",
}
