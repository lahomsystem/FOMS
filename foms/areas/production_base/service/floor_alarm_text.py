"""floor_alarm_text.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from foms.areas.production_base.queries.floor_alarm_text import URGENT_TYPES
from foms.areas.production_base.schemas.floor_alarm_text import PREFIX
from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.lang import EN, KO, t, tr_text
from foms.areas.production_base.service.part_constants import (
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_mark_rules import (
    subject_particle,
    toward_particle,
)

#: SQL ``LIKE`` 꼴(밑줄은 한 글자 와일드카드라 풀어 쓴다) — ``Notification.notification_type.like(LIKE_PATTERN, escape=LIKE_ESCAPE)``.
#: 바인드 값 하나로 끝나게 글 이어 붙이기(``startswith``)를 쓰지 않는다(운영 드라이버가 이어 붙인 바인드에 형을 덧붙인다).
LIKE_ESCAPE = chr(92)
LIKE_PATTERN = PREFIX.replace("_", LIKE_ESCAPE + "_") + "%"
NOTICE_START_CANCELLED = PREFIX + "NOTICE_START_CANCELLED"
NOTICE_DONE_CANCELLED = PREFIX + "NOTICE_DONE_CANCELLED"
NOTICE_DRAWING = PREFIX + "NOTICE_DRAWING"
NOTICE_HOLD_RELEASED = PREFIX + "NOTICE_HOLD_RELEASED"
NOTICE_DATE = PREFIX + "NOTICE_DATE"
NOTICE_DEFECT = PREFIX + "NOTICE_DEFECT"
NOTICE_REWORK = PREFIX + "NOTICE_REWORK"
NOTICE_FIX_REJECTED = PREFIX + "NOTICE_FIX_REJECTED"
NOTICE_FIX_APPLIED = PREFIX + "NOTICE_FIX_APPLIED"
NOTICE_UNBLOCKED = PREFIX + "NOTICE_UNBLOCKED"
NOTICE_DUE_TODAY = PREFIX + "NOTICE_DUE_TODAY"

NOTICE_TYPES: tuple[str, ...] = (
    NOTICE_START_CANCELLED, NOTICE_DONE_CANCELLED, NOTICE_DRAWING, NOTICE_HOLD_RELEASED, NOTICE_DATE, NOTICE_DEFECT,
    NOTICE_REWORK, NOTICE_FIX_REJECTED, NOTICE_FIX_APPLIED, NOTICE_UNBLOCKED, NOTICE_DUE_TODAY)
ALL_TYPES: tuple[str, ...] = URGENT_TYPES + NOTICE_TYPES
#: 멈춤 알람을 받는 사람 몫 — 작업 중인 사람만 "멈추세요"로 시작하고, 완료한 사람과 반장은 자기 자리에 맞는 말로 받는다.
WORKER = "worker"
DONE = "done"
LEAD = "lead"
TITLE_MAX = 200
_MD_KIND_RE = re.compile(r"(\d{1,2}/\d{1,2}) (\S+)")
_MD_RE = re.compile(r"(\d{1,2})/(\d{1,2})")
_NOBODY = "담당자"


@dataclass(frozen=True)
class Scene:
    """글 재료 — 어느 주문(``when`` = "11/30 시공" · ``customer``) · 어느 도면(``numbers``) · 누가(``actor``) · 어느 파트(``part`` key)."""

    customer: str = ""
    when: str = ""
    numbers: tuple[int, ...] = ()
    actor: str = ""
    part: str = ""


def _cut(text: str, limit: int = TITLE_MAX) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def given_part_in(title: Any, part: str) -> bool:
    """'새 일' 알람 제목이 그 파트 것인지(한글 " 재단 담당을 " · 영어 " the Cutting owner ")."""
    label = PRODUCTION_PART_LABELS.get(part, part)
    text = str(title or "")
    return f" {label} 담당을 " in text or f" the {t(label, EN)} owner " in text


def pulled_forward(detail: Any, today: datetime.date) -> Optional[bool]:
    """"12/2 → 11/30" 글에서 당겨졌는지(앞 날 > 뒤 날) — 해는 오늘과 가까운 쪽. 글을 못 풀면 None(§4-9 의 2)."""
    found = _MD_RE.findall(str(detail or ""))
    if len(found) != 2 or "→" not in str(detail):
        return None
    days = []
    for month, day in found:
        near = []
        for year in (today.year - 1, today.year, today.year + 1):
            try:
                near.append(datetime.date(year, int(month), int(day)))
            except ValueError:
                continue
        if not near:
            return None
        days.append(min(near, key=lambda d: abs((d - today).days)))
    return days[1] < days[0]


def _when(when: str, lang: str) -> str:
    """시공일 글 — 한글은 받은 그대로("11/30 시공"), 영어는 "Install 11/30"(날 숫자는 그대로 — 영어 보기 답 256)."""
    m = _MD_KIND_RE.fullmatch((when or "").strip()) if lang == EN else None
    return f"{t(m.group(2), EN)} {m.group(1)}" if m else when


def numbers_text(numbers: Iterable[int], lang: str = KO) -> str:
    """도면 번호 글 — "도면 2번" · "도면 1번 · 2번 · 4번"(영어 "Drawing 1 · 2 · 4" — 없으면 빈 글)."""
    found = sorted({int(n) for n in numbers})
    unit = "" if lang == EN else "번"
    return t("도면 {nums}", lang, nums=" · ".join(f"{n}{unit}" for n in found)) if found else ""


def _where(scene: Scene, lang: str, *, when: bool = True, numbers: bool = True) -> str:
    """"11/30 시공 · 정하늘 · 도면 2번"(도면 칸과 같은 말 · 같은 순서 — 없는 조각은 뺀다)."""
    parts = [_when(scene.when, lang) if when else "", scene.customer, numbers_text(scene.numbers, lang) if numbers else ""]
    return " · ".join(p for p in parts if p)


def _band(scene: Scene, lang: str, *tail: str, numbers: bool = True) -> str:
    """띠 본문 한 줄 — "정하늘 · 도면 2번"(+ 꼬리)."""
    return " · ".join(p for p in (_where(scene, lang, when=False, numbers=numbers), *tail) if p)


def _sheets_tail(title: str, scene: Scene, lang: str) -> str:
    """여러 장이면 제목 꼬리 "— 도면 3장"(영어 "— 3 drawings")."""
    many = len(set(scene.numbers))
    return _cut(f"{title} — {t('도면 {n}장', lang, n=many)}" if many > 1 else title)


def _part(scene: Scene, lang: str) -> str:
    return t(PRODUCTION_PART_LABELS.get(scene.part, scene.part), lang)


def _parts(keys: Iterable[str], lang: str) -> str:
    """공정 이름 줄 "조립 · 검수"(공정 차례 — 영어 "Assembly · Inspection")."""
    wanted = set(keys)
    return " · ".join(t(PRODUCTION_PART_LABELS[key], lang) for key in PRODUCTION_PART_KEYS if key in wanted)


def _team(name: str, drawing_team: bool, lang: str) -> str:
    """도면팀이면 "도면팀 김도면"(영어 "김도면 (drawing team)" · 이름이 없으면 "도면팀" · "Drawing team"), 아니면 이름 그대로."""
    if not drawing_team:
        return name
    if lang == EN and not (name or "").strip():
        return t("도면팀", EN)
    return t("도면팀 {name}", lang, name=(name or "").strip() if lang == EN else name).strip()


#: 한글 열쇠에서 이름 바로 뒤 토씨("{name}이" · "{to}로" · "{factory}로") — 한글은 이름에 맞는 이/가 · 으로/로로, 영어 값엔 토씨가 없다.
_JOSA_RE = re.compile(r"\{(\w+)\}(이|로)(?= )")
_JOSA = {"이": subject_particle, "로": toward_particle}


def _say(key: str, lang: str, **slots: Any) -> str:
    """표 열쇠 문장 하나를 그 말로 짓는다 — 한글은 토씨 자리에 이름 + 이/가 · 으로/로를 넣고, 영어는 표 글에 이름만 넣는다.
    이름(``name``)이 비면 한글 "담당자가" · 영어 "Someone"."""
    if "name" in slots:
        slots["name"] = (slots["name"] or "").strip() or (t("담당자가", EN) if lang == EN else _NOBODY)
    if lang != EN:
        for slot, mark in _JOSA_RE.findall(key):
            slots[slot] = _JOSA[mark](str(slots[slot]))
        key = _JOSA_RE.sub(r"{\1}", key)
    return t(key, lang, **slots)


def _reason(reason: str, lang: str) -> str:
    return t("사유: {reason}", lang, reason=reason.strip()) if (reason or "").strip() else ""


def given(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#1 받은 사람 — "박반장이 재단 담당을 당신으로 변경했어요"(여러 장이면 "— 도면 3장")."""
    head = _say("{name}이 {part} 담당을 당신으로 변경했어요", lang, name=scene.actor, part=_part(scene, lang))
    body = _where(scene, lang)
    return _sheets_tail(head, scene, lang), body if len(set(scene.numbers)) > 1 else f"{body}\n{t('[확인]을 누르면 그 주문 도면 칸으로 가요.', lang)}"


