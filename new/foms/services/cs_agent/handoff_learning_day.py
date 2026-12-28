"""낮에 사람이 승인한 상담 배우기 지식을 그날 이어 붙이기(설계 글 ``docs/specs/2026-12-12-learn-link-day_SPEC.md``).

밤 이어 붙이기(:mod:`.handoff_learning_link`)는 그날 0시 뒤에 생긴 지식만 집어서, 사람이 낮에 승인한 지식은 다음 날 새벽에야 이어지고
"그날" 세어지지 않았다(운영 30일 실측 — 12-10 승인 묶음 53개 가운데 그날 이어진 것 0개). 이 걸음이 그 빈틈을 메운다.

**도는 때**: 15분 바퀴의 학습 몫(:func:`.learning_pass.run_learning`)에서 한 걸음. 한국 시각 0~7시(밤 배우기 창)에는 돌지 않는다 —
그 시간 승인분은 밤 잇기가 집는다. 승인 요청(web)과 승인 커밋에는 손대지 않는다 — 모델은 WORKER 에서만 부른다.

1. **고르는 지식**: 지금 판이 지난 24시간 안에 **사람이 승인해서** 생긴(그 판을 만든 제안의 ``decided_by`` 가 사람 — 저절로 넣은 것은
   ``None``) 상담 배우기 지식(:data:`.handoff_learning_link.LEARN_AGENTS` · ``SOURCE_TYPES``) 가운데 나가는 잇기가 없고 낮 표에서
   아직 보내지 않은 것. **밤이 지금과 같은 글로 이미 물은 것은 뺀다**(:func:`night_asked` — 승인하면서 글을 고친 것만 다시 묻는다).
   새 것부터 한 번에 ``MAX_ITEMS`` 개. **모아서 부른다**(:func:`worth_a_call`): 보낼 것이 ``MAX_ITEMS`` 개 이상이거나 가장 오래 기다린
   것이 :data:`MAX_WAIT` 를 넘었거나 한국 시각 :data:`LATE_HOUR` 시 이후일 때만 부르고, 아니면 이번 바퀴는 건너뛴다(횟수 안 씀).
2. **판정 · 넣는 길**: 밤 잇기와 같은 함수(:func:`.handoff_learning_link._attach` 와 그 아래 글자 맞춤 · 바로 넣기 조건 · 대상 거르기 ·
   제안 넣기)를 지식 목록만 바꿔 그대로 쓴다 — 규칙은 한 벌. 7.2 는 풀지 않는다(글자 맞춤과 AI 가 같은 대상을 말하고 바로 넣어도 되는
   종류일 때만 AI 이름으로 바로, 나머지는 열린 제안). 바로 넣기는 '배운 것 바로 반영'이 켜져 있을 때만 된다.
3. **표**: 낮 전용 설정 표 한 줄(:data:`STORE_KEY` — ``day`` · ``calls`` · ``lease`` · ``sent``)이다. 밤 표(보낸 판 · 굳힌 목록)는 읽지도
   쓰지도 않는다 — 굳힌 목록(아껴 보내기)은 이 걸음에서 쓰지 않고 지금 목록을 그대로 보낸다. AI 를 부르기 전에 횟수부터 남기고(하루
   :data:`DAY_CALLS` 번), 보낸 판 표지(``<키>@<판>``)는 날이 바뀌어도 지우지 않아 같은 판을 다시 묻지 않는다. 부르기가 끝나면
   :func:`.handoff_learning_orphans.remember` 에 적어 밤 외톨이 채우기가 14일 안에 같은 지식을 다시 묻지 않게 한다. 밤 표는 읽기만 한다
   (오늘 보낸 판 표지 — 밤이 같은 글로 물었는지 보려는 것).
4. **돈 · 끊김**: :func:`.learning_brain.call_learning` 이 학습 돈 상한 · 하루 돈 상한을 밤 배우기와 같이 센다. 모자라거나 부르기가
   실패하면 넣지 않고 판 표지도 남기지 않는다(횟수만 남아 하루 상한이 다시 부르기를 막는다). 답이 출력 상한에 끊기면(``incomplete``)
   같은 묶음을 또 보내도 또 끊기니 밤처럼 그날을 닫는다(``done`` — 그날 더 부르지 않는다).

로그 · 결과에는 숫자 · 코드만 싣는다(글 · 이름 · 키 없음).
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.constants import CHANGE_APPLIED, OP_CREATE, STATUS_ACTIVE
from foms.services.brain.store import is_current, kst_day
from foms.services.cs_agent import handoff_learning as host
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent import handoff_learning_orphans as orphans
from foms.services.cs_agent.brain_spend import BrainError
from foms.services.cs_agent.channel_read import naive_utc
from foms.services.cs_agent.handoff_learn_settings import CACHE_FIELD, LINK_DAY_FIELD
from foms.services.cs_agent.handoff_learning_link_born import LEARN_AGENTS, MAX_SCAN, SOURCE_TYPES, has_out, mark
from foms.services.cs_agent.learning_brain import off_reason
from foms.services.cs_agent.settings import PanelSettings
from foms.services.cs_agent.state import KST
from models import SystemSetting

logger = logging.getLogger(__name__)

__all__ = ["DAY_CALLS", "LATE_HOUR", "MAX_WAIT", "STORE_KEY", "day_sources", "night_asked", "run_link_day", "worth_a_call"]

STORE_KEY = "cs_agent_handoff_learn_link_day"
#: 하루 AI 부르기 상한 · 승인 뒤 이어 붙이기를 시도하는 기간 · 표에 두는 보낸 판 표지 상한 · 부르는 동안의 잠깐 잠금.
DAY_CALLS, WINDOW, MAX_SENT = 3, datetime.timedelta(hours=24), 400
LEASE = datetime.timedelta(minutes=10)
#: 모아서 부르기(모듈 설명 1) — 가장 오래 기다린 지식이 이 시간을 넘거나 한국 시각 이 시 이후면 한두 건이어도 부른다.
#: 하루 3번이 아침 한두 건짜리 바퀴에 먼저 닳아 오후 승인분이 다음 날로 밀리지 않게 하려는 값이다. 90분 = 15분 바퀴 여섯 번
#: (그 사이 같은 묶음 승인이 이어서 모인다). 22시 = 자정 전 마지막 기회(자정을 넘기면 '그날' 이음으로 세어지지 않는다 — 설계서 6절).
MAX_WAIT, LATE_HOUR = datetime.timedelta(minutes=90), 22


# ── 낮 표(SystemSetting 한 줄) ───────────────────────────────────────────
def _doc(row: Any, day: str) -> dict[str, Any]:
    """저장 값 → ``{"day", "calls", "lease", "sent", "done"}`` 사본(다른 날이면 횟수 · 잠금 · 닫음은 새 날 값 — 보낸 판 표지는 남긴다)."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    sent = [s for s in value.get("sent") or [] if isinstance(s, str)] if isinstance(value.get("sent"), list) else []
    if value.get("day") != day:
        return {"day": day, "calls": 0, "lease": None, "sent": sent, "done": False}
    calls = value.get("calls") if isinstance(value.get("calls"), int) and not isinstance(value.get("calls"), bool) else 0
    lease = value.get("lease") if isinstance(value.get("lease"), str) else None
    return {"day": day, "calls": max(0, calls), "lease": lease, "sent": sent, "done": value.get("done") is True}


