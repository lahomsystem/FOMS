"""영어 표 — 생산 현장 알람(설계서 ``docs/specs/2026-12-03-production-english-floor-alarm_SPEC.md`` §3 · §4, 사장님 답 257 · 270 · 271).

알람은 받는 사람마다 알림 줄이 하나라, 만드는 순간 그 줄 주인의 언어로 짓는다(``floor_alarm_text`` 의 글 함수가 ``lang`` 을 받는다).
한글은 이 표를 보지 않는다 — 한글 알람은 지금 함수가 내는 글과 글자까지 같다. 열쇠의 한글은 그 글을 가리키는 이름일 뿐이다
(토씨 '이 · 로'가 든 열쇠도 영어 값에는 토씨가 없다). 글 안의 사람 글(손님 · 직원 이름 · 보류 사유 · 공장 이름)은 자리로 들어와 한글 그대로.

아래 '화면' 묶음은 전체 화면 알람 · 띠의 단추 · 안내 글(공용 긴급 창 조각이 그린 글 — ``foms-floor-alarm.js`` 가 생산 현장 알람 종류 +
영어 계정일 때만 같은 표로 바꾼다. 다른 긴급 알림은 그대로).
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 담당 변경(#1 받은 사람 · #2 원래 담당) ─────────────────────────────
    "{name}이 {part} 담당을 당신으로 변경했어요": "{name} changed the {part} owner to you",
    "{name}이 {part} 담당을 {to}로 변경했어요": "{name} changed the {part} owner to {to}",
    "{name}이 {part} 담당을 가져갔어요": "{name} took over {part}",
    "[확인]을 누르면 그 주문 도면 칸으로 가요.": "Tap OK to open that drawing.",
    "하던 작업은 멈춰 주세요.": "Please stop your work on it.",
    "담당자가": "Someone",  # 누른 사람 이름이 빈 알람(한글 '담당자가')
    # ── 멈추세요 다섯(#5 · #7 · #8 · #10 · #11) ───────────────────────────
    "멈추세요 — 도면이 바뀌었어요": "Stop — the drawing changed",
    "도면팀 {name}": "{name} (drawing team)",
    "{name}이 새 도면을 보냈어요. 새 도면을 보고 다시 시작해 주세요.": "{name} sent a new drawing. Check it and start again.",
    "멈추세요 — 도면을 고치는 중이에요": "Stop — the drawing is being fixed",
    "{name}이 고치고 있어요.": "{name} is fixing it.",
    "{name}이 도면 수정을 요청했어요.": "{name} asked for a drawing fix.",
    "새 도면이 오면 알려 드려요.": "You will get an alert when the new drawing comes.",
    "멈추세요 — 보류됐어요": "Stop — this order is on hold",
    "멈추세요 — 일부 제품이 보류됐어요": "Stop — some items are on hold",
    "일부 제품이 보류됐어요": "Some items are on hold",
    "보류한 제품: {items}.": "Items on hold: {items}.",
    "{name}이 보류했어요.": "{name} put it on hold.",
    "사유: {reason}": "Reason: {reason}",
    "멈추세요 — 품목이 취소됐어요": "Stop — an item was cancelled",
    "어느 품목인지 반장에게 확인해 주세요.": "Ask the lead which item it is.",
    "멈추세요 — 주문이 취소됐어요": "Stop — the order was cancelled",
    "더 만들지 말고 반장에게 알려 주세요.": "Do not make any more. Tell the lead.",
    "멈추세요 — {factory}로 옮겨졌어요": "Stop — moved to {factory}",
    "{factory}에서 작업하는 도면이에요.": "This drawing is made at {factory}.",
    # ── 멈춤 알람의 완료한 사람 · 반장 몫(2026-12-09 사장님 결정 — 받는 사람을 넓히며 그 자리에 맞는 말) ──────
    "완료한 도면이 바뀌었어요": "A drawing you finished changed",
    "{name}이 새 도면을 보냈어요. 만든 것이 새 도면과 맞는지 확인해 주세요.": "{name} sent a new drawing. Check that what you made matches it.",
    "도면이 바뀌었어요": "The drawing changed",
    "{name}이 새 도면을 보냈어요. 새 도면으로 작업하도록 챙겨 주세요.": "{name} sent a new drawing. Make sure the work follows it.",
    "완료한 도면을 고치는 중이에요": "A drawing you finished is being fixed",
    "도면을 고치는 중이에요": "The drawing is being fixed",
    "주문이 보류됐어요": "This order is on hold",
    "주문이 취소됐어요": "The order was cancelled",
    "이미 만든 것은 반장에게 알려 주세요.": "Tell the lead about anything already made.",
    "더 만들지 않도록 챙겨 주세요.": "Make sure no more is made.",
    "품목이 취소됐어요": "An item was cancelled",
    "어느 품목인지 주문 화면에서 확인해 주세요.": "Check the order screen to see which item.",
    "{factory}로 옮겨졌어요": "Moved to {factory}",
    # ── 띠(#3 · #4 · #6 · #9 · #12 ~ #16 · #20 · #21) ──────────────────────
    "{name}이 {part} 시작을 취소했어요": "{name} cancelled the {part} start",
    "{name}이 {part} 완료를 취소했어요 — 다시 봐 주세요": "{name} cancelled {part} done — please check it again",
    "도면이 바뀌었어요 — 완료한 도면을 다시 봐 주세요": "The drawing changed — check the drawing you finished again",
    "보류가 풀렸어요 — 다시 작업하세요": "Hold released — start working again",
    "보류가 풀린 제품: {items}": "Released items: {items}",
    "시공일이 당겨졌어요": "The install date moved earlier",
    "남은 공정: {steps}": "Steps left: {steps}",
    "{name}이 불량을 알렸어요": "{name} reported a defect",
    "{name}이 수정 제작으로 되돌렸어요": "{name} sent it back for rework",
    "도면 수정 요청이 반려됐어요 — 그대로 작업하세요": "The drawing fix request was turned down — keep working as it is",
    "새 도면이 왔어요 — 다시 시작할 수 있어요": "A new drawing came — you can start again",
    "도면 수정이 취소됐어요 — 다시 작업하세요": "The drawing fix was cancelled — start working again",
    "오늘 나가는 주문 {n}건이 아직 안 끝났어요": ("{n} order shipping today is not finished yet",
                                         "{n} orders shipping today are not finished yet"),
    # ── 화면 — 전체 화면 알람 · 띠(공용 긴급 창 조각의 글, 생산 현장 알람 + 영어 계정만) ──────────────
    "사이렌 소리 켜기·시험": "Siren on · test",
    "긴급 {n}건 중 1": "Urgent: 1 of {n}",
    "보낸 사람: {name}": "From: {name}",
    "긴급 알림": "Urgent alert",
    "상세 내용은 알림 패널을 확인하세요.": "See the alert list for details.",
    "쓰던 내용이 아직 저장되지 않았어요.": "Your work is not saved yet.",
    "지금 이동하면 쓰던 내용이 사라져요. 알림 온 주문은 나중에 종 모양 알림 목록에서 열 수 있어요.":
        "If you leave now, you will lose it. You can open this order later from the bell list.",
    "저장하지 않고 이동": "Leave without saving",
    "계속 쓰기": "Keep writing",
    "로그인이 풀렸습니다. 다시 로그인해 주세요.": "You were logged out. Please log in again.",
    "확인 처리에 실패했습니다. 다시 눌러 주세요.": "Could not save OK. Tap again.",
    "확인 처리 중 오류가 났습니다. 인터넷 연결을 확인하고 다시 눌러 주세요.": "Something went wrong. Check the internet and tap again.",
    # 소리 안내(urgent-sound.js — 긴급 창 안 한 줄)
    "소리 켜기·시험을 눌러 사이렌과 기기 음량을 확인해 주세요.": "Tap Siren on · test to check the siren and the device volume.",
    "사이렌 준비됨": "Siren ready", "탭 음소거와 기기 음량을 확인해 주세요.": "Check the tab mute and the device volume.",
    "시험 재생 완료": "Test sound done", "소리가 들리는지 확인해 주세요.": "Check that you can hear it.",
    "사이렌 재생 완료": "Siren done", "긴급 알림은 확인할 때까지 남아 있어요.": "The urgent alert stays until you tap OK.",
    "사이렌 재생 중": "Siren playing", "기기에서 소리가 들리는지 확인해 주세요.": "Check that the device makes sound.",
    "사이렌 소리를 켜려면 소리 켜기·시험을 눌러 주세요.": "To turn on the siren, tap Siren on · test.",
    "사이렌을 재생하지 못했어요.": "Could not play the siren.", "소리 켜기·시험을 다시 눌러 주세요.": "Tap Siren on · test again.",
    "이 브라우저는 사이렌 소리를 지원하지 않아요.": "This browser cannot play the siren.",
    "소리가 차단됐어요.": "Sound is blocked.", "브라우저 소리 권한을 확인해 주세요.": "Check the browser sound permission.",
    "소리를 켜지 못했어요.": "Could not turn on sound.",
    "소리를 껐어요": "Sound off", "화면을 새로 읽으면 다시 켜져요.": "It turns on again when you reload the screen.",
}
