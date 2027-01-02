"""설치 시공비 — 일 마감 · 일 마감 풀기(사장님 12-27 "더블체크 완료 되야 당일 마감 · 일 마감 후 시공자들에게 보이게").

- 그날 품목 줄마다 회계 체크가 두 분씩 있고(체크 뒤 고친 줄은 안 된 것으로 센다) 확인 필요가 없어야 마감한다.
  남았으면 강제 마감(``force``)만 되고, 무엇이 남았는지 함께 적어 둔다(사장님 12-28).
- 마감하면 기사님마다 그날 내역을 굳혀 저장한다. 폰은 이 굳힌 내역만 보인다(:mod:`phone_daily`). 손님 이름 · 주소 · 전화 ·
  1자 단가는 넣지 않는다.
- 마감한 날은 줄 입력 · 체크를 고칠 수 없다(:mod:`entries` 가 막는다). 풀면 폰에서도 그날이 사라진다.
- 마감 뒤에 주문이 바뀌어 금액이 달라진 기사님은 ``changed`` 로 알린다. 폰은 마감 때 금액 그대로다.

달 마감 · 확인 끝과는 따로다. 잠금은 줄 입력 · 달 마감과 같다(설정 줄 ``FOR UPDATE`` 먼저). 커밋은 부르는 쪽이 한다.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any, Iterable, Mapping, Optional

from foms.core.settings import SettingConflictError, write_setting
from foms.services import datetime_kst
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.installer_pay.closing import ClosingError
from foms.services.installer_pay.day_close_rows import CLOSE_PREFIX, ROWS_PREFIX, closed_days, is_day_closed
from foms.services.installer_pay.line_tick_view import attach_ticks
from foms.services.installer_pay.month_view import month_view
from foms.services.installer_pay.settings import load_settings_locked
from foms.services.installer_pay.statements import _day_part, is_month_closed
from models import User

_MONTH_CLOSED = "이미 마감한 달입니다. 고칠 것이 있으면 관리자가 마감을 풀어 주세요."
_DAY_KEYS = ("day", "units", "units_filled", "units_floor", "min_units", "fill", "fill_overridden", "fill_auto", "freight",
             "freight_overridden", "freight_auto", "far_km", "total")
_LINE_KEYS = {
    "lines": ("order_id", "item_name", "units", "item_units", "amount", "checks", "counts_for_day", "overridden",
              "units_overridden", "override_entry_id", "auto_amount", "remake_half",
              "shared_units", "shared_people"),
    "as_lines": ("order_id", "worker", "amount", "absent", "checks", "as_content"),
    "remake_lines": ("order_id", "items", "amount", "decided"),
    "manuals": ("order_id", "item_name", "units", "work", "freight"),
    "extras": ("order_id", "amount"),
}


def _day(value: Any) -> date:
    try:
        return date.fromisoformat(str(value or "").strip())
    except ValueError:
        raise ClosingError("날을 2026-12-27 처럼 보내 주세요.") from None


def _pick(row: Mapping[str, Any], keys: Iterable[str]) -> dict[str, Any]:
    return {k: row[k] for k in keys if k in row}


def _frozen_day(d: Mapping[str, Any]) -> dict[str, Any]:
    """폰에 보일 칸만 골라 담은 그날 내역."""
    out = _pick(d, _DAY_KEYS)
    for name, keys in _LINE_KEYS.items():
        out[name] = [_pick(x, keys) for x in d.get(name) or [] if isinstance(x, Mapping)]
    for line, source in zip(out["lines"], d.get("lines") or []):
        line["co_workers"] = [{"worker": c.get("worker")} for c in source.get("co_workers") or [] if isinstance(c, Mapping)]
    return out


def _print(d: Mapping[str, Any]) -> str:
    """그날 내역이 바뀌었는지 견주는 지문."""
    raw = json.dumps(_day_part(d), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _people_of_day(people: Optional[list], day: str) -> dict[str, tuple[Mapping[str, Any], Mapping[str, Any]]]:
    return {p["worker_key"]: (p, d) for p in people or [] for d in p.get("days") or [] if d.get("day") == day}


def _never(day: str, today: date, people: int) -> list[str]:
    """강제로도 마감할 수 없는 까닭."""
    if day > today.isoformat():
        return ["아직 오지 않은 날은 마감할 수 없습니다."]
    return [] if people else ["이 날은 시공 내역이 없습니다."]


def _left(left: int, checks: int) -> list[str]:
    """남은 확인. 강제 마감하면 그대로 두고 마감한다."""
    out = []
    if left:
        out.append(f"두 분이 모두 체크하지 않은 줄이 {left}줄 남아 있습니다.")
    if checks:
        out.append(f"확인 필요가 {checks}건 남아 있습니다.")
    return out


def day_status(data: Mapping[str, Any], day: str, saved: Optional[Mapping[str, Any]], *, today: date) -> dict[str, Any]:
    """그날 체크가 얼마나 됐는지 · 마감했는지 · 마감할 수 있는지. ``data`` 는 체크까지 붙인 달 화면 자료다."""
    rows = _people_of_day(data.get("people"), day)
    lines = [ln for _p, d in rows.values() for ln in d.get("lines") or []]
    ticked = sum(1 for ln in lines if (ln.get("tick") or {}).get("done"))
    checks = sum(1 for c in data.get("checks") or [] if c.get("day") == day)
    never = _never(day, today, len(rows))
    blocked = never or _left(len(lines) - ticked, checks)
    is_open = saved is None and not data.get("closed")
    out = {"day": day, "closed": saved is not None, "at": "", "by": "", "people": len(rows), "lines": len(lines),
           "ticked": ticked, "checks": checks, "blocked": blocked, "changed": [],
           "can_close": is_open and not blocked, "can_force": is_open and bool(blocked) and not never}
    if saved is None:
        return out
    kept = saved.get("people") or {}
    if not data.get("closed"):
        changed = [p.get("worker") for key, (p, d) in rows.items() if (kept.get(key) or {}).get("print") != _print(d)]
        changed += [one.get("worker") for key, one in kept.items() if key not in rows]
        out["changed"] = sorted(str(name) for name in changed)
    return {**out, "at": saved.get("at") or "", "by": saved.get("by_name") or ""}


def attach_day_closes(db: Any, month: str, data: dict[str, Any], day: Optional[str], *, whole: bool,
                      today: Optional[date] = None) -> None:
    """달 화면 자료에 ``day_closes``(마감한 날들)와 ``day_close``(고른 날의 상태)를 붙인다.

    기사님이나 시공 끝으로 거른 화면이면 그날 줄이 다 있지 않아 ``day_close`` 를 붙이지 않는다(``whole=False``).
    """
    saved = closed_days(db, month)
    data["day_closes"] = {one: {"at": v.get("at") or "", "by": v.get("by_name") or "", "forced": bool(v.get("forced"))}
                          for one, v in saved.items()}
    data["day_close"] = (day_status(data, day, saved.get(day), today=today or datetime_kst.get_today_kst())
                         if day and whole else None)


def _lock_open_month(db: Any, day: date) -> dict[str, Any]:
    _version, settings = load_settings_locked(db)
    if is_month_closed(db, day.strftime("%Y-%m")):
        raise ClosingError(_MONTH_CLOSED, 409)
    return settings


def _stamp(actor_user_id: int) -> dict[str, Any]:
    return {"at": format_datetime_kst(now_utc_naive(), "%Y-%m-%d %H:%M"), "by": int(actor_user_id)}


def _save(db: Any, day: str, value: dict[str, Any], people: dict[str, Any]) -> None:
    try:
        write_setting(db, CLOSE_PREFIX + day, value, description="설치 시공비 일 마감")
        write_setting(db, ROWS_PREFIX + day, {"people": people}, description="설치 시공비 일 마감 내역(기사님 폰)")
    except SettingConflictError:
        raise ClosingError("그사이 다른 사람이 같은 날을 마감했습니다. 화면을 새로 고쳐 주세요.", 409) from None


def close_day(db: Any, day: Any, *, actor_user_id: int, force: bool = False, today: Optional[date] = None) -> dict[str, Any]:
    """그날을 마감하고 기사님마다 그날 내역을 굳힌다. 확인할 것이 남았으면 409 이고, ``force`` 면 남은 것을 적어 두고 마감한다."""
    when = _day(day)
    text, month = when.isoformat(), when.strftime("%Y-%m")
    today = today or datetime_kst.get_today_kst()
    settings = _lock_open_month(db, when)
    if is_day_closed(db, when):
        raise ClosingError("이미 일 마감한 날입니다.", 409)
    data = month_view(db, month, today=today)
    attach_ticks(db, month, data.get("people"), settings)
    status = day_status(data, text, None, today=today)
    if not (status["can_close"] or (force and status["can_force"])):
        raise ClosingError(" ".join(status["blocked"]) or "아직 마감할 수 없습니다.", 409, {"day_close": status})
    rows = _people_of_day(data["people"], text)
    actor = db.get(User, int(actor_user_id))
    value = {**_stamp(actor_user_id), "closed": True, "by_name": str(getattr(actor, "name", "") or ""),
             "people": {key: {"worker": p.get("worker"), "print": _print(d)} for key, (p, d) in rows.items()}}
    if status["blocked"]:
        value["forced"] = status["blocked"]
    frozen = {key: {"worker": p.get("worker"), "day": _frozen_day(d)} for key, (p, d) in rows.items()}
    _save(db, text, value, frozen)
    return {"day": text, "people": len(rows), "lines": status["lines"],
            "total": sum(int(d.get("total") or 0) for _p, d in rows.values()),
            **({"forced": status["blocked"]} if status["blocked"] else {})}


def reopen_day(db: Any, day: Any, *, actor_user_id: int) -> dict[str, Any]:
    """일 마감을 푼다. 굳힌 내역은 지워서 폰에서도 사라지고, 누가 풀었는지는 감사 기록(부르는 쪽)에 남는다."""
    when = _day(day)
    _lock_open_month(db, when)
    text = when.isoformat()
    saved = closed_days(db, text[:7]).get(text)
    if saved is None:
        raise ClosingError("일 마감하지 않은 날입니다.", 409)
    _save(db, text, {**_stamp(actor_user_id), "closed": False}, {})
    return {"day": text, "people": len(saved.get("people") or {})}
