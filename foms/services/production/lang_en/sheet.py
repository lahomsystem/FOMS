"""영어 표 — 태블릿으로 연 작업 시트(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5 1단계 — PC 꼴은 한글).

여기 두는 것: 머리 줄(생산 · 상세 · 수정 제작 n회) · 도면 칸(안 내려온 글 · 도면 n / m · 앞뒤 도면 · 파일 열기 · 생산 기록) · 공정 칸 ·
바뀐 기록 보기 · 바뀐 것 칸 · 만들 것 · 특이사항 · 고객 칸(전화 · 지도 · 실측 · 시공팀) · 아래 단추 줄(보류 걸기 · 제작 시작 · 되돌리기 ·
제작 완료 · 수정 제작 · 연결 좋음), 공정 보기 줄 낱말(``lang_sheet.line_words``), [수정 제작] 고르기 창, 작업 시트 스크립트 글.

'취소'가 단추 뜻(되돌리기)인 글([제작 시작 취소] · [완료 취소])은 한글 글은 그대로 두고 영어 갈래만 '… 되돌리기' 열쇠로 부른다(뼈대 낱말
'취소' = 'Cancelled' 는 상태 낱말이다).
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    # ── 머리 줄 · 도면 칸 ───────────────────────────────────────────────
    "상세": "Details", "{n}회": "×{n}", "도면이 아직 안 내려왔어요": "The drawing has not come yet",
    "AS 도면 {i} / {n}": "AS drawing {i} / {n}", "AS 도면 {nums}": "AS drawing {nums}", "AS 내용": "AS details",
    "AS 도면도 AS 내용도 아직 없어요": "No AS drawing or AS details yet",
    "도면 {i} / {n}": "Drawing {i} / {n}", "이전 도면": "Previous drawing", "다음 도면": "Next drawing",
    "도면 전달본이 아직 없어요.": "No drawing has been sent yet.",
    "이 날 제품의 도면이 아직 없어요.": "No drawing for this day yet.", "시공일마다 도면 보기": "Drawings by install day", "생산 기록": "Production note", "파일 열기": "Open file",
    "{n}차 {md}": "Visit {n} {md}", "분할 {n}차": "Split visit {n}", "시공 끝": "Installed", "시공 전": "Not installed yet", "제작 중": "In production",
    "{md} 시공": "Install {md}", "{md} 시공 끝": "Installed {md}", "나머지 시공 끝": "the rest installed",
    "{names} 도면은 제작 완료 뒤 {md}에 바뀌었습니다.": "The drawing for {names} changed on {md}, after production was complete.",
    # ── 공정 · 바뀐 것 · 만들 것 · 고객 ──────────────────────────────────────
    "지금 여기": "Now here", "바뀐 기록 보기 ›": "View change log ›", "변경 알림": "Change alerts", "사유": "Reason",
    "총 자수 {n}": "Total {n}", "규격 정보 없음": "No size info", "특이사항": "Notes", "고객": "Customer", "전화": "Call",
    "지도": "Map", "실측": "Measured", "시공팀": "Install team",
    # ── 아래 단추 줄 ────────────────────────────────────────────────
    "도면 확정 대기": "Waiting for final drawing", "제작 시작": "Start production", "고객 컨펌 전": "Before customer confirm",
    "제작 시작 취소": "Cancel start", "— 검수까지 끝나면 눌러요": "— after Inspection", "제작 완료 취소": "Cancel complete",
    "연결 좋음": "Online", "연결 끊김": "Offline",
    # ── 공정 보기 줄 낱말(lang_sheet.line_words — 사람 이름 · 때는 그대로) ───────────
    "{when}부터 작업 중": "in progress since {when}", "도면 {x}/{n} · {left}장 미완료": "Drawings {x}/{n} · {left} left",
    "도면 {x}/{n} 완료": "Drawings {x}/{n} done", "{x}/{n} 완료": "{x}/{n} done", "기본 {n}장": "Standard {n}", "조립 없음 {n}장": "No assembly {n}",
    # ── [수정 제작] 고르기 창 ─────────────────────────────────────────────
    "다시 만들 도면을 골라 주세요": "Pick the drawings to make again", "다시 할 공정을 골라 주세요": "Pick the steps to do again",
    "다음": "Next",
    "다시 만들 도면이 없으면 [완료 취소]를 눌러 주세요.": "If nothing needs to be made again, tap [Cancel complete].",
    "다시 할 공정이 없으면 [완료 취소]를 눌러 주세요.": "If no step needs to be done again, tap [Cancel complete].",
    # ── [완료 취소] 고르기 창(같은 창 · 글만 바꿈 — 사장님 2026-12-10) ─────────────
    "완료를 취소할 도면을 골라 주세요": "Pick the drawings to cancel complete",
    "고른 도면만 검수가 미정으로 돌아가요. 안 고른 도면은 완료 그대로예요.":
        "Only the picked drawings go back to Inspection not started. The others stay done.",
    # ── 작업 시트 물음 창(tablet-domain-sheets.js — 생산 화면 영어 계정만) · 보류 · 수정 제작 · 시작 취소 사유 창(foms-reason-sheet.js) ──
    "제작을 시작할까요?": "Start production?", "제작을 완료할까요?": "Mark production complete?",
    "공정이 하나도 완료되지 않았어요. 그래도 제작 완료할까요?": "No step is done yet. Mark production complete anyway?",
    "수정 제작으로 되돌릴까요?": "Send back to rework?", "수정 제작 사유(안 적어도 돼요)": "Rework reason (optional)",
    "제작을 취소하고 제작 대기로 되돌릴까요?": "Cancel production and go back to not started?", "제작 취소 사유 (선택)": "Cancel reason (optional)",
    "완료를 취소하고 제작 중으로 되돌릴까요?": "Cancel complete and go back to in production?",
    "제작을 보류할까요?": "Put production on hold?", "보류 사유(안 적어도 돼요)": "Hold reason (optional)",
    "보류를 해제할까요?": "Release the hold?", "(사유: {reason})": "(Reason: {reason})",
    "보류 중인 주문이에요": "This order is on hold", "보류 중인 주문이에요 (사유: {reason})": "This order is on hold (Reason: {reason})",
    "보류를 해제하고 진행할까요?": "Release the hold and continue?", "보류 해제하고 진행": "Release hold and continue",
    "사유 입력": "Enter a reason", "상세 사유 (선택)": "Details (optional)", "사유 선택": "Pick a reason",
    "필요하면 자세한 내용을 적어 주세요": "Add details if needed", "사유를 먼저 선택하세요.": "Pick a reason first.", "사유를 입력하세요.": "Please enter a reason.",
    # ── 도면 마감 알림 줄(lang_sheet.alert_words — 때 숫자 그대로) · 바뀐 기록 줄 낱말(sheet-parts.js) ──────────────
    "알림 보냄": "Alert sent", "아침 {hm}": "Morning {hm}", "저녁 {hm}": "Evening {hm}",
    # [수정 제작] 고르기 창 안내 줄(sheet-rework.js 가 L.text 로 — 자리 꼴이라 WORDS 에, 12-03 PC 조각에서 채움)
    "{parts}을 다시 해요.": "Redo {parts}.", "{parts}를 다시 해요.": "Redo {parts}.", "그 공정만 미완료로 돌아가요.": "Only the chosen steps go back to not done.",
    "도면 {list}번({n}장)을 다시 만들어요.": ("Remake drawing {list} ({n} drawing).", "Remake drawings {list} ({n} drawings)."),
    "{parts}가 모두 미정으로 돌아가요.": "{parts} all go back to To do.",
    # 작업 시트 경고 창(tablet-domain-sheets.js — 생산 화면 영어 계정만)
    "사유 입력 창을 불러오지 못했어요.": "Could not open the reason box.", "새로고침한 뒤 다시 시도해 주세요.": "Refresh and try again.",
}

#: 작업 시트 스크립트(foms-production-sheet-page.js · -sheet-parts.js · -sheet-rework.js · -sheet-factory.js).
SCRIPT: dict[str, object] = {
    "서버 응답을 읽지 못했어요.": "Could not read the server answer.",
    "연결 좋음": "Online", "연결 끊김": "Offline", "저장됨 {hm}": "Saved {hm}", "지금 여기": "Now here",
    "도면 {i} / {n}": "Drawing {i} / {n}", "도면": "Drawing",
    "공정 {n}칸({steps})을 모두 끝내야 제작 완료를 누를 수 있어요.": "Finish all {n} steps ({steps}) before you tap Complete.",
    "남은 공정: {steps}": "Steps left: {steps}",
    "{part} 완료했어요": "{part} marked done",
    "알리는 중…": "Sending…", "불량을 알렸어요": "Defect sent", "최근 불량": "Last defect",
    "공정은 도면에서 작업해요": "Steps are finished on the drawings",
    "검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: {steps})":
        "Production can be completed only after Inspection is done. (Steps left: {steps})",
    "미완료가 있어요 — {left}": "Not finished yet — {left}", "{part} {n}장": ("{part} {n} drawing", "{part} {n} drawings"),
    "아직 기록이 없어요.": "No records yet.", "불러오는 중…": "Loading…", "기록을 못 불러왔어요. 다시 눌러 주세요.": "Could not load the records. Tap again.",
    "닫기": "Close", "제작 완료 취소": "Cancel complete", "제작 시작했어요": "Production started",
    "제작 완료 취소했어요": "Complete cancelled", "제작 시작 취소했어요": "Production start cancelled", "보류했어요": "Order put on hold",
    "보류 해제했어요": "Hold released",
    "{name}에게 바뀜": "Changed to {name}", "바뀜": "Changed", "도면 모두 완료": "All drawings done",
    "도면 미완료 — 완료 취소 처리": "Drawings not done — done cancelled", "{name} 시작 취소했어요": "{name}'s start cancelled",
    "{name} 대신": "for {name}", "시작함": "started", "같이 작업함": "joined", "기본": "Standard", "완료함": "done",
    "완료 취소함": "done cancelled", "시작 취소함": "start cancelled", "도면 없음": "No drawing", "도면 {no}/{n}": "Drawing {no}/{n}",
    "취소된 도면": "Cancelled drawing", "옛 도면": "Old drawing", "공정 칸": "Step box",
}
