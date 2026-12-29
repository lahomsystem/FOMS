"""현장 알람의 제목과 본문을 받는 사람의 언어로 짓는다."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Sequence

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

#: SQL ``LIKE`` 의 풀어 쓰기 글자. 밑줄은 한 글자 와일드카드라 그대로 두면 다른 종류까지 걸린다.
#: 운영 DB 드라이버가 이어 붙인 바인드 값에 형을 덧붙이므로 ``startswith`` 대신 값 하나로 넘긴다.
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
#: 멈춤 알람을 받는 사람의 몫. 작업 중인 사람에게만 "멈추세요"로 말하고, 완료한 사람과 반장에게는 그 자리에 맞게 말한다.
WORKER = "worker"
DONE = "done"
LEAD = "lead"
TITLE_MAX = 200
_MD_KIND_RE = re.compile(r"(\d{1,2}/\d{1,2}) (\S+)")
_MD_RE = re.compile(r"(\d{1,2})/(\d{1,2})")
_NOBODY = "담당자"


@dataclass(frozen=True)
class Scene:
    """글에 넣을 재료 — 시공일 글(``when``) · 고객 · 도면 번호 · 누른 사람 · 파트."""

    customer: str = ""
    when: str = ""
    numbers: tuple[int, ...] = ()
    actor: str = ""
    part: str = ""


def _cut(text: str, limit: int = TITLE_MAX) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def given_part_in(title: Any, part: str) -> bool:
    """'새 일' 알람 제목이 그 파트의 것인지(한글과 영어 제목 모두)."""
    label = PRODUCTION_PART_LABELS.get(part, part)
    text = str(title or "")
    return f" {label} 담당을 " in text or f" the {t(label, EN)} owner " in text


def pulled_forward(detail: Any, today: datetime.date) -> Optional[bool]:
    """"12/2 → 11/30" 글에서 날이 당겨졌는지. 해는 오늘과 가까운 쪽으로 보고, 못 읽으면 None."""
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
    """시공일 글. 한글은 받은 그대로("11/30 시공"), 영어는 "Install 11/30"."""
    m = _MD_KIND_RE.fullmatch((when or "").strip()) if lang == EN else None
    return f"{t(m.group(2), EN)} {m.group(1)}" if m else when


def numbers_text(numbers: Iterable[int], lang: str = KO) -> str:
    """도면 번호 글("도면 1번 · 2번 · 4번"). 번호가 없으면 빈 글."""
    found = sorted({int(n) for n in numbers})
    unit = "" if lang == EN else "번"
    return t("도면 {nums}", lang, nums=" · ".join(f"{n}{unit}" for n in found)) if found else ""


def _where(scene: Scene, lang: str, *, when: bool = True, numbers: bool = True) -> str:
    """시공일 · 고객 · 도면 번호를 이은 한 줄. 없는 조각은 뺀다."""
    parts = [_when(scene.when, lang) if when else "", scene.customer, numbers_text(scene.numbers, lang) if numbers else ""]
    return " · ".join(p for p in parts if p)


def _band(scene: Scene, lang: str, *tail: str, numbers: bool = True) -> str:
    """띠의 본문 한 줄 — 고객과 도면 번호, 뒤에 덧붙일 글."""
    return " · ".join(p for p in (_where(scene, lang, when=False, numbers=numbers), *tail) if p)


def _sheets_tail(title: str, scene: Scene, lang: str) -> str:
    """도면이 여러 장이면 제목 뒤에 "— 도면 3장"을 붙인다."""
    many = len(set(scene.numbers))
    return _cut(f"{title} — {t('도면 {n}장', lang, n=many)}" if many > 1 else title)


def _part(scene: Scene, lang: str) -> str:
    return t(PRODUCTION_PART_LABELS.get(scene.part, scene.part), lang)


def _parts(keys: Iterable[str], lang: str) -> str:
    """공정 이름을 공정 차례로 이은 글("조립 · 검수")."""
    wanted = set(keys)
    return " · ".join(t(PRODUCTION_PART_LABELS[key], lang) for key in PRODUCTION_PART_KEYS if key in wanted)


def _team(name: str, drawing_team: bool, lang: str) -> str:
    """누른 사람 이름. 도면팀이면 이름 앞에 "도면팀"을 붙이고, 이름이 없으면 "도면팀"만 쓴다."""
    if not drawing_team:
        return name
    if lang == EN and not (name or "").strip():
        return t("도면팀", EN)
    return t("도면팀 {name}", lang, name=(name or "").strip() if lang == EN else name).strip()


#: 한글 열쇠에서 이름 뒤에 오는 토씨("{name}이" · "{to}로"). 한글은 이름의 받침에 맞춰 고르고, 영어에는 토씨가 없다.
_JOSA_RE = re.compile(r"\{(\w+)\}(이|로)(?= )")
_JOSA = {"이": subject_particle, "로": toward_particle}


def _say(key: str, lang: str, **slots: Any) -> str:
    """문장 하나를 그 언어로 짓는다. 한글은 이름에 맞는 이/가 · 으로/로를 고르고, 이름이 비면 "담당자가"(영어 "Someone")를 쓴다."""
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
    """담당을 새로 맡은 사람에게 가는 글."""
    head = _say("{name}이 {part} 담당을 당신으로 변경했어요", lang, name=scene.actor, part=_part(scene, lang))
    body = _where(scene, lang)
    return _sheets_tail(head, scene, lang), body if len(set(scene.numbers)) > 1 else f"{body}\n{t('[확인]을 누르면 그 주문 도면 칸으로 가요.', lang)}"


def taken(scene: Scene, *, to_name: str, self_take: bool, lang: str = KO) -> tuple[str, str]:
    """원래 담당에게 가는 글. 남에게 넘긴 것과 누른 사람이 스스로 가져간 것(``self_take``)을 다르게 말한다."""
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
#: 주문의 제품 몇 개만 보류했을 때.
_HOLD_SOME = {WORKER: "멈추세요 — 일부 제품이 보류됐어요", DONE: "일부 제품이 보류됐어요", LEAD: "일부 제품이 보류됐어요"}

_CANCELLED = {
    (WORKER, False): ("멈추세요 — 주문이 취소됐어요", "더 만들지 말고 반장에게 알려 주세요."),
    (DONE, False): ("주문이 취소됐어요", "이미 만든 것은 반장에게 알려 주세요."),
    (LEAD, False): ("주문이 취소됐어요", "더 만들지 않도록 챙겨 주세요."),
    (WORKER, True): ("멈추세요 — 품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요."),
    (DONE, True): ("품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요."),
    (LEAD, True): ("품목이 취소됐어요", "어느 품목인지 주문 화면에서 확인해 주세요."),
}


def stop_drawing(scene: Scene, *, drawing_team: bool = True, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """도면이 새 도면으로 바뀐 글. 작업 중인 사람에게만 "멈추세요"라고 하고, 그 밖은 자기 몫(``role``)에 맞게 말한다."""
    title, sentence = _DRAWING.get(role, _DRAWING[WORKER])
    return t(title, lang), f"{_where(scene, lang)}\n{_say(sentence, lang, name=_team(scene.actor, drawing_team, lang))}"


def stop_revising(scene: Scene, *, drawing_team: bool = True, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """도면 수정 중 글. 도면팀이 고치면 "고치고 있어요", 공장이나 영업이 요청했으면 "도면 수정을 요청했어요"."""
    if drawing_team:
        why = _say("{name}이 고치고 있어요.", lang, name=_team(scene.actor, True, lang))
    else:
        why = _say("{name}이 도면 수정을 요청했어요.", lang, name=scene.actor)
    return t(_REVISING.get(role, _REVISING[WORKER]), lang), f"{_where(scene, lang)}\n{why} {t('새 도면이 오면 알려 드려요.', lang)}"


def stop_hold(scene: Scene, *, reason: str = "", items: Sequence[str] = (), role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """보류 글."""
    what = t("보류한 제품: {items}.", lang, items=", ".join(items)) if items else ""
    why = " ".join(p for p in (_say("{name}이 보류했어요.", lang, name=scene.actor), what, _reason(reason, lang)) if p)
    titles = _HOLD_SOME if items else _HOLD
    return t(titles.get(role, titles[WORKER]), lang), f"{_where(scene, lang, numbers=False)}\n{why}"


def stop_cancelled(scene: Scene, *, item: bool = False, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """주문 취소 글. ``item`` 이면 품목 취소 글."""
    title, ask = _CANCELLED.get((role, bool(item)), _CANCELLED[(WORKER, bool(item))])
    return t(title, lang), f"{_where(scene, lang, numbers=False)}\n{t(ask, lang)}"


def stop_factory(scene: Scene, *, factory: Any, role: str = WORKER, lang: str = KO) -> tuple[str, str]:
    """도면이 다른 공장으로 옮겨 간 글."""
    label = tr_text(factory_label(factory), lang)
    head = "멈추세요 — {factory}로 옮겨졌어요" if role == WORKER else "{factory}로 옮겨졌어요"
    return _say(head, lang, factory=label), f"{_where(scene, lang)}\n{t('{factory}에서 작업하는 도면이에요.', lang, factory=label)}"


def start_cancelled(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """반장이 내 시작을 취소한 글."""
    return _cut(_say("{name}이 {part} 시작을 취소했어요", lang, name=scene.actor, part=_part(scene, lang))), _band(scene, lang)


def done_cancelled(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """내가 완료한 것을 반장이나 관리자가 취소한 글."""
    head = _say("{name}이 {part} 완료를 취소했어요 — 다시 봐 주세요", lang, name=scene.actor, part=_part(scene, lang))
    return _cut(head), _band(scene, lang)


def notice_drawing(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """완료한 도면이 바뀐 글."""
    return t("도면이 바뀌었어요 — 완료한 도면을 다시 봐 주세요", lang), _band(scene, lang)


def hold_released(scene: Scene, lang: str = KO, *, items: Sequence[str] = ()) -> tuple[str, str]:
    """보류가 풀린 글."""
    what = [t("보류가 풀린 제품: {items}", lang, items=", ".join(items))] if items else []
    return t("보류가 풀렸어요 — 다시 작업하세요", lang), _band(scene, lang, *what, numbers=False)


def _dash(title: str, tail: str) -> str:
    """제목에 "— 덧붙일 글"을 붙인다. 비었으면 제목만."""
    return f"{title} — {tail}" if tail else title


def date_changed(scene: Scene, *, detail: str, left_parts: Iterable[str] = (), lang: str = KO) -> tuple[str, str]:
    """시공일이 가깝게 바뀐 글. 본문에 고객과 남은 공정을 쓴다."""
    steps = _parts(left_parts, lang)
    tail = t("남은 공정: {steps}", lang, steps=steps) if steps else ""
    return _cut(_dash(t("시공일이 당겨졌어요", lang), (detail or "").strip())), _band(scene, lang, tail, numbers=False)


def defect(scene: Scene, *, label: str = "", lang: str = KO) -> tuple[str, str]:
    """불량 글. 사유는 고르는 낱말이라 영어 표로 바꾸고, 표에 없으면 그대로 쓴다."""
    why = t(label.strip(), lang) if (label or "").strip() else ""
    title = _dash(_say("{name}이 불량을 알렸어요", lang, name=scene.actor), why)
    return _cut(title), _band(scene, lang, _when(scene.when, lang), numbers=False)


def rework(scene: Scene, *, sheets: int = 0, steps: Iterable[str] = (), lang: str = KO) -> tuple[str, str]:
    """수정 제작 글. 도면이 있으면 도면 수를, 없으면 다시 할 공정을 붙인다."""
    tail = t("도면 {n}장", lang, n=sheets) if sheets else _parts(steps, lang)
    title = _dash(_say("{name}이 수정 제작으로 되돌렸어요", lang, name=scene.actor), tail)
    return _cut(title), _band(scene, lang, _when(scene.when, lang), numbers=False)


def fix_rejected(scene: Scene, *, reason: str = "", lang: str = KO) -> tuple[str, str]:
    """도면 수정 요청을 반려한 글."""
    return t("도면 수정 요청이 반려됐어요 — 그대로 작업하세요", lang), _band(scene, lang, _reason(reason, lang))


def fix_applied(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """수정 요청이 반영된 글. 이미 멈춰 있던 일이라 "멈추세요"라고 하지 않는다."""
    return t("새 도면이 왔어요 — 다시 시작할 수 있어요", lang), _band(scene, lang)


def unblocked(scene: Scene, lang: str = KO) -> tuple[str, str]:
    """막힌 까닭만 풀린 글. 안 누른 멈춤 알람이 닫힐 때만 보낸다."""
    return t("도면 수정이 취소됐어요 — 다시 작업하세요", lang), _band(scene, lang)


def due_today(customers: Iterable[str], lang: str = KO) -> tuple[str, str]:
    """오늘 나가야 하는데 아직 안 끝난 주문을 알리는 글."""
    names = [str(name or "").strip() or "-" for name in customers]
    return t("오늘 나가는 주문 {n}건이 아직 안 끝났어요", lang, n=len(names)), " · ".join(names)
