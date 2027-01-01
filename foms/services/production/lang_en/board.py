"""영어 표 — 태블릿 도면 판 · 작업 중 · 내 공정과 그 창(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5 1단계).

여기 두는 것: 도면 카드(시공일 표 · 바뀜 표 · 다른 파트 줄 · 단추 · 막힌 칸 · 이름 줄) · 판 머리(파트 · 공장 고르기 · 탭 · 일괄 [기본] ·
아침 칩) · 작업 중(사람 묶음 · 미정 단추) · 내 공정(띠 · 날짜 · 주문 묶음 · 오늘 끝낸 것) · 확인 창(제목 · 줄 · 단추 · 고르기 · 안내) ·
담당 주기 창 · 도면 수정 요청 창 · 크게 보기 · 펜 도구 · 누른 뒤 알림 · 서버 거절 글(part_mark_rules · part_mark_gates · 파트 API).

이 화면들의 글은 틀 · 스크립트가 원문 한글 그대로 그리고 화면에 그려진 글 조각을 통째 바꾼다(``lang.tr_html`` · ``FomsProdLang.tree`` —
도면 판 틀을 단언하는 기존 시험이 많아 원문을 두 번 적지 않으려고). 그래서 열쇠는 **화면에 보이는 꼴 그대로**다:

* 자리 ``{part}`` = 공정 이름(재단 · 엣지 · 조립 · 검수), ``{parts}`` = 공정 이름 줄("엣지 · 조립"), ``{n}`` · ``{x}`` = 수, ``{md}`` = 12/3,
  ``{wd}`` = 요일, ``{f}`` = 공장 번호. 사람 글 자리(``{name}`` · ``{who}`` · ``{names}`` · ``{item}`` · ``{reason}`` · ``{at}`` —
  ``lang.HUMAN_SLOTS``)는 값을 안 바꾼다(이름이 '취소'여도 그대로). 그 밖 아무 글 자리(``{what}`` · ``{why}`` · ``{since}`` …)는 우리 글이라 바꾼다.
* 두 문장 글 · ' · ' 로 이은 글은 문장 · 조각마다 따로 찾는다(``lang._find``) — 열쇠는 문장 하나씩.
* 이름 뒤 토씨(이/가 · 은/는 · 으로/로 · 과/와)는 두 꼴을 다 적는다 — 아래 ``<이/가>`` 꼴을 :func:`_both` 가 둘로 편다.

여러 화면이 같이 쓰는 낱말(공정 · 상태 · 요일 · 위 줄)은 ``common.py``, 날짜 탭은 ``date.py``.
"""

from __future__ import annotations

import itertools
import re

_PAIR = re.compile(r"<([^/<>]+)/([^/<>]+)>")


def _both(table: dict[str, object]) -> dict[str, object]:
    """``<이/가>`` 토씨 짝을 두 꼴 열쇠로 편다(같은 영어). 짝이 여럿이면 모든 짝 맞춤."""
    out: dict[str, object] = {}
    for key, value in table.items():
        pairs = _PAIR.findall(key)
        for pick in itertools.product(*pairs):
            it = iter(pick)
            out[_PAIR.sub(lambda _m: next(it), key)] = value
    return out


#: '바뀐 것' 이름(change_tag.CHANGE_TAG_NOUNS) — 카드 빨간 표 "도면 · 시공일 바뀜"은 이름이 바뀐 차례대로 이어진다.
_NOUNS = {"시공일": "Install date", "도면": "Drawing", "공장": "Factory"}