def _leased(doc: dict[str, Any], now: datetime.datetime) -> bool:
    """다른 낮 부르기가 아직 도는가."""
    try:
        return doc["lease"] is not None and datetime.datetime.fromisoformat(doc["lease"]) > now
    except ValueError:
        return False


def _locked(session: Any) -> Any:
    """표 줄을 잠가 읽는다(없으면 먼저 만들어 커밋 — 두 컨테이너가 같이 만들면 하나만 남는다)."""
    if session.get(SystemSetting, STORE_KEY) is None:
        session.add(SystemSetting(setting_key=STORE_KEY, setting_value={},
                                  description="AI 상담팀원 낮에 승인한 지식 그날 이어 붙이기 — 하루 부른 횟수 · 보낸 지식"))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
    return session.get(SystemSetting, STORE_KEY, populate_existing=True, with_for_update=True)


def _put(row: Any, doc: dict[str, Any]) -> None:
    row.setting_value = doc
    flag_modified(row, "setting_value")


def _claim(session: Any, day: str, now: datetime.datetime, marks: Sequence[str]) -> Optional[int]:
    """한 번 더 불러도 되면 횟수 · 잠깐 잠금을 남기고(커밋) 오늘 몇 번째인지 — 상한 · 다른 부르기 중 · 고른 지식을 그 사이 다른 쪽이
    보냈으면 · 그날을 닫았으면 ``None``."""
    row = _locked(session)
    doc = _doc(row, day)
    if doc["done"] or doc["calls"] >= DAY_CALLS or _leased(doc, now) or set(marks) & set(doc["sent"]):
        session.rollback()
        return None
    _put(row, {**doc, "calls": doc["calls"] + 1, "lease": (now + LEASE).isoformat()})
    session.commit()
    return doc["calls"] + 1


