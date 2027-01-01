"""여러 생산 화면이 함께 쓰는 낱말의 영어 표."""

from __future__ import annotations

#: 어디서나 같은 영어로 써야 하는 뼈대 낱말. 번역에 쓰는 표가 아니라 시험의 기준이다.
#: 열쇠에 이 한글이 낱말째 들어 있으면 그 영어 값에도 이 영어가 들어 있어야 한다(대소문자와 복수 's'는 무시).
CORE: dict[str, str] = {
    "재단": "Cutting", "엣지": "Edging", "조립": "Assembly", "검수": "Inspection",
    "시공": "Install", "상차": "Loading", "출고": "Shipping", "출고일": "Ship date", "희망": "Wish",
    "도면": "Drawing", "불량": "Defect", "완료": "Done", "작업 중": "In progress", "미정": "To do",
    "보류": "On hold", "취소": "Cancelled", "수정 제작": "Rework", "늦음": "Late", "빠듯": "Tight",
    "반장": "Lead", "제작 완료": "Complete",
}

#: '하는 일'로 쓰일 때의 영어. 단추 · 물음 · 거절 글의 '취소'는 'Cancel', 상태 글은 'Cancelled' 다. 시험은 둘 중 하나면 받는다.
CORE_ACTIONS: dict[str, str] = {"취소": "Cancel", "보류": "Hold"}

#: 도면 카드의 좁은 줄에서 쓰는 줄인 공정 이름. 머리글 '카드 줄: '(lang.CARD_SCOPE)이 붙은 열쇠에만 허용한다.
CORE_SHORT: dict[str, str] = {"재단": "Cut", "엣지": "Edge", "조립": "Asm", "검수": "Insp"}

#: 왼쪽 날짜 띠에서 쓰는 줄인 낱말. 머리글 '띠 칸: '(lang.STRIP_SCOPE)이 붙은 열쇠에만 허용한다.
CORE_STRIP: dict[str, str] = {"도면": "Dwg"}

#: 위쪽 화면 탭에서 쓰는 줄인 낱말. 머리글 '탭 줄: '(lang.TAB_SCOPE)이 붙은 열쇠에만 허용한다.
CORE_TAB: dict[str, str] = {"작업 중": "Working"}