WORDS: dict[str, object] = {
    # ── 판 머리 · 탭 · 고르기 ─────────────────────────────────────────
    "파트 고르기": "Pick a part", "공장 고르기": "Pick a factory", "{f}공장": "Factory {f}", "칸": "Tabs",
    "전체": "All", "전체 도면": "All drawings", "남은 도면": "Drawings left", "내 작업": "Mine", "모두": "All", "보기": "View",
    "장": "",  # "안 본 도면 <b>3</b>장" 숫자 뒤 단위 — 영어는 숫자만(탭 숫자와 같은 결, 시안 'In progress 4')
    "안 본 도면": "Unseen drawings", "미정 도면": "Drawings to do",
    "안 본 도면 없어요": "No unseen drawings", "미정 도면 없어요": "No drawings to do",
    "도면 나온 {n}건": ("{n} order with drawings", "{n} orders with drawings"),
    "{head} · 도면 나온 {n}건": ("{head} · {n} order with drawings", "{head} · {n} orders with drawings"),  # 날짜 탭 '{label} {n}건'보다 먼저
    # 장 머리에 청록 '별도 n' 조각(<span>)이 서면 그 뒤 글 조각이 '· 도면 나온 n건'으로 갈린다(별도 시공 ④)
    "· 도면 나온 {n}건": ("· {n} order with drawings", "· {n} orders with drawings"),
    "도면·컨펌 기다림 {n}": "Waiting for drawing or confirm {n}", "· 도면이 오면 여기 나와요": "· Shows here when the drawing comes",
    "아직 확정 도면이 없어요.": "No confirmed drawing yet.", "이 날은 만들 도면이 없어요.": "No drawings to make on this day.",
    "{n}장이 더 있어요. [찾기]에서 손님 이름으로 찾아 주세요.": ("{n} more drawing. Use [Search] with the customer name.",
                                                   "{n} more drawings. Use [Search] with the customer name."),
    "제작 완료 {n}": "Complete {n}", "파트 일이 끝난 주문": "Part work finished",
    "도면은 태블릿에서 보여요.": "Drawings show on the tablet.", "도면은 태블릿을 가로로 두면 보여요.": "Turn the tablet sideways to see drawings.",
    "{f}공장 작업": "Factory {f} work",
    "{f}공장 작업 {n}장": ("Factory {f} work · {n} drawing", "Factory {f} work · {n} drawings"),
    "{f}공장에서 작업하는 도면이에요.": "This drawing is made at Factory {f}.",
    "{f}공장에 미완료가 있어요 — {parts}": "Factory {f} has work not done — {parts}",
    # 아침 칩(part_screen.morning_chip — 출고일마다 몇 장)
    "어제부터 내 작업": "Mine since yesterday",
    "어제부터 내 작업 {n}장": ("Mine since yesterday · {n} drawing", "Mine since yesterday · {n} drawings"),
    "출고 {md} ({wd})": "Shipping {md} ({wd})",
    "출고 {md} ({wd}) {n}장": ("Shipping {md} ({wd}) · {n} drawing", "Shipping {md} ({wd}) · {n} drawings"),
    "출고 {md} ({wd}) {part} {n}장": ("Shipping {md} ({wd}) · {part} {n} drawing", "Shipping {md} ({wd}) · {part} {n} drawings"),
    "출고일 없음 {n}장": ("No ship date · {n} drawing", "No ship date · {n} drawings"),
    "출고일 없음 {part} {n}장": ("No ship date · {part} {n} drawing", "No ship date · {part} {n} drawings"),
    "출고 {md} ({wd}) 보기": "View shipping {md} ({wd})", "출고 {md} ({wd}) {part} 보기": "View shipping {md} ({wd}) {part}",
    "출고일 없음 보기": "View no ship date", "출고일 없음 {part} 보기": "View no ship date {part}",
    # ── 카드: 시공일 표 · 바뀜 표 · 품목 · 그림 ──────────────────────────
    "{md} ({wd})": "{md} ({wd})", "내일 {md} ({wd})": "Tomorrow {md} ({wd})", "오늘 {md} ({wd})": "Today {md} ({wd})",
    "어제 {md} ({wd})": "Yesterday {md} ({wd})", "{md} 출고": "Shipping {md}",
    **{" · ".join(ko) + " 바뀜": " · ".join(_NOUNS[k] for k in ko) + " changed"
       for size in (1, 2, 3) for ko in itertools.permutations(_NOUNS, size)},
    "파일": "File", "파일 열기": "Open file", "생산 기록": "Production note", "그림을 못 불러왔어요": "Could not load the picture",
    "같은 색 {n}장": "Same color ×{n}", "색은 도면에서 확인해 주세요": "Check the color on the drawing",
    "도면 {x}": "Drawing {x}", "도면 {no}/{n}": "Drawing {no}/{n}",  # 카드 장 번호(몇째 장) — 날짜 탭 '도면 {x}/{n}'(내려온 수)과 자리 이름으로 가른다
    "도면 {no}/{n} · 생산 기록": "Drawing {no}/{n} · Production note",
    "{item} · {day} 출고": "{item} · Shipping {day}", "· {day} 출고": "· Shipping {day}",  # 크게 보기 머리 작은 글(품목 · 카드 시공일 글 + 출고)
    "{name} 도면 {x}/{n} 크게 보기": "{name} · Drawing {x}/{n} · View large",
    "{name} #{x} 작업 시트 열기 · {what}": "{name} #{x} · Open work sheet · {what}",  # {what} = 장 번호(영어 틀은 이미 영어) · '도면 없음'
    "옛 도면으로 {what}": "Old drawing: {what}", "옛 도면은 {what}": "Old drawing: {what}", "옛 도면 {what}": "Old drawing: {what}",
    "바뀐 도면": "Changed drawing", "작업 멈춤": "Work stopped", "{part} 중({name})": "{part} · In progress ({name})",
    "{part} 완료({name})": "{part} done ({name})", "기본({name})": "Standard ({name})", "조립 없음({name})": "No assembly ({name})",
    "작업 멈춤({name})": "Work stopped ({name})",
    "도면이 바뀌었어요 — 다시 시작": "The drawing changed — start again",
    # ── 카드 좁은 줄(시공일 줄 · 작은 공정 줄) 전용 — 머리 '카드 줄: '(lang.CARD_SCOPE, 틀 거르개 tr_card)가 붙은 열쇠가 먼저 맞는다.
    #    사장님 답 262 "나 · 공정 이름만 줄임"(영어 카드 키 = 한글 카드 키). 카드 밖 · 읽기 글 칸은 위 보통 열쇠(Cutting · Tomorrow) 그대로 ──
    "카드 줄: 재단": "Cut", "카드 줄: 엣지": "Edge", "카드 줄: 조립": "Asm", "카드 줄: 검수": "Insp",
    "카드 줄: 내일 {md} ({wd})": "Tom. {md} ({wd})", "카드 줄: 내일": "Tom.", "카드 줄: 시공일 바뀜": "Changed",
    "카드 줄: Loading": "Load",  # 같은 줄 상차 표도 같은 결(답 262) — 틀이 T('상차')로 그린 영어를 카드 줄에서만 "Load 12/4 Tom."
    # ── 카드: 단추 · 칸 ───────────────────────────────────────────────
    "{part} 시작": "Start {part}", "{part} 완료": "{part} done", "{part} 시작 취소": "Cancel {part} start",
    "{part} 완료 취소": "Cancel {part} done", "{part} 같이 작업": "Join {part}", "같이 작업": "Join",
    "{part} 완료 · {name}": "{part} done · {name}", "{part} {x}/{n} 완료": "{part} {x}/{n} done",
    "{name} 작업 중 · {at}": "{name} · In progress · {at}",
    "기본": "Standard", "기본 취소": "Cancel standard", "기본 · {name}": "Standard · {name}",
    "조립 없음": "No assembly", "조립 없음 취소": "Cancel no assembly", "조립 없음 · {name}": "No assembly · {name}",
    # 재단은 기본과 작업이 한 장에 같이 있을 수 있다(2026-12-23)
    "기본 {name}": "Standard {name}", "· 기본": "· Standard", "기본 {name} · {since}": "Standard {name} · {since}",
    "작업 시트에서 완료": "Done on work sheet", "다른 사람 작업 중": "Someone else · In progress",
    "{name} 외 {n} 작업 중": "{name} +{n} · In progress",
    "보류 · {reason}": "On hold · {reason}", "{parts} 미완료": "Not done: {parts}",
    "{name}과 같이": "With {name}", "{name}와 같이": "With {name}", "{name} 완료": "{name} done",
    # ── 작업 중 · 내 공정 ─────────────────────────────────────────────
    "· {part} {n}장": ("· {part} {n} drawing", "· {part} {n} drawings"), "{part} {n}장": ("{part} {n} drawing", "{part} {n} drawings"),
    "{part} 미정 {n}장 ›": "{part} · To do {n} ›", "지금 작업 중인 도면이 없어요.": "No drawings in progress now.",
    "내가 담은 도면": "Drawings I took", "모든 날": "All days", "오늘 끝낸 것": "Done today",
    "{wd} · {rel}": "{wd} · {rel}", "{md} ({wd}) 시공": "{md} ({wd}) Install", "내일 {md} ({wd}) 시공": "Tomorrow {md} ({wd}) Install",
    "오늘 {md} ({wd}) 시공": "Today {md} ({wd}) Install", "· {n}장": ("· {n} drawing", "· {n} drawings"),
    "담은 도면이 없어요. 날짜 탭에서 [{part} 시작]을 누르면 여기에 모여요.":
        "No drawings taken. Tap [Start {part}] on the Dates tab and they gather here.",
    # ── 확인 창 · 담당 주기 창(home_parts_overlays · parts-modal · parts-crew · parts-give) ──────
    "확인": "OK", "닫기": "Close", "‹ 닫기": "‹ Close", "나중에": "Later", "고르기": "Pick", "다음": "Next", "취소": "Cancelled",
    "제작 완료도 같이": "Complete the order too", "이미 끝난 작업이면 바로 완료": "Already finished? Mark done now",
    "{part} 시작할까요?": "Start {part}?", "{part} 완료할까요?": "Mark {part} done?", "{part} 시작을 취소할까요?": "Cancel {part} start?",
    "{name} {part} 시작을 취소할까요?": "Cancel {name}'s {part} start?", "{part} 완료를 취소할까요?": "Cancel {part} done?",
    "{part} 같이 작업할까요?": "Join {part}?", "기본으로 처리할까요?": "Mark as standard?", "조립할 것이 없는 도면인가요?": "Nothing to assemble on this drawing?",
    "기본을 취소할까요?": "Cancel standard?", "조립 없음을 취소할까요?": "Cancel no assembly?",
    "{n}장을 기본으로 할까요?": ("Mark {n} drawing as standard?", "Mark {n} drawings as standard?"),
    "{n}장을 조립 없음으로 할까요?": ("Mark {n} drawing as no assembly?", "Mark {n} drawings as no assembly?"),
    "{n}장 기본으로": ("Mark {n} drawing as standard", "Mark {n} drawings as standard"),
    "{n}장 조립 없음으로": ("Mark {n} drawing as no assembly", "Mark {n} drawings as no assembly"),
    "제작 완료할까요?": "Mark production complete?", "{f}공장 제작 완료할까요?": "Mark Factory {f} complete?",
    "{f}공장 제작 완료": "Factory {f} complete",
    "미정 → 작업 중 · {name}": "To do → In progress · {name}", "미정 → {part} 완료 · {name}": "To do → {part} done · {name}",
    "작업 중 → {part} 완료 · {name}": "In progress → {part} done · {name}", "{part} 완료 → 작업 중 · {name}": "{part} done → In progress · {name}",
    "미정 → 기본 · {name}": "To do → Standard · {name}", "미정 → 조립 없음 · {name}": "To do → No assembly · {name}",
    "기본 · {name} → {who} 작업 중": "Standard · {name} → {who} · In progress", "기본 → {name} 작업 중": "Standard → {name} · In progress",
    "{name} 작업 중 → {name} 작업 중 · 기본 {who}": "{name} · In progress → {name} · In progress · Standard {who}",
    "기본 표시는 그대로 남아요.": "The standard mark stays.",
    "기본 → 미정": "Standard → To do", "조립 없음 → 미정": "No assembly → To do", "{part} 완료 → 미정": "{part} done → To do",
    "담당 {name} → 미정": "Owner {name} → To do", "담당 {name} → 담당 {who}": "Owner {name} → Owner {who}",
    "{name} 작업 중 → {who} 작업 중": "{name} · In progress → {who} · In progress",
    "작업 중 → {part} {x}/{n} 완료 · {name}": "In progress → {part} {x}/{n} done · {name}",
    "{name} 작업 중 → {part} 완료 · {who}": "{name} · In progress → {part} done · {who}",
    "{part} 완료 → {name} 작업 중": "{part} done → {name} · In progress",
    "{part} {x}/{n} 완료 → 작업 중 · {name}": "{part} {x}/{n} done → In progress · {name}",
    "{part} {x}/{n} 완료 — {name} 완료 · {who} 작업 중": "{part} {x}/{n} done — {name} done · {who} · In progress",
    "담당 미정": "To do (no owner)", "지금: 담당 미정": "Now: To do (no owner)", "지금: {what}": "Now: {what}",
    "지금: {name} 작업 중": "Now: {name} · In progress", "지금: {part} 완료": "Now: {part} done",
    "지금: {part} 완료 · {name}": "Now: {part} done · {name}", "지금: 기본": "Now: Standard", "지금: 기본 · {name}": "Now: Standard · {name}",
    "지금: 조립 없음": "Now: No assembly", "지금: 조립 없음 · {name}": "Now: No assembly · {name}",
    "{name} {at}부터 작업 중": "{name} · In progress since {at}",
    "시작 취소": "Cancel start", "담당 바꾸기": "Change owner", "담당 바꾸기 ›": "Change owner ›", "대신 완료": "Mark done for them",
    "그 사람": "That person",  # 이름을 모를 때 이름 자리에 넣는 우리 글(part_mark_rules — lang.PLACEHOLDER_NAMES)
    "{name} 시작 취소": "Cancel {name}'s start", "누구와 바꿀지": "Who to swap with", "누구에게 줄지": "Who gets it",
    "누구와 담당을 바꿀까요?": "Who should be the new owner?", "누구에게 줄까요?": "Who should get it?", "나 ({name})": "Me ({name})",
    "받을 사람을 불러오는 중…": "Loading people…", "받을 사람을 못 불러왔어요.": "Could not load people.",
    "닫고 다시 눌러 주세요.": "Close and tap again.", "이 도면을 받을 수 있는 다른 사람이 없어요.": "No one else can take this drawing.",
    "{name} · {since} 작업 중": "{name} · {since} · In progress",  # {since} = '08:10부터' · '어제부터'(우리 글)
    "{time}부터": "Since {time}",  # 오늘 시작한 때 '08:10부터'(어제 · 날짜는 common 의 꼭 같은 열쇠 · '{md}부터'가 먼저)
    "이 주문 첫 도면이라 제작 시작도 같이 돼요.": "This is the first drawing of this order, so production starts too.",
    "저장하는 중…": "Saving…",
    "모두 완료됐어요.": "All done.", "도면 {n}장이 모두 완료됐어요.": ("The {n} drawing is done.", "All {n} drawings are done."),
    "제작 완료하면 시공 대기로 넘어가요.": "Completing moves this order to Waiting for install.",
    "마지막 도면이에요.": "This is the last drawing.",
    "이 주문에서 시작한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.":
        "This is the only started drawing in this order, so the production start is cancelled too.",
    "안내가 바뀌었어요. 읽어 보고 다시 눌러 주세요.": "The notice changed. Read it and tap again.",
    "이 주문에서 작업한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.":
        "This is the only drawing worked on in this order, so the production start is cancelled too.",
    "완료를 누른 사람은 바꿀 수 없어요.": "You cannot swap someone who tapped done.",
    "남은 사람이 모두 완료라 도면이 완료돼요.": "Everyone left is done, so the drawing is done.",
    "바꾸기 전에 {name}에게 말해 주세요.": "Tell {name} before you change it.",
    "같이 작업하면 두 사람 모두 [{part} 완료]를 눌러야 완료돼요.": "If you join, both people must tap [{part} done] to finish.",
    "같이 작업하면 모두 [{part} 완료]를 눌러야 완료돼요.": "If you join, everyone must tap [{part} done] to finish.",
    # ── 도면 수정 요청 창(drawing-request) ────────────────────────────
    "도면 수정 요청": "Drawing fix request", "어느 도면인가요?": "Which drawing?", "사유": "Reason", "꼭 적어 주세요": "Required",
    "사진 (있으면 올려 주세요 · 3장까지)": "Photos (if you have them · up to 3)", "사진 올리기": "Add photo", "요청 보내기": "Send request",
    "도면팀에 수정 요청을 보냈어요.": "Fix request sent to the drawing team.", "사유를 적어 주세요.": "Please write a reason.",
    "수정할 도면을 골라 주세요.": "Pick the drawing to fix.", "사진은 3장까지 올릴 수 있어요.": "You can add up to 3 photos.",
    "사진을 다시 올려 주세요.": "Please add the photo again.", "사진이 너무 커요.": "The photo is too big.",
    "크기를 줄여 올려 주세요.": "Make it smaller and add it again.",
    "도면 수정 요청은 반장이나 그 도면 파트 담당만 할 수 있어요.": "Only a lead or that drawing's part owner can send a drawing fix request.",
    "이미 처리된 요청이에요.": "This request is already handled.", "화면을 다시 열어 주세요.": "Open the screen again.",
    # ── 크게 보기 · 펜 도구 ──────────────────────────────────────────
    "도면": "Drawing", "원본": "Original", "기록 쓰기": "Write note", "기록 고치기": "Edit note", "크게": "Zoom", "원래대로": "Reset",
    "손가락으로 크게 보기": "Pinch to zoom", "앞 장": "Previous", "다음 장": "Next",
    "펜": "Pen", "형광펜": "Highlighter", "텍스트": "Text", "화살표": "Arrow", "지우개": "Eraser", "저장": "Save", "저장 중…": "Saving…",
    "되돌리기": "Undo", "다시 하기": "Redo", "빨강": "Red", "파랑": "Blue", "검정": "Black", "가늘게": "Thin", "보통": "Medium", "굵게": "Thick",
    "쓴 것을 버릴까요?": "Throw away what you wrote?", "저장하지 않은 기록이 사라져요.": "Notes you did not save will be lost.",
    "계속 쓰기": "Keep writing", "버리기": "Throw away", "쓰기 취소": "Cancel",  # 펜 쓰기 줄 [취소](상태 글 '취소'와 다른 꼴 — 틀이 영어일 때만 이 열쇠)
    "{tab} 도면이 없어요.": "No drawings ({tab}).", "완료한 도면이 없어요.": "No drawings done.",
    "도면이 바뀌었어요": "The drawing changed", "앞 기록은 [이전] 단추로 보세요": "See earlier notes with the [Old] buttons",
    "이전": "Old", "바뀌기 전 도면": "Drawing before the change", "앞 기록은 주문 첨부 '생산'에 있어요": "Earlier notes are in the order attachments (Production)",
    "저장했어요.": "Saved.", "주문 첨부 '생산'에도 들어갔어요.": "It is also in the order attachments (Production).",
    "생산 기록을 지웠어요.": "Production note deleted.", "원본 도면만 남아요.": "Only the original drawing is left.",
    "선이나 글에 대면 그 하나가 통째로 지워져요": "Touch a line or text to erase it",
    "펜 기록은 정해진 사람만 쓸 수 있어요.": "Only chosen people can write pen notes.",
    "그사이 다른 사람이 기록을 고쳤어요.": "Someone else changed the note just now.", "닫고 다시 열어 주세요.": "Close and open it again.",
    "다른 곳에서 먼저 저장했어요.": "It was saved somewhere else first.", "내 기록 쓰기": "Write my note", "내 기록 고치기": "Edit my note",
    "누구 기록": "Whose note", "도면팀에 수정 요청": "Ask drawing team to fix", "내 펜 기록이 붙어요": "My pen note is attached",
    "그림 도면에만 적을 수 있어요.": "You can only write on picture drawings.",
    "기록이 너무 많아요.": "The note is too big.", "조금 지우고 다시 저장해 주세요.": "Erase some and save again.",
    "보낸 값이 올바르지 않아요.": "The sent value is not valid.",
    "저장하지 못했어요.": "Could not save.", "잠시 뒤 다시 눌러 주세요.": "Tap again in a moment.", "잠시 뒤 다시 해 주세요.": "Try again in a moment.",
    "기록을 불러오지 못했어요.": "Could not load the note.", "잠시 뒤 다시 열어 주세요.": "Open it again in a moment.",
    # ── 누른 뒤 알림(parts.js · flow.js) ─────────────────────────────
    "{part} 시작했어요": "{part} started", "{part} 완료했어요": "{part} marked done", "{part} 시작 취소했어요": "{part} start cancelled",
    "{part} 완료 취소했어요": "{part} done cancelled", "{name} 시작 취소했어요": "{name}'s start cancelled",
    "{part} 같이 작업 시작했어요": "Joined {part}", "대신 완료했어요": "Marked done for them",
    "기본 취소했어요": "Standard cancelled", "조립 없음 취소했어요": "No assembly cancelled",
    "기본으로 처리했어요": "Marked as standard", "조립 없음으로 처리했어요": "Marked as no assembly",
    "{n}장 기본으로 했어요": ("{n} drawing marked standard", "{n} drawings marked standard"),
    "{n}장 조립 없음으로 했어요": ("{n} drawing marked no assembly", "{n} drawings marked no assembly"),
    "{n}장은 그사이 다른 사람이 바꿨어요": ("{n} drawing was changed by someone else just now", "{n} drawings were changed by someone else just now"),
    "1장은 {why}": "1 drawing: {why}",
    "제작 완료했어요": "Marked complete", "{f}공장 제작 완료했어요": "Factory {f} marked complete",
    "제작 완료했어요 — 시공 대기로 넘어갔어요": "Marked complete — moved to Waiting for install",
    "담당 바꿨어요": "Owner changed", "저장했어요": "Saved", "{name}에게 줬어요": "Gave it to {name}",
    "제작 시작도 같이 됐어요": "Production started too", "제작 시작도 같이 취소됐어요": "Production start cancelled too",
    "내 공정에 담았어요": "Added to My work", "제작 완료는 못 했어요": "Could not mark complete",
    "그사이 다른 사람이 바꿨어요": "Someone else changed this just now",
    "다른 사람이 먼저 바꿨어요.": "Someone else changed it first.",
    # ── 서버 거절 · 안내 글(part_mark_rules · part_mark_gates · part_progress · 파트 API) — 문장 하나씩 ─────
    "[다시 받기]를 눌러 주세요.": "Tap [Refresh].", "잠시 뒤 [다시 받기]를 눌러 주세요.": "Tap [Refresh] in a moment.",
    "그사이 다른 사람이 바꿨어요.": "Someone else changed this just now.", "그사이 담당이 바뀌었어요.": "The owner changed just now.",
    "그사이 시작이 취소됐어요.": "The start was cancelled just now.", "지금은 담당 미정이에요.": "Now it is To do (no owner).",
    "내가 시작한 도면만 시작을 취소할 수 있어요.": "You can only cancel a start you made.",
    "직접 하려면 [담당 바꾸기]를 눌러 주세요.": "To do it yourself, tap [Change owner].",
    "이미 완료된 도면이에요.": "This drawing is already done.",
    "다시 해야 하면 완료한 사람이 [{part} 완료 취소]를 먼저 눌러 주세요.": "To redo it, the person who marked it done must tap [Cancel {part} done] first.",
    "[{part} 완료]를 누른 도면은 시작을 취소할 수 없어요.": "You cannot cancel the start after [{part} done] was tapped.",
    "먼저 [{part} 완료 취소]를 눌러 주세요.": "Tap [Cancel {part} done] first.",
    "다른 사람의 시작을 취소하는 것은 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can cancel someone else's start.",
    "누구와 바꿀지 골라 주세요.": "Pick who to swap with.", "누구의 시작을 취소할지 골라 주세요.": "Pick whose start to cancel.",
    "다른 사람에게 주는 것은 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can give it to someone else.",
    "다른 사람이 먼저 시작했어요.": "Someone else started first.",
    "더 할 일은 없어요.": "Nothing more to do.", "내가 완료한 것만 되돌릴 수 있어요.": "You can only undo what you marked done.",
    "이 상태에서는 그렇게 바꿀 수 없어요.": "You cannot change it that way now.",
    "보류 중인 주문이에요.": "This order is on hold.", "반장에게 풀어 달라고 해 주세요.": "Ask a lead to release it.",
    "작업 시트에서 [보류 해제]를 눌러 주세요.": "Tap [Release hold] on the work sheet.",
    "도면 수정 중이라 지금은 못 눌러요.": "The drawing is being fixed, so you cannot tap now.",
    "새 도면이 오면 다시 돼요.": "It works again when the new drawing comes.",
    "도면 {n}장이 미완료예요.": ("{n} drawing is not done yet.", "{n} drawings are not done yet."),
    "남은 도면을 완료하면 자동으로 작업 완료 처리돼요.": "When the other drawings are done, the step is marked done automatically.",
    "도면을 모두 완료해서 작업 완료된 공정이에요.": "All drawings are done, so this step is done.",
    "취소하려면 그 파트 도면에서 [{part} 완료 취소]를 눌러 주세요.": "To cancel, tap [Cancel {part} done] on that part's drawing.",
    "'도면 없음'이 미완료예요.": "'No drawing' is not done yet.",
    "완료하면 자동으로 작업 완료 처리돼요.": "When it is done, the step is marked done automatically.",
    "도면 없음 장을 완료해서 작업 완료된 공정이에요.": "The 'No drawing' sheet is done, so this step is done.",
    "취소하려면 그 파트 도면 없음 장에서 [{part} 완료 취소]를 눌러 주세요.":
        "To cancel, tap [Cancel {part} done] on that part's 'No drawing' sheet.",
    "작업 시트에서 {part} 칸이 작업 완료 처리돼 있어요.": "The {part} box is marked done on the work sheet.",
    "다시 해야 하면 {name}에게 말해 주세요.": "To redo it, tell {name}.",
    "다시 해야 하면 처리한 사람에게 말해 주세요.": "To redo it, tell the person who marked it.",
    "아직 검수할 수 없어요.": "Inspection cannot start yet.", "완료되면 검수할 수 있어요.": "You can inspect when they are done.",
    "이 장은 검수가 완료됐어요.": "This drawing has passed inspection.",
    "{part} 완료를 취소하려면 먼저 검수 완료를 취소해 주세요.": "To cancel {part} done, cancel Inspection done first.",
    "기본을 취소하려면 먼저 검수 완료를 취소해 주세요.": "To cancel standard, cancel Inspection done first.",
    "조립 없음을 취소하려면 먼저 검수 완료를 취소해 주세요.": "To cancel no assembly, cancel Inspection done first.",
    "미완료가 있어요": "Some are not done",
    "도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.": "No drawing — mark the step box done or tell an admin.",
    "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요.": "For orders with drawings, mark done in [View drawings].",
    "도면이 있는 주문은 도면 목록 창에서 완료해 주세요.": "For orders with drawings, mark done in the drawing list.",
    "이 파트에는 없는 처리예요.": "This part does not have this action.",
    "[완료 처리]는 반장이나 관리자만 할 수 있어요.": "Only a lead or an admin can use [Mark done].",
    "확인하지 못했어요.": "Could not check.", "주문 번호가 올바르지 않아요.": "The order number is not valid.",
    "도면 장이 올바르지 않아요.": "The drawing sheet is not valid.", "로그인이 필요해요.": "Please log in.",
    "다시 로그인해 주세요.": "Please log in again.", "주문을 찾을 수 없어요.": "Order not found.",
    "생산 단계 주문이 아니에요.": "This order is not in production.", "도면이 바뀌었어요.": "The drawing changed.",
    "생산 파트가 정해진 계정만 작업할 수 있어요.": "Only accounts with a production part can do this.",
    "자기 파트만 작업할 수 있어요.": "You can only work on your own part.",
    "한 번에 {n}장까지만 할 수 있어요.": ("Up to {n} drawing at once.", "Up to {n} drawings at once."),
    "안 본 도면만 한 번에 {word}으로 할 수 있어요.": "Only unseen drawings can be marked {word} at once.",
    "{word}으로 할 도면을 골라 주세요.": "Pick the drawings to mark {word}.",
    "표시를 받아 오지 못했어요.": "Could not load the marks.", "공장 값이 올바르지 않아요.": "The factory value is not valid.",
    **_both({
        "{name}<이/가> 작업 시트에서 {part} 칸을 작업 완료 처리했어요.": "{name} marked the {part} box done on the work sheet.",
        "{name}<이/가> 먼저 시작했어요.": "{name} started first.",
        "{name}<이/가> 먼저 완료했어요": "{name} finished first",
        "{name}<이/가> 먼저 기본으로 했어요": "{name} marked it standard first",
        "{name}<이/가> 먼저 조립 없음으로 했어요": "{name} marked it no assembly first",
        "그사이 {name}<이/가> 완료했어요.": "{name} finished it just now.",
        "그사이 {name}<이/가> 기본으로 했어요.": "{name} marked it standard just now.",
        "그사이 {name}<이/가> 조립 없음으로 했어요.": "{name} marked it no assembly just now.",
        "그사이 {name}<으로/로> 담당이 바뀌었어요.": "The owner changed to {name} just now.",
        "이 장은 이제 {name}<이/가> 해요.": "{name} does this drawing now.",
        "{name}<이/가> 완료한 것은 {who}에게 말해 주세요.": "For what {name} marked done, tell {who}.",
        "{name}<은/는> 지금 이 도면을 받을 수 없어요.": "{name} cannot take this drawing now.",
        "{name}<은/는> 이미 이 도면을 작업 중이에요.": "{name} is already working on this drawing.",
        "{parts}<이/가> 미완료예요.": "Not done yet: {parts}.",
        "{name}<이/가> 이 장 검수를 완료했어요.": "{name} finished inspecting this drawing.",
        "{part} 완료를 취소하려면 {name}에게 검수 완료부터 취소해 달라고 해 주세요.": "To cancel {part} done, ask {name} to cancel Inspection done first.",
        "이 장은 검수가 완료됐어요. 같이 작업하려면 먼저 검수 완료를 취소해 주세요.": "Inspection is done on this drawing. To join, cancel Inspection done first.",
        "같이 작업하려면 {name}에게 검수 완료부터 취소해 달라고 해 주세요.": "To join, ask {name} to cancel Inspection done first.",
        "기본을 취소하려면 {name}에게 검수 완료부터 취소해 달라고 해 주세요.": "To cancel standard, ask {name} to cancel Inspection done first.",
        "조립 없음을 취소하려면 {name}에게 검수 완료부터 취소해 달라고 해 주세요.": "To cancel no assembly, ask {name} to cancel Inspection done first.",
        "그사이 {name}의 시작이 취소됐어요.": "{name}'s start was cancelled just now.",
        "{list}<을/를> 누르면 제작 시작도 같이 취소돼요.": "If you tap {list}, the production start is cancelled too.",
        # 창 안내(parts-modal heldSince · ownerNote · parts-crew)
        "{name}<이/가> {at}부터 작업 중인 도면이에요.": "{name} has been working on this since {at}.",
        "{name}<이/가> 어제부터 작업 중인 도면이에요.": "{name} has been working on this since yesterday.",
        "{name}<이/가> 작업 중인 도면이에요.": "{name} is working on this drawing.",
        "{name}<이/가> 작업 중인 도면이에요": "{name} is working on this drawing",
        "{name}<이/가> 완료한 도면이에요": "{name} marked this done",
        "{name}<이/가> 기본으로 한 도면이에요": "{name} marked this as standard",
        "{name}<이/가> 조립 없음으로 한 도면이에요": "{name} marked this as no assembly",
        "{name}<이/가> {at} 작업 중인 도면이에요.": "{name} is working on this drawing ({at}).",
        "{name}<이/가> 아직 작업 중이라 {who}<이/가> 완료해야 도면이 완료돼요.": "{name} is still working, so the drawing is done when {who} finishes.",
        "담당을 {name}에서 {who}<으로/로> 바꿀까요?": "Change owner from {name} to {who}?",
    }),
    # ── 최종 검수 사진(2026-12-23 — 카드 사진 줄 · 올리기 창 · 지우기 창 · 크게 보기 · 거절 글) ──────────────
    "최종 검수 사진": "Final inspection photos", "검수 사진": "Inspection photos", "검수 사진 올리기": "Add inspection photos",
    "사진 올리기": "Add photos", "카메라로 찍기": "Take a photo", "갤러리에서 고르기": "Choose from gallery", "새 사진": "New",
    "올릴 사진 {n}장": ("{n} photo to save", "{n} photos to save"),
    "최종 검수 사진 {n}장": ("{n} final inspection photo", "{n} final inspection photos"),
    "시공기사의 출고 · 시공 탭에 보입니다": "Installers see these in their Shipping and Install tabs",
    "아직 올린 사진이 없습니다.": "No photos yet.",
    "사진 {n}장 저장": ("Save {n} photo", "Save {n} photos"),
    "검수를 완료할까요?": "Mark inspection done?", "검수를 완료했습니다": "Inspection done",
    "저장하지 않은 사진이 있어요. 저장하지 않고 닫을까요?": "Some photos are not saved. Close without saving?",
    "검수 사진을 저장했습니다": "Inspection photos saved", "검수 사진을 지웠습니다": "Inspection photo deleted",
    "이 사진을 지울까요?": "Delete this photo?", "사진 지우기": "Delete photo",
    "지우면 시공기사의 출고 · 시공 탭에서도 사라집니다.": "It will also disappear from the installers' Shipping and Install tabs.",
    "사진 {n} 크게 보기": "View photo {n}", "사진 {n} 빼기": "Remove photo {n}", "검수 사진 {n} 크게 보기": "View inspection photo {n}",
    "검수 사진 크게 보기": "Inspection photo viewer", "이전 사진": "Previous photo", "다음 사진": "Next photo",
    "검수 사진, 누르면 확대": "Inspection photo, tap to zoom", "아직 저장하지 않은 사진": "Not saved yet",
    "검수 {name}": "Inspection by {name}",
    "사진 파일만 올릴 수 있어요.": "Only photo files can be added.",
    "크기를 줄여 올려 주세요.": "Please use a smaller one.",
    "검수 담당과 반장, 관리자만 할 수 있어요.": "Only the Inspection owner, foreman or admin can do this.",
    "검수를 시작한 뒤에 사진을 올릴 수 있어요.": "Start the inspection before adding photos.",
    "제작 완료한 도면에는 사진을 더 올릴 수 없어요.": "Photos cannot be added after production is complete.",
    "제작 완료한 뒤에는 관리자만 사진을 지울 수 있어요.": "Only an admin can delete photos after production is complete.",
    "이미 지워진 사진이에요.": "This photo was already deleted.", "사진을 저장하지 못했어요.": "Could not save the photo.",
    "연결이 끊겨 저장하지 못했어요.": "Not saved. The connection was lost.",
    "다시 연결되면 한 번 더 눌러 주세요.": "Tap again when you are back online.",
}

#: 영어 계정 화면 스크립트에 싣는 글은 WORDS 와 합쳐 실린다(lang.script_words) — 스크립트만 쓰는 글도 위 표 하나에 둔다.
SCRIPT: dict[str, object] = {}