def _finish(session: Any, day: str, marks: Sequence[str], *, done: bool = False) -> None:
    """잠금을 풀고 보낸 판 표지를 남긴다(커밋). ``done`` 이면 그날을 닫는다(답이 끊김)."""
    row = _locked(session)
    doc = _doc(row, day)
    _put(row, {**doc, "sent": list(dict.fromkeys([*doc["sent"], *marks]))[-MAX_SENT:], "lease": None,
               "done": doc["done"] or done})
    session.commit()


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
    (나) 14일에 한 번 물은 날(:mod:`.handoff_learning_orphans` — 키 하나에 날짜 하나, 글 · 판은 없다). 밤이 물은 때 이 판은 아직 없었으니
    **승인 대기 카드를 물은 것**일 때만 이 판과 같은 글이다 — 이 판이 '새로 만들기' 제안이고 그 카드가 물은 날 앞에 있었으며
    글을 고치지 않았을 때. 고쳐 승인했거나 이미 있던 지식을 고친 판이면 밤이 물은 글과 다르니 낮이 다시 묻는다."""
    if not rows:
        return set()
    today = datetime.date.fromisoformat(day)
    night = frozenset(link._doc(session.get(SystemSetting, link.STORE_KEY, populate_existing=True), day)["sent"])  # noqa: SLF001
    asked = orphans._asked(session.get(SystemSetting, orphans.STORE_KEY, populate_existing=True))  # noqa: SLF001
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


def _counts(day: str, calls: int) -> dict[str, Any]:
    return {"day": day, "items": 0, "calls": calls, "ai": 0, "matched": 0, "auto": 0, "proposed": 0, "dropped": {}, "same": 0,
            "clash": 0, "halted": None, "cache_read": 0, "cache_write": 0, "refused_lines": 0}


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
    doc = _doc(session.get(SystemSetting, STORE_KEY, populate_existing=True), day)
    if doc["done"] or doc["calls"] >= DAY_CALLS or _leased(doc, now):
        session.rollback()
        return {"off": "busy" if _leased(doc, now) else "day_done"}
    picked = day_sources(session, now, frozenset(doc["sent"]))
    if not picked:
        session.rollback()
        return {"off": "no_items"}
    if not worth_a_call(picked, now):
        session.rollback()
        return {"off": "gathering"}  # 더 모일 때까지 이번 바퀴는 건너뛴다 — 횟수 · 표는 그대로
    marks = [mark(row) for row in picked]
    calls = _claim(session, day, now, marks)
    if calls is None:
        return {"off": "busy"}
    counts = _counts(day, calls)
    try:
        link._attach(session, picked, cfg=_plain(cfg), day=day, now=now, client=client, counts=counts, hl=host)  # noqa: SLF001
    except BrainError as exc:  # 돈 상한 · 부르기 실패 — 넣지 않는다(까닭은 로그에)
        session.rollback()
        counts["halted"] = exc.code
    _finish(session, day, marks if counts["halted"] is None else [], done=counts["halted"] == "incomplete")  # 끊김은 그날 닫는다
    if counts["halted"] is None:
        orphans.remember(session, picked, day)  # 밤 외톨이 채우기가 14일 안에 같은 지식을 다시 묻지 않게
    counts["dropped"] = dict(sorted(counts["dropped"].items()))
    logger.info("[CS 낮 붙이기] day=%s items=%d calls=%d ai=%d matched=%d auto=%d proposed=%d dropped=%s same=%d clash=%d "
                "halted=%s cache_read=%d cache_write=%d refused_lines=%d", day, counts["items"], counts["calls"], counts["ai"],
                counts["matched"], counts["auto"], counts["proposed"], counts["dropped"], counts["same"], counts["clash"],
                counts["halted"], counts["cache_read"], counts["cache_write"], counts["refused_lines"])
    return counts
