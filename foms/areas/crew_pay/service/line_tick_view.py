"""줄 확인 표시를 화면에 보일 꼴로 붙인다."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import and_, or_

from foms.areas.crew_pay.schemas.line_types import Roster
from foms.areas.crew_pay.service.co_freight import mark_locked_mates
from foms.areas.crew_pay.service.month_extras import _extra_target
from foms.areas.crew_pay.service.month_view import month_bounds
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.names import aliases_from_settings
from foms.areas.crew_pay.service.tick_marks import KIND_TICK, second_of, snapshot_of
from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.settlement_channel_access import ACCOUNTING_TEAM, is_accounting_or_admin
from models import InstallerPayEntry, User

__all__ = ["ADMIN_COLOR", "PALETTE_SIZE", "attach_ticks", "color_numbers"]

#: 회계팀 색 수(화면 CSS ``s-ipt-c0`` ~ ``s-ipt-c7``). 사람이 더 많으면 앞 색을 다시 쓴다.
PALETTE_SIZE = 8

#: 회계팀이 아닌 관리자 색(``s-ipt-c8``).
ADMIN_COLOR = 8
_RELATED_KINDS = ("OVERRIDE", "WORKER", "CATEGORY", "DISMISS", "EXTRA")

_WHAT = {"ITEM": "시공비 고침", "FILL": "5자 채움 고침", "FREIGHT": "운임 고침", "WORKER": "시공자 바꿈",
         "CATEGORY": "분류 바꿈", "DISMISS": "시공비 없음 확정", "EXTRA": "추가 금액"}
_ORDER_CHANGED = "내용 바뀜"


def color_numbers(users: Iterable[Any]) -> dict[int, int]:
    """사람 행들 → ``{사람 id: 색 번호}``. 회계팀은 번호 순 자리 ÷ 색 수의 나머지, 그 밖(관리자 등)은 :data:`ADMIN_COLOR`."""
    users = list(users)
    team = sorted(int(u.id) for u in users
                  if is_accounting_or_admin(u) and getattr(u, "partner_org_id", None) is None
                  and normalize_team(getattr(u, "team", None)) == ACCOUNTING_TEAM)
    out = {int(u.id): ADMIN_COLOR for u in users}
    out.update({uid: i % PALETTE_SIZE for i, uid in enumerate(team)})
    return out


def _at(value: Optional[datetime]) -> str:
    return format_datetime_kst(value, "%Y-%m-%d %H:%M") or ""


def _what(e: InstallerPayEntry) -> str:
    key = e.override_target if e.kind == "OVERRIDE" else e.kind
    return _WHAT.get(str(key or ""), "고침")


def _events_after(entries: Iterable[InstallerPayEntry], since: datetime) -> list[tuple[datetime, int, str]]:
    """체크(``since``)보다 늦은 만들기 · 무효로 돌리기 → ``[(때, 누른 사람 id, 무엇)]``."""
    out: list[tuple[datetime, int, str]] = []
    for e in entries:
        if e.created_at is not None and e.created_at > since:
            out.append((e.created_at, int(e.created_by_user_id), _what(e)))
        if e.voided_at is not None and e.voided_at > since and e.voided_by_user_id is not None:
            out.append((e.voided_at, int(e.voided_by_user_id), _what(e) + " 취소"))
    return out


class _Index:
    """그 달 줄 입력을 줄 열쇠마다 모아 둔다(체크 · 관련 입력 모두, 무효 포함)."""

    def __init__(self, entries: Iterable[InstallerPayEntry], canon) -> None:
        self.ticks: dict[tuple, InstallerPayEntry] = {}       # 살아 있는 체크(줄마다 하나 — 유일 색인)
        self.by_line: dict[tuple, list] = {}                  # (날, 기사님, 주문, 품목) — 품목 고침
        self.by_item: dict[tuple, list] = {}                  # (날, 주문, 품목) — 시공자 · 분류 · 없음 확정
        self.by_day: dict[tuple, list] = {}                   # (날, 기사님) — 하루 값 고침 · 추가 금액
        for e in entries:
            day = e.work_date.isoformat()
            wk = norm_name(canon(str(e.worker_name or e.worker_key or ""))) if (e.worker_name or e.worker_key) else ""
            if e.kind == KIND_TICK:
                if e.voided_at is None:
                    self.ticks[(day, e.worker_key, e.order_id, str(e.item_ref))] = e
            elif e.kind == "OVERRIDE" and e.override_target == "ITEM":
                self.by_line.setdefault((day, wk, e.order_id, str(e.item_ref)), []).append(e)
            elif e.kind in ("WORKER", "CATEGORY", "DISMISS"):
                self.by_item.setdefault((day, e.order_id, str(e.item_ref)), []).append(e)
            elif e.kind in ("EXTRA", "OVERRIDE"):
                self.by_day.setdefault((day, wk), []).append(e)


def _related(idx: _Index, day: Mapping[str, Any], wk: str, ln: Mapping[str, Any]) -> list[InstallerPayEntry]:
    """그 줄에 걸린 줄 입력(무효 포함)."""
    key = (str(day.get("day")), ln.get("order_id"), str(ln.get("item_ref")))
    found = list(idx.by_line.get((key[0], wk, key[1], key[2]), [])) + list(idx.by_item.get(key, []))
    lines = list(day.get("lines") or [])
    rows = [(x, False) for x in lines] + [(x, True) for x in day.get("as_lines") or []]
    first = rows[0][0] if rows else None
    for e in idx.by_day.get((key[0], wk), []):
        if e.kind == "OVERRIDE":   # 운임 · 5자 채움 — 그날 첫 줄에 보인다
            if first is ln:
                found.append(e)
        elif (_extra_target({"order_id": e.order_id, "item_ref": e.item_ref}, rows) or first) is ln:
            found.append(e)
    return found


def _stale(tick: InstallerPayEntry, related: list, ln: Mapping[str, Any],
           names: Mapping[int, str]) -> Optional[dict[str, Any]]:
    events = _events_after(related, tick.created_at)
    if events:
        at, who, what = max(events, key=lambda x: x[0])
        return {"id": tick.id, "by": names.get(who, ""), "at": _at(at), "what": what}
    saved = tick.snapshot if isinstance(tick.snapshot, dict) else None
    if saved and "item_name" in saved and snapshot_of(saved) != snapshot_of(ln):
        return {"id": tick.id, "by": "", "at": "", "what": _ORDER_CHANGED}
    return None


def lines_of_entry(people: Optional[list], entry: Any,
                   settings: Optional[Mapping[str, Any]]) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    """줄 입력 하나가 걸리는 품목 줄 → ``[(사람, 줄)]``."""
    idx = _Index([entry], Roster(aliases=aliases_from_settings(settings or {})).canon)
    return [(p, ln) for p in people or [] for d in p.get("days") or [] for ln in d.get("lines") or []
            if _related(idx, d, p.get("worker_key"), ln)]


def _user_ids(entries: Iterable[InstallerPayEntry]) -> set[int]:
    ids = {int(e.created_by_user_id) for e in entries}
    ids |= {int(e.voided_by_user_id) for e in entries if e.voided_by_user_id is not None}
    return ids | {second[0] for e in entries if e.kind == KIND_TICK and (second := second_of(e))}


class _Viewer:
    """체크를 화면에 보일 꼴로 바꾼다. ``viewer_id`` 는 지금 보는 사람."""

    def __init__(self, names: Mapping[int, str], colors: Mapping[int, int], viewer_id: Optional[int]) -> None:
        self.names, self.colors, self.viewer_id = names, colors, viewer_id

    def _mark(self, user_id: int, at: datetime) -> dict[str, Any]:
        return {"by": self.names.get(user_id, ""), "at": _at(at), "color": self.colors.get(user_id, ADMIN_COLOR),
                "mine": user_id == self.viewer_id}

    def shown(self, tick: InstallerPayEntry) -> dict[str, Any]:
        second = second_of(tick)
        return {"id": tick.id, **self._mark(int(tick.created_by_user_id), tick.created_at),
                "second": self._mark(*second) if second else None, "done": second is not None}


def attach_ticks(db: Any, month: str, people: Optional[list], settings: Optional[Mapping[str, Any]],
                 viewer_id: Optional[int] = None) -> None:
    """사람 사전들의 품목 줄마다 ``tick`` · ``tick_stale`` 을 붙인다(제자리 고침, 쓰기 없음)."""
    people = people or []
    first, last = month_bounds(month)
    entries = (db.query(InstallerPayEntry)
               .filter(InstallerPayEntry.work_date >= first, InstallerPayEntry.work_date <= last,
                       InstallerPayEntry.kind.in_((KIND_TICK, *_RELATED_KINDS)))
               .order_by(InstallerPayEntry.id).all())
    has_tick = any(e.kind == KIND_TICK and e.voided_at is None for e in entries)
    names: dict[int, str] = {}
    colors: dict[int, int] = {}
    if has_tick:
        ids = _user_ids(entries)
        users = db.query(User).filter(or_(User.id.in_(ids),
                                          and_(User.is_active.is_(True), User.team.isnot(None)))).all()
        names = {int(u.id): str(u.name or "") for u in users}
        colors = color_numbers([u for u in users if u.is_active])
    viewer = _Viewer(names, colors, viewer_id)
    idx = _Index(entries, Roster(aliases=aliases_from_settings(settings or {})).canon)
    for p in people:
        wk = p.get("worker_key")
        for d in p.get("days") or []:
            for ln in d.get("lines") or []:
                tick = idx.ticks.get((str(d.get("day")), wk, ln.get("order_id"), str(ln.get("item_ref"))))
                stale = _stale(tick, _related(idx, d, wk, ln), ln, names) if tick is not None else None
                ln["tick"] = None if tick is None or stale else viewer.shown(tick)
                ln["tick_stale"] = stale
    mark_locked_mates(people)
