"""시공 홈에 보일 시공비 카드를 만든다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.crew_pay.service.phone_daily import BADGE, daily_person
from foms.areas.crew_pay.service.phone_view_lines import digits
from foms.areas.crew_pay.service.settings_phone import PHONE_DAILY, linked_names_from_value, phone_is_hidden, phone_level_of
from foms.areas.crew_pay.service.statements import is_month_closed
from foms.services import datetime_kst
from foms.services.construction.as_installer import account_as_installer
from foms.areas.crew_pay.service import phone_view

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
        # 이번 달 일이 아직 없어도 칸은 0원으로 둔다 — 어디서 보는지 늘 같게.
        kind = "closed" if closed else "wait"
        hero = {"label": f"{int(month[5:7])}월 받으실 돈" if closed else "지금까지 받으실 돈", "net": "0",
                "badge": phone_view.badge(kind, month, None)}
    label = str(hero["label"])
    if label.startswith("지금까지"):   # "12월 지금까지 받으실 돈" (마감된 달 글은 이미 달이 들어 있다)
        label = f"{int(month[5:7])}월 {label}"
    return {"label": label, "net": hero["net"], "badge": hero["badge"]}


def home_pay_card(db: Any, user: Any) -> Optional[dict[str, Any]]:
    """시공 홈 칸 자료 ``{label, net, badge:{kind,text}}``. 붙은 기사님이 아니거나 셈이 안 되면 ``None``."""
    if user is None or getattr(user, "partner_org_id", None) is not None or account_as_installer(user):
        return None   # AS 담당 기사님은 시공비 정산에서 뺀다
    try:
        user_id = int(user.id)
        name = linked_worker_name(db, user_id)
        if name is None:
            return None
        return _card(db, user_id, name)
    except Exception:  # noqa: BLE001 — 홈은 죽으면 안 된다. 칸만 숨기고 로그를 남긴다.
        logger.exception("[INSTALLER_PAY] home card failed")
        return None