def taken(scene: Scene, *, to_name: str, self_take: bool, lang: str = KO) -> tuple[str, str]:
    """#2 원래 담당 — 남에게 줌 "…담당을 오재단으로 변경했어요" · 스스로 가져감 "…담당을 가져갔어요"(사장님 답 2차 1 · 2)."""
    if self_take or not (to_name or "").strip():
        head = _say("{name}이 {part} 담당을 가져갔어요", lang, name=scene.actor, part=_part(scene, lang))
    else:
        head = _say("{name}이 {part} 담당을 {to}로 변경했어요", lang, name=scene.actor, part=_part(scene, lang), to=to_name.strip())
    return _sheets_tail(head, scene, lang), " · ".join(p for p in (_where(scene, lang), t("하던 작업은 멈춰 주세요.", lang)) if p)


_DRAWING = {
    WORKER: ("멈추세요 — 도면이 바뀌었어요", "{name}이 새 도면을 보냈어요. 새 도면을 보고 다시 시작해 주세요."),
    DONE: ("완료한 도면이 바뀌었어요", "{name}이 새 도면을 보냈어요. 만든 것이 새 도면과 맞는지 확인해 주세요."),
    LEAD: ("도면이 바뀌었어요", "{name}이 새 도면을 보냈어요. 새 도면으로 작업하도록 챙겨 주세요."),
}
_REVISING = {WORKER: "멈추세요 — 도면을 고치는 중이에요", DONE: "완료한 도면을 고치는 중이에요", LEAD: "도면을 고치는 중이에요"}
_HOLD = {WORKER: "멈추세요 — 보류됐어요", DONE: "주문이 보류됐어요", LEAD: "주문이 보류됐어요"}