WORDS: dict[str, str | tuple[str, str]] = {
    # 공정 이름 · 상태
    "재단": "Cutting", "엣지": "Edging", "조립": "Assembly", "검수": "Inspection",
    "완료": "Done", "작업 중": "In progress", "미정": "To do", "보류": "On hold", "취소": "Cancelled",
    "수정 제작": "Rework", "제작 완료": "Complete", "늦음": "Late", "빠듯": "Tight", "반장": "Lead", "바뀜": "Changed",
    # 날의 종류 · 출고
    "시공": "Install", "상차": "Loading", "출고": "Shipping", "희망": "Wish", "희망일": "Wish date",
    # 단계 큰 글
    "제작 대기": "Not started", "도면 기다림": "Waiting for drawing", "컨펌 기다림": "Waiting for confirm",
    "검수 완료": "Inspection done", "실측 전": "Not measured",
    "{part} 작업 중": "{part} in progress", "{part} 미정": "{part} · To do",
    # 요일 · 날 말. 날짜 숫자는 한글 화면과 같다
    "월": "Mon", "화": "Tue", "수": "Wed", "목": "Thu", "금": "Fri", "토": "Sat", "일": "Sun",
    "{wd}요일": "{wd}",
    "오늘": "Today", "내일": "Tomorrow", "어제": "Yesterday",
    "{n}일 지남": ("{n} day ago", "{n} days ago"),
    # 위 줄 · 탭
    "생산": "Production", "화면": "Screens", "날짜": "Dates", "내 공정": "My work", "남은 공정": "Steps left",
    # 불량 탭이 더해져도 태블릿과 작은 PC 에서 위 줄이 한 줄에 들어가도록 줄인 탭 글
    "탭 줄: 작업 중": "Working", "탭 줄: 남은 공정": "Steps",
    "바뀐 것": "Changes", "불량": "Defects", "찾기": "Search", "방금 받음": "Updated", "알림": "Notifications",
    "소리 켜기": "Turn on", "소리 켬": "Sound on", "소리 꺼짐": "Sound off",  # 스피커 그림 옆에 서는 글이라 짧게 쓴다
    "글자": "Text", "글자 크기": "Text size", "글자 작게": "Smaller text", "글자 크게": "Larger text",
    "글자 크기 — 누르면 100%": "Text size — tap for 100%", "다시 받기": "Refresh", "언어": "Language",
    # [한 | EN] 저장 API 의 거절 글
    "생산 화면을 볼 수 있는 직원만 바꿀 수 있어요.": "Only staff who can open the production screen can change this.",
    "언어는 한글(ko) 또는 영어(en)만 고를 수 있어요.": "Pick Korean (ko) or English (en).",
    "언어를 저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save the language. Tap again in a moment.",
    "연결이 끊겼어요. 보이는 것은 {at}에 받은 것이에요.": "Connection lost. This screen was updated at {at}.",
    # 칸 아래 이름(part_holders)
    "{name} 작업 중": "{name} · In progress", "다른 사람": "Someone else", "담당 {name}": "Owner: {name}",
    "함께 완료한 사람 {names}": "Also done by {names}", "함께 하는 사람 {names}": "Working with {names}",
    "외 {n}": "+{n}", "{name}에서 바뀜": "Taken over from {name}", "어제부터": "Since yesterday", "{md}부터": "Since {md}",
    "{n}장 미완료": "{n} left",
    # 담당 머리말 · 품목 · 도면 수
    "도면 {names}": "Drawing {names}", "영업 {name}": "Sales {name}", "발주": "Partner", "영업": "Sales",
    "품목 없음": "No item", "도면 {n}장": ("{n} drawing", "{n} drawings"), "도면 없음": "No drawing",
    "AS 도면 {n}장": ("{n} AS drawing", "{n} AS drawings"), "AS 도면 없음": "No AS drawing",
    "{n}장": ("{n} drawing", "{n} drawings"),
    # 품목 취소 표(item_cancel_tag)
    "{name} 취소": "{name} cancelled", "{name} 외 {n} 취소": "{name} +{n} cancelled", "취소 {n}": "Cancelled {n}",
    # 바뀐 것 머리 글(production_change_alerts 의 label). 뒤 글은 적힌 그대로 둔다
    "시공일 변경": "Install date changed", "도면 재전달": "Drawing sent again", "도면 바뀜(바로 반영)": "Drawing changed (live)",
    "도면 수정 요청": "Drawing fix request", "공장 바뀜": "Factory changed", "도면 수정 중": "Drawing being fixed",
    "도면 수정 취소": "Drawing fix cancelled", "도면 수정 요청 반려": "Drawing fix request rejected", "품목 취소": "Item cancelled",
    # 늦음 · 빠듯 줄(late_rule). 낱말 차례가 달라 문장째 옮긴다
    "{level} — {when}, 아직 {where}": "{level} — {when}, {where}",
    "늦음 — 도면 마감 {n}일 지남": ("Late — drawing deadline {n} day ago", "Late — drawing deadline {n} days ago"),
    "빠듯 — 도면 마감 {when}": "Tight — drawing deadline {when}",
    "{rel} {word}": "{word} {rel}", "{word} {rel}": "{word} {rel}",
    "시작 전": "not started yet", "시작 전 보류": "on hold before start", "{part}에서 보류": "on hold at {part}",
    "{part} 단계": "still at {part}", "제작 완료 전": "not complete yet",
    "희망 {rel} {md}": "wish date {rel} {md}", "희망 {md}, {rel}": "wish date {md}, {rel}", "희망 {md}": "Wish {md}",
}

#: 화면 스크립트가 쓰는 글. 영어 계정일 때만 data-foms-prod-words 로 싣는다.
SCRIPT: dict[str, str | tuple[str, str]] = {
    "방금 받음": "Updated",
    "{n}분 전에 받음": "{n} min ago",  # 위 줄이 한 줄에 들어가도록 짧은 단위를 쓴다
    "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.": "Connection lost. Tap again once you are back online.",
    "응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.": "No response. Check the Wi-Fi and tap again.",
    "생산 기록을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not load the production note. Tap again in a moment.",
    "그림을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not load the picture. Tap again in a moment.",
    "도면이 바뀌었어요. 새 도면을 불러올게요.": "The drawing changed. Loading the new one.",
    "도면이 바뀌어서 이전 기록으로 저장했어요.": "The drawing changed, so this was saved as an old note.",
    "처리하지 못했어요": "Could not save. Try again.",
    "방금 도면 바뀜": "Drawing just changed",  # 열려 있던 작업판 카드가 새 도면으로 바뀐 표시
}
