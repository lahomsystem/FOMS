"""설치 시공비 — 달 화면 품목 줄에 회계 체크(``TICK``)를 붙인다(읽기만, 사장님 12-22).

:func:`attach_ticks` 는 ``GET /api/installer-pay/month`` 가 :func:`month_view.month_view` 를 다 만든 **뒤에** 부른다. 그래서
체크는 돈 계산 · 확인 끝 지문(:func:`statements.person_fingerprint`) · 마감 사본 · 기사님 폰 · 엑셀 어디에도 들지 않는다.

품목 줄(``days[].lines[]``)마다 두 칸을 붙인다.

- ``tick`` — 살아 있는 체크 ``{id, by, at, color, mine, second, done}`` 또는 None. ``second`` 는 두 번째로 체크한 사람
  ``{by, at, color, mine}``, ``done`` 은 두 분이 모두 체크했다(확인 완료 — 잠김), ``mine`` 은 보는 사람이 체크했다. ``at`` 은 한국 시각 ``YYYY-MM-DD HH:MM``, ``color`` 는 색 번호.
- ``tick_stale`` — 체크한 뒤 그 줄이 고쳐져 체크가 저절로 풀린 것 ``{id, by, at, what}`` 또는 None(``id`` 는 앞 체크 —
  다시 체크할 때 ``replaces`` 로 보낸다). 다시 체크하면 새 체크가 더 늦으므로 사라진다.

'체크 뒤 고침'은 읽을 때 정한다(행을 쓰지 않는다). 체크보다 늦게 만들어졌거나 무효로 돌린 줄 입력 가운데 그 줄에 걸린 것:

- 품목 고침(``OVERRIDE`` ``ITEM``)은 같은 날 · 기사님 · 주문 · 품목, 시공자 · 분류 정하기 · 시공비 없음 확정은 같은 날 · 주문 · 품목.
- 추가 금액은 화면이 그 금액을 붙이는 줄(같은 품목 → 같은 주문의 첫 줄 → 그날 첫 줄, :func:`month_extras._extra_target`).
- 운임 · 5자 채움 고침(하루 값)은 그 값이 보이는 그날 첫 품목 줄에만.
- 줄 입력 없이 주문 쪽에서 품목 이름 · 자수 · 시공비가 바뀐 것은 체크할 때 받아 둔 줄 내용(``snapshot``)과 견줘 안다(누가인지는 모름).

색 번호: 지금 회계팀(활성 · 팀 ``ACCOUNTING``) 사람을 번호 순으로 세운 자리 ÷ :data:`PALETTE_SIZE` 의 나머지. 회계팀이 아닌
관리자는 따로 정한 색 :data:`ADMIN_COLOR`. 쿼리는 줄 입력 하나 · 사람 하나 — 주문 수와 상관없다.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import and_, or_

from foms.services.datetime_kst import format_datetime_kst
from foms.services.installer_pay.co_freight import mark_locked_mates
from foms.services.installer_pay.line_types import Roster
from foms.services.installer_pay.month_extras import _extra_target
from foms.services.installer_pay.month_view import month_bounds
from foms.services.installer_pay.names import aliases_from_settings, norm_name
from foms.services.installer_pay.tick_marks import KIND_TICK, second_of, snapshot_of
from foms.services.settlement_channel_access import ACCOUNTING_TEAM, is_accounting_or_admin
from foms.services.orders.order_mutation_policy import normalize_team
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