_CANCELLED = {
    (WORKER, False): ("멈추세요 — 주문이 취소됐어요", "더 만들지 말고 반장에게 알려 주세요."),
    (DONE, False): ("주문이 취소됐어요", "이미 만든 것은 반장에게 알려 주세요."),
    (LEAD, False): ("주문이 취소됐어요", "더 만들지 않도록 챙겨 주세요."),
    (WORKER, True): ("멈추세요 — 품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요."),
    (DONE, True): ("품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요."),
    (LEAD, True): ("품목이 취소됐어요", "어느 품목인지 주문 화면에서 확인해 주세요."),
}


def stop_drawing(scene: Scene, *, drawing_team: bool = True, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """#5 · #6 도면이 새 도면으로 바뀜 — 작업 중인 사람 "멈추세요", 완료한 사람 · 반장은 자기 몫 말(2026-12-09)."""
    title, sentence = _DRAWING.get(role, _DRAWING[WORKER])
    return t(title, lang), f"{_where(scene, lang)}\n{_say(sentence, lang, name=_team(scene.actor, drawing_team, lang))}"


def stop_revising(scene: Scene, *, drawing_team: bool = True, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """#7 도면 수정 중 — 도면팀이 고치는 중이면 "고치고 있어요", 그 밖(공장 · 영업 수정 요청)은 "도면 수정을 요청했어요"."""
    if drawing_team:
        why = _say("{name}이 고치고 있어요.", lang, name=_team(scene.actor, True, lang))
    else:
        why = _say("{name}이 도면 수정을 요청했어요.", lang, name=scene.actor)
    return t(_REVISING.get(role, _REVISING[WORKER]), lang), f"{_where(scene, lang)}\n{why} {t('새 도면이 오면 알려 드려요.', lang)}"


def stop_hold(scene: Scene, *, reason: str = "", role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """#8 보류."""
    why = " ".join(p for p in (_say("{name}이 보류했어요.", lang, name=scene.actor), _reason(reason, lang)) if p)
    return t(_HOLD.get(role, _HOLD[WORKER]), lang), f"{_where(scene, lang, numbers=False)}\n{why}"


def stop_cancelled(scene: Scene, *, item: bool = False, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """#10 주문 취소 · 품목 취소(품목 취소는 빠지는 도면을 작업하던 사람 · 모르면 주문 단위 — 설계서 §4-9 의 3, 답 217 ①)."""
    title, ask = _CANCELLED.get((role, bool(item)), _CANCELLED[(WORKER, bool(item))])
    return t(title, lang), f"{_where(scene, lang, numbers=False)}\n{t(ask, lang)}"


def stop_factory(scene: Scene, *, factory: Any, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """#11 다른 공장으로 옮겨짐 — 영어 공장 이름은 영어 생산 화면과 같은 글('Factory 2' — 사장님 답 274)."""
    label = tr_text(factory_label(factory), lang)
    head = "멈추세요 — {factory}로 옮겨졌어요" if role == WORKER else "{factory}로 옮겨졌어요"
    return _say(head, lang, factory=label), f"{_where(scene, lang)}\n{t('{factory}에서 작업하는 도면이에요.', lang, factory=label)}"


def start_cancelled(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#3 반장이 내 시작을 취소함."""
    return _cut(_say("{name}이 {part} 시작을 취소했어요", lang, name=scene.actor, part=_part(scene, lang))), _band(scene, lang)


def done_cancelled(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#4 내가 완료한 것을 반장 · 관리자가 완료 취소함."""
    head = _say("{name}이 {part} 완료를 취소했어요 — 다시 봐 주세요", lang, name=scene.actor, part=_part(scene, lang))
    return _cut(head), _band(scene, lang)


def notice_drawing(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#6 완료한 도면이 바뀜."""
    return t("도면이 바뀌었어요 — 완료한 도면을 다시 봐 주세요", lang), _band(scene, lang)


def hold_released(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#9 보류 풀림."""
    return t("보류가 풀렸어요 — 다시 작업하세요", lang), _band(scene, lang, numbers=False)


def _dash(title: str, tail: str) -> str:
    """제목 + "— 꼬리"(꼬리가 비면 제목만)."""
    return f"{title} — {tail}" if tail else title


def date_changed(scene: Scene, *, detail: str, left_parts: Iterable[str] = (), lang: str = KO) -> tuple[str, str]:
    """#12 시공일 임박 — "시공일이 당겨졌어요 — 12/2 → 11/30" · "정하늘 · 남은 공정: 조립 · 검수"(2026-12-09 부터 전체 화면
    ``STOP_DATE`` 로 나간다 — 받는 사람 셋 모두 같은 글)."""
    steps = _parts(left_parts, lang)
    tail = t("남은 공정: {steps}", lang, steps=steps) if steps else ""
    return _cut(_dash(t("시공일이 당겨졌어요", lang), (detail or "").strip())), _band(scene, lang, tail, numbers=False)


def defect(scene: Scene, *, label: str = "", lang: str = KO) -> tuple[str, str]:
    """#13 불량 알림 — "박엣지가 불량을 알렸어요 — 파손" · "정하늘 · 11/30 시공"(불량 사유는 고르는 낱말이라 영어 표로 — 없는 글은 그대로)."""
    why = t(label.strip(), lang) if (label or "").strip() else ""
    title = _dash(_say("{name}이 불량을 알렸어요", lang, name=scene.actor), why)
    return _cut(title), _band(scene, lang, _when(scene.when, lang), numbers=False)


def rework(scene: Scene, *, sheets: int = 0, steps: Iterable[str] = (), lang: str = KO) -> tuple[str, str]:
    """#14 수정 제작 — 도면이 있으면 "— 도면 2장", 도면 없는 주문이면 다시 할 칸 "— 조립 · 검수"."""
    tail = t("도면 {n}장", lang, n=sheets) if sheets else _parts(steps, lang)
    title = _dash(_say("{name}이 수정 제작으로 되돌렸어요", lang, name=scene.actor), tail)
    return _cut(title), _band(scene, lang, _when(scene.when, lang), numbers=False)


def fix_rejected(scene: Scene, *, reason: str = "", lang: str = KO) -> tuple[str, str]:
    """#15 도면 수정 요청 반려."""
    return t("도면 수정 요청이 반려됐어요 — 그대로 작업하세요", lang), _band(scene, lang, _reason(reason, lang))


def fix_applied(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#16 수정 요청 반영(고친 도면이 옴) — 이미 멈춰 있던 일이라 멈춤이 아니다."""
    return t("새 도면이 왔어요 — 다시 시작할 수 있어요", lang), _band(scene, lang)


def unblocked(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """#20 막힘만 풀림(안 누른 멈춤 알람이 닫힐 때만)."""
    return t("도면 수정이 취소됐어요 — 다시 작업하세요", lang), _band(scene, lang)


def due_today(customers: Iterable[str], lang: str = KO) -> tuple[str, str]:
    """#21 오늘 나갈 주문 — "오늘 나가는 주문 2건이 아직 안 끝났어요" · "정하늘 · 윤봄"."""
    names = [str(name or "").strip() or "-" for name in customers]
    return t("오늘 나가는 주문 {n}건이 아직 안 끝났어요", lang, n=len(names)), " · ".join(names)
