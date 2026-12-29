"""보류를 화면 글로 만든다. 이미 읽은 주문만 쓰고 조회하지 않는다.

공장 화면의 줄까지 여기를 부르므로, 알림이나 일정처럼 큰 모듈은 들이지 않는다(서로 맞물려 앱이 뜨지 않는다).
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.core.clock import get_today_kst
from foms.services.datetime_kst import format_datetime_kst
from foms.services.order_hold.access import is_owned_by_partner
from foms.services.order_hold.items import held_lines, names_of
from foms.services.order_hold.scope import NONE, SOME, hold_scope, read_hold_doc

#: 협력사가 고르고 보는 본사. 저장할 때 그 단계를 맡은 우리 팀으로 바꾼다.
HEAD_OFFICE = {"kind": "team", "id": "HQ", "name": "본사"}

_WEEKDAYS = "월화수목금토일"


def with_particle(name: str) -> str:
    """이름 뒤에 '이'나 '가'를 붙인다. 마지막 글자에 받침이 있으면 '이'다."""
    code = ord(name[-1]) - ord("가")
    has_final = 0 <= code < 11172 and code % 28 != 0
    return f"{name}{'이' if has_final else '가'}"


def short_date(iso: str) -> str:
    """``2027-01-04`` 를 ``1/4(월)`` 로 적는다."""
    day = datetime.date.fromisoformat(iso)
    return f"{day.month}/{day.day}({_WEEKDAYS[day.weekday()]})"


def _days_held(held_on: str) -> int:
    return (get_today_kst() - datetime.date.fromisoformat(held_on)).days if held_on else 0


def show_hold(sd: dict[str, Any], status: Any, partner_org_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    """지금 보류. 보류하지 않았으면 None 이다. 이미 읽은 주문만 쓰고 조회하지 않아 목록에서도 부른다.

    ``partner_org_id`` 를 주면 그 협력사에 보일 모양이다. 직원 메모를 싣지 않고, 다른 담당은 '본사'로 바꾼다.
    """
    scope, hold = hold_scope(sd, status), read_hold_doc(sd)
    if scope == NONE:
        return None
    held_on = format_datetime_kst(hold.get("held_at"), "%Y-%m-%d") or "" if hold.get("held_at") else ""
    check_date = hold.get("check_date") or ""
    shown = {
        "scope": scope, "reason": hold.get("reason") or "", "owner": hold.get("owner"), "check_date": check_date,
        "is_overdue": bool(check_date) and check_date < get_today_kst().isoformat(),
        "held_on": held_on, "days": _days_held(held_on), "stage": hold.get("stage") or "",
        "items": names_of(held_lines(sd, status)) if scope == SOME else [],
        "was_construction_date": hold.get("was_construction_date") or "",
    }
    if partner_org_id is None:
        return {**shown, "by_side": hold.get("by_side") or "staff", "memo": hold.get("memo") or "",
                "partner_memo": hold.get("partner_memo") or ""}
    owner = hold["owner"] if is_owned_by_partner(sd, partner_org_id) else HEAD_OFFICE
    return {**shown, "owner": owner, "memo": hold.get("partner_memo") or ""}


def hold_words(sd: dict[str, Any], status: Any, partner_org_id: Optional[int] = None) -> Optional[dict[str, Any]]:
    """보류 표와 까닭에 쓸 글. 보류하지 않았으면 None 이다. ``partner_org_id`` 를 주면 그 협력사에 보일 글이다."""
    hold = show_hold(sd, status, partner_org_id)
    if hold is None:
        return None
    return {
        "tag": "일부 보류" if hold["scope"] == SOME else "보류", "why": hold["reason"] or "까닭 없음", "since": _since(hold),
        "only": ", ".join(hold["items"]), "check": _check_text(hold), "is_overdue": hold["is_overdue"],
    }


def _since(hold: dict[str, Any]) -> str:
    """보류한 지 며칠째인지. 언제 보류했는지 모르는 옛 보류는 빈 글이다."""
    if not hold["held_on"]:
        return ""
    return f"{hold['days']}일째" if hold["days"] > 0 else "오늘부터"


def _check_text(hold: dict[str, Any]) -> str:
    """누가 언제 다시 확인하는지."""
    if not hold["check_date"]:
        return ""
    name = (hold["owner"] or {}).get("name") or "담당"
    left = (datetime.date.fromisoformat(hold["check_date"]) - get_today_kst()).days
    if left < 0:
        return f"{name} 확인일이 {-left}일 지났습니다"
    if left == 0:
        return f"오늘 {with_particle(name)} 다시 확인합니다"
    return f"{with_particle(name)} {short_date(hold['check_date'])}에 다시 확인합니다"
