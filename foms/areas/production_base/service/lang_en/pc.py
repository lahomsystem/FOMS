"""pc.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    # ── 제목 줄 · 보기 전용 · [고치기] ─────────────────────────────────────
    "{m}월 {d}일 ({wd})": "{m}/{d} ({wd})",  # 날짜 숫자는 한글 화면과 같다(답 256) — 요일만 영어
    "전체 {n}건": "All {n}",
    "보기 전용": "View only", "고치기": "Edit", "고치는 중": "Editing", "그만 고치기": "Stop editing",
    "고치는 중이에요 — 누르면 바로 저장돼요": "Editing — each tap saves right away",
    # ── 날짜 장 머리 · 묶음 머리 ──────────────────────────────────────────
    "{head} · 만들 것 {n} ·": "{head} · To make {n} ·", "{head} · 만들 것 {n}": "{head} · To make {n}", "만들 것 {n}": "To make {n}",
    # 장 머리에 청록 '별도 n' 조각(<span>)이 서면 그 뒤 글 조각이 '· 만들 것 n ·' 로 따로 떨어진다(별도 시공 ④ — board.py '· 도면 나온 {n}건' 과 같은 길)
    "· 만들 것 {n} ·": "· To make {n} ·", "· 만들 것 {n}": "· To make {n}",
    "· 도면이 오면 아래로 내려가요": "· Moves down when the drawing comes",
    "AS {n}": "AS {n}",  # 'AS' 묶음 머리(home_pc_day_pane — 태블릿은 T('AS') + 수)
    "시공만 {n}": "Install only {n}",  # '시공만' 묶음 머리(home_pc_day_pane — 태블릿은 T('시공만') + 수)
    # ── PC 줄 칸(pc_view — 시공일 칸 · 상태 칸 · 공정 칸 마우스 글 · 앞 공정) ─────────────
    "시공까지 일하는 날 {n}일": ("{n} work day to install", "{n} work days to install"),
    "상차까지 일하는 날 {n}일": ("{n} work day to loading", "{n} work days to loading"),
    "희망일까지 일하는 날 {n}일": ("{n} work day to wish date", "{n} work days to wish date"),
    "상차 {md}": "Loading {md}",
    "시공 {md} ({wd})": "Install {md} ({wd})", "시공 {md} ({wd}) {rel}": "Install {md} ({wd}) {rel}",
    "시공 시공일 없음": "Install: not set",  # 사장님 답 261
    "기록 없음": "No record", "{part} {x}/{n}": "{part} {x}/{n}", "제작 시작 {when}": "Started {when}",
    "{part}에서 멈춤": "Stopped at {part}", "시작 전 멈춤": "Stopped before start",
    # 공정 칸 마우스 글(part_holders._pc_tip — 카드를 쓴 파트가 미완료일 때). 꼴째 둔다 — 없으면 '{name} 작업 중'의 이름 자리가 앞 조각
    # ("엣지 0/2 · 2장 미완료 · 기타")까지 삼킨다. 뒤에 붙는 글(담당 바뀜 · 함께 하는 사람)은 {more} 가 조각마다 바꾼다.
    "{part} {x}/{n} · {m}장 미완료 · {name} 작업 중": "{part} {x}/{n} · {m} left · {name} · In progress",
    "{part} {x}/{n} · {m}장 미완료 · {name} 작업 중 · {more}": "{part} {x}/{n} · {m} left · {name} · In progress · {more}",
    "{part} {x}/{n} · {m}장 미완료 · 담당 미정": "{part} {x}/{n} · {m} left · To do (no owner)",
    "{name}에서 바뀜 {hm}": "Taken over from {name} {hm}",  # 오늘 바뀐 것(handed_text — 시각 붙음)
    # ── '남은 공정' 머리 글 · 공정 줄 머리 ──────────────────────────────────
    "건": "",  # "제작 대기 <b>3</b>건" 숫자 뒤 단위 — 영어는 숫자만(탭 숫자와 같은 결)
    "건 · 도면 마감 지난 주문": " · Drawing deadline passed", "건 · 검수까지 끝난 것": " · Done through Inspection",
    "건 — 시작과 제작 완료는 작업 시트에서 눌러요.": " — Start and Complete are on the work sheet.",
    "{part}에 와 있는 것 {n}건": ("{n} order at {part}", "{n} orders at {part}"), "출고일 빠른 순": "Earliest ship date first",
    "· 펼침": "· Open",
    # ── 도면 목록 창 · 바뀐 기록 ───────────────────────────────────────────
    "바뀐 기록": "Change history",
    "도면 {x}/{n} 크게 보기": "Drawing {x}/{n} · View large", "{what} 크게 보기": "{what} · View large",
    # ── PC 로 연 작업 시트 머리 시공일(sheet.html pc_sheet_due) ──────────────────
    "시공 {md} ({wd}) ·": "Install {md} ({wd}) ·", "· 외 {n}": "· +{n}",
}
