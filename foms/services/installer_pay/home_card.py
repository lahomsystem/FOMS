"""시공 홈 '이번 달 받으실 돈' 칸 한 장(설계서 2026-12-19 §3.6).

시공비 설정에서 이 계정이 붙은 기사님에게만 값을 만든다. 안 붙은 사람은 설정 한 줄만 읽고 바로 끝낸다(셈 없음).
달 전체 셈은 :mod:`live_cache` 가 5분 기억하는 것을 타고, 어떤 일이 나도 홈이 죽지 않게 로그만 남기고 ``None`` 을 돌려준다.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from foms.services import datetime_kst
from foms.services.construction.as_installer import account_as_installer
from foms.services.installer_pay import phone_view
from foms.services.installer_pay.phone_daily import BADGE, daily_person
from foms.services.installer_pay.phone_view_lines import digits
from foms.services.installer_pay.settings_phone import PHONE_DAILY, linked_names_from_value, phone_is_hidden, phone_level_of
from foms.services.installer_pay.statements import is_month_closed

logger = logging.getLogger(__name__)

PAY_PAGE_ENDPOINT = "installer_pay_web.my_installer_pay"


def linked_worker_name(db: Any, user_id: int) -> Optional[str]:
    """이 계정(user_id)이 붙은 기사님 이름. 안 붙었거나 설정에서 폰을 막아 두었으면 ``None``."""
    value = phone_view.settings_value(db)
    return None if phone_is_hidden(value) else linked_names_from_value(value).get(int(user_id))


def _daily_card(db: Any, month: str, keys: Optional[frozenset[str]]) -> Optional[dict[str, Any]]:
    """가장 최근에 일 마감한 날 하루 금액(이번 달에 없으면 지난달). 아직 없으면 칸을 두지 않는다."""
    person = daily_person(db, month, keys) or daily_person(db, phone_view.shift_month(month, -1), keys)
    if person is None:
        return None
    day = max(person["days"], key=lambda d: str(d.get("day")))
    return {"label": f"{int(day['day'][5:7])}/{int(day['day'][8:10])} 시공비", "net": digits(day.get("total")),
            "badge": {"kind": BADGE, "text": "일 마감"}}


def _card(db: Any, user_id: int, name: str) -> Optional[dict[str, Any]]:
    today = datetime_kst.get_today_kst()
    month = today.strftime("%Y-%m")
    keys = phone_view.linked_keys(db, name)
    if phone_level_of(phone_view.settings_value(db)) == PHONE_DAILY:
        return _daily_card(db, month, keys)
    row = phone_view.my_statement(db, user_id, month, keys)
    closed = row is not None or is_month_closed(db, month)
    view = phone_view.build(db, user_id=user_id, keys=keys, month=month, this_month=month, months=[], row=row,
                            month_closed=closed, ask=None, today=today, link=lambda _m: "")
    hero = view.get("hero")
    if not hero:
        # 이번 달 일이 아직 없어도 칸은 0원으로 둔다(사장님 12-19 "0원으로 보여 주기") — 어디서 보는지 늘 같게.
        kind = "closed" if closed else "wait"
        hero = {"label": f"{int(month[5:7])}월 받으실 돈" if closed else "지금까지 받으실 돈", "net": "0",
                "badge": phone_view.badge(kind, month, None)}
    label = str(hero["label"])
    if label.startswith("지금까지"):   # 시안: "12월 지금까지 받으실 돈" (마감된 달 글은 이미 달이 들어 있다)
        label = f"{int(month[5:7])}월 {label}"
    return {"label": label, "net": hero["net"], "badge": hero["badge"]}


def home_pay_card(db: Any, user: Any) -> Optional[dict[str, Any]]:
    """시공 홈 칸 자료 ``{label, net, badge:{kind,text}}``. 붙은 기사님이 아니거나 셈이 안 되면 ``None``."""
    if user is None or getattr(user, "partner_org_id", None) is not None or account_as_installer(user):
        return None   # AS 담당 기사님은 시공비 정산에서 뺀다(사장님 12-22)
    try:
        user_id = int(user.id)
        name = linked_worker_name(db, user_id)
        if name is None:
            return None
        return _card(db, user_id, name)
    except Exception:  # noqa: BLE001 — 홈은 죽으면 안 된다. 칸만 숨기고 로그를 남긴다.
        logger.exception("[INSTALLER_PAY] home card failed")
        return None
