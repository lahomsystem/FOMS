"""사람이 낮에 승인한 상담 배우기 지식을 다음 날 새벽까지 기다리지 않고 그날 이어 붙인다.

밤 배우기 시간(host.in_window)에는 돌지 않는다. 그 시간에 승인한 지식은 밤 이어 붙이기(`handoff_learning.link`)가 맡는다.

1. 고르는 지식: 지난 24시간 안에 사람이 승인했고, 다른 지식으로 나가는 연결이 없고, 아직 보내지 않은 지식.
   밤에 지금과 같은 글로 이미 물은 것은 뺀다. 승인하면서 글을 고쳤으면 다시 묻는다.
   하루 부르는 횟수(DAY_CALLS)를 아끼려고 모아서 부른다. 한 번 몫(MAX_ITEMS)이 찼거나, 가장 오래 기다린 지식이
   MAX_WAIT 를 넘겼거나, LATE_HOUR 시 이후일 때만 부른다. 아니면 횟수를 쓰지 않고 이번 바퀴를 건너뛴다.
2. 잇는 규칙: 밤과 같은 함수(link.attach_or_halt)를 쓴다. 규칙을 여기에 따로 만들지 않는다.
3. 기록: 낮 전용 설정 한 줄(STORE_KEY)에 횟수와 보낸 지식의 판을 남긴다. 밤 기록은 읽기만 한다.
4. 멈춤: 부르기가 실패하면 보낸 판은 남기지 않고 횟수만 남긴다. 답이 중간에 끊기면(incomplete) 그날은 더 부르지 않는다.

로그와 결과에는 수와 코드만 담는다.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Sequence

from sqlalchemy import select

from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff.learn_settings import CACHE_FIELD, LINK_DAY_FIELD
from foms.areas.assistant.service.handoff_learning.call_sheet import CallSheet, COUNT_FORMAT, count_values, is_leased, new_counts
from foms.areas.assistant.service.handoff_learning.link_born import LEARN_AGENTS, MAX_SCAN, SOURCE_TYPES, has_out, mark
from foms.areas.assistant.service.learning_ai import off_reason
from foms.areas.assistant.service.settings import PanelSettings
from foms.areas.assistant.service.state import KST
from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.constants import CHANGE_APPLIED, OP_CREATE, STATUS_ACTIVE
from foms.services.brain.store import is_current, kst_day
from foms.areas.assistant.service.handoff_learning import link, orphans, run as host
from models import SystemSetting

logger = logging.getLogger("foms.services.cs_agent.handoff_learning_day")
__all__ = ["DAY_CALLS", "LATE_HOUR", "MAX_WAIT", "STORE_KEY", "day_sources", "night_asked", "run_link_day", "worth_a_call"]
STORE_KEY = "cs_agent_handoff_learn_link_day"

#: 하루 AI 부르기 상한 · 승인 뒤 이어 붙이기를 시도하는 기간.
DAY_CALLS, WINDOW = 3, datetime.timedelta(hours=24)

#: 모아서 부르기(모듈 설명 1) — 가장 오래 기다린 지식이 이 시간을 넘거나 한국 시각 이 시 이후면 한두 건이어도 부른다.
#: 하루 3번이 아침 한두 건짜리 바퀴에 먼저 닳아 오후 승인분이 다음 날로 밀리지 않게 하려는 값이다. 90분 = 15분 바퀴 여섯 번
#: (그 사이 같은 묶음 승인이 이어서 모인다). 22시 = 자정 전 마지막 기회(자정을 넘기면 '그날' 이음으로 세어지지 않는다 — 설계서 6절).
MAX_WAIT, LATE_HOUR = datetime.timedelta(minutes=90), 22


# ── 낮 표(SystemSetting 한 줄) ───────────────────────────────────────────
SHEET = CallSheet(STORE_KEY, "AI 상담팀원 낮에 승인한 지식 그날 이어 붙이기 — 하루 부른 횟수 · 보낸 지식", keeps_sent=True)


# ── 이을 지식 ────────────────────────────────────────────────────────────
def day_sources(session: Any, now: datetime.datetime, sent: frozenset[str]) -> list[Any]:
    """이을 지식(모듈 설명 1) — 지난 24시간 안에 사람이 승인해 생긴 상담 배우기 지식 가운데 나가는 잇기가 없고 보내지 않은 것, 새 것부터."""
    approved = (select(BrainChange.id).where(BrainChange.status == CHANGE_APPLIED, BrainChange.decided_by.is_not(None),
                                             BrainChange.decided_at >= naive_utc(now) - WINDOW))
    rows = [row for row in session.scalars(
        select(BrainObject).where(is_current(BrainObject), BrainObject.status == STATUS_ACTIVE,
                                  BrainObject.created_by.in_(LEARN_AGENTS), BrainObject.item_type.in_(SOURCE_TYPES),
                                  BrainObject.change_id.in_(approved))
        .order_by(BrainObject.recorded_at.desc(), BrainObject.item_key).limit(MAX_SCAN)) if mark(row) not in sent]
    linked = has_out(session, rows)
    rows = [row for row in rows if row.item_key not in linked]
    asked = night_asked(session, rows, host.day_id(now))
    return [row for row in rows if row.item_key not in asked][:link.MAX_ITEMS]


def _edited(change: Any) -> bool:
    """사람이 승인하면서 글 · 이름 · 값을 고쳤나 — 고쳐 넣기가 처음 제안 값을 ``proposed`` 로 남긴다(:func:`.decide._apply_edits`)."""
    fields = change.fields if isinstance(change.fields, dict) else {}
    return any(isinstance(e, dict) and "proposed" in e and e["proposed"] != e.get("after") for e in fields.values())


def night_asked(session: Any, rows: Sequence[Any], day: str) -> set[str]:
    """밤 잇기가 **지금과 같은 글로** 이미 물은 지식 키(모듈 설명 1) — 낮이 또 묻지 않게 거른다. 밤은 두 가지를 적는다.

    (가) 그 밤 보낸 판 표지(``<키>@<판>`` — 승인 대기 카드는 ``<키>@c<카드 번호>``, 밤 표는 그 밤 것만 남는다). 오늘 표에 이 판이 있으면
    밤이 이 글을 물은 것이다(0~7시 승인분을 밤이 집은 경우). 오늘 표에 그 카드 표지가 있고 글을 안 고쳤어도 같다.
    (나) 14일에 한 번 물은 날(:mod:`handoff_learning.orphans` — 키 하나에 날짜 하나, 글 · 판은 없다). 밤이 물은 때 이 판은 아직 없었으니
    **승인 대기 카드를 물은 것**일 때만 이 판과 같은 글이다 — 이 판이 '새로 만들기' 제안이고 그 카드가 물은 날 앞에 있었으며
    글을 고치지 않았을 때. 고쳐 승인했거나 이미 있던 지식을 고친 판이면 밤이 물은 글과 다르니 낮이 다시 묻는다."""
    if not rows:
        return set()
    today = datetime.date.fromisoformat(day)
    night = frozenset(link._doc(session.get(SystemSetting, link.STORE_KEY, populate_existing=True), day)["sent"])  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
    asked = orphans._asked(session.get(SystemSetting, orphans.STORE_KEY, populate_existing=True))  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
    ids = sorted({int(row.change_id) for row in rows if row.change_id is not None})
    changes = {c.id: c for c in session.scalars(select(BrainChange).where(BrainChange.id.in_(ids)))} if ids else {}
    out: set[str] = set()
    for row in rows:
        change = changes.get(row.change_id)
        if mark(row) in night:
            out.add(row.item_key)
        elif change is None or change.op != OP_CREATE or _edited(change):
            continue
        elif f"{row.item_key}@c{change.id}" in night:
            out.add(row.item_key)
        elif row.item_key in asked:
            try:
                since = datetime.date.fromisoformat(asked[row.item_key])
            except ValueError:
                continue
            if (today - since).days < orphans.ASK_EVERY and kst_day(change.created_at) <= since:
                out.add(row.item_key)
    return out


def worth_a_call(picked: Sequence[Any], now: datetime.datetime) -> bool:
    """모아서 부르기(모듈 설명 1) — 보낼 것이 한 번 몫(``MAX_ITEMS``) 이상 · 가장 오래 기다린 것이 :data:`MAX_WAIT` 를 넘음 ·
    한국 시각 :data:`LATE_HOUR` 시 이후 가운데 하나면 부른다."""
    if len(picked) >= link.MAX_ITEMS or now.astimezone(KST).hour >= LATE_HOUR:
        return True
    return naive_utc(now) - min(row.recorded_at for row in picked) > MAX_WAIT


def _plain(cfg: PanelSettings) -> PanelSettings:
    """'아껴 보내기'를 끈 사본 — 낮 걸음은 밤 굳힌 목록 표를 읽지도 쓰지도 않고 지금 목록을 그대로 보낸다."""
    return PanelSettings({**cfg.values, CACHE_FIELD: False}, cfg.version, cfg.fallback_fields)


def run_link_day(session: Any, *, now: datetime.datetime, client: Any = None) -> dict[str, Any]:
    """낮 걸음 한 번(모듈 설명). 커밋한다. 숫자 · 코드만 돌려준다 — 안 돌면 ``{"off": 까닭}``."""
    off, cfg = off_reason(session, LINK_DAY_FIELD)
    if off is not None:
        session.rollback()
        return {"off": off}  # 끔 · 비상 정지 · 초안 끔 · 돈 상한 없음 — 표를 읽지도 쓰지도 않는다
    if host.in_window(now):
        session.rollback()
        return {"off": "night_window"}  # 밤 배우기 창 — 그 시간 승인분은 밤 잇기가 집는다
    day = host.day_id(now)
    doc = SHEET.doc(session.get(SystemSetting, STORE_KEY, populate_existing=True), day)
    if doc["done"] or doc["calls"] >= DAY_CALLS or is_leased(doc, now):
        session.rollback()
        return {"off": "busy" if is_leased(doc, now) else "day_done"}
    picked = day_sources(session, now, frozenset(doc["sent"]))
    if not picked:
        session.rollback()
        return {"off": "no_items"}
    if not worth_a_call(picked, now):
        session.rollback()
        return {"off": "gathering"}  # 더 모일 때까지 이번 바퀴는 건너뛴다 — 횟수 · 표는 그대로
    marks = [mark(row) for row in picked]
    calls = SHEET.claim(session, day, now, DAY_CALLS, marks)
    if calls is None:
        return {"off": "busy"}
    counts = new_counts(day, calls)
    link.attach_or_halt(session, picked, cfg=_plain(cfg), day=day, now=now, client=client, counts=counts, hl=host)
    SHEET.finish(session, day, marks if counts["halted"] is None else [], done=counts["halted"] == "incomplete")  # 끊김은 그날 닫는다
    if counts["halted"] is None:
        orphans.remember(session, picked, day)  # 밤 외톨이 채우기가 14일 안에 같은 지식을 다시 묻지 않게
    counts["dropped"] = dict(sorted(counts["dropped"].items()))
    logger.info("[CS 낮 붙이기] " + COUNT_FORMAT, *count_values(day, counts))
    return counts
