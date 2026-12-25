"""기사님 본인이 보는 내 시공비 화면의 주소."""

from __future__ import annotations

from flask import abort, g, render_template, request, url_for

from foms.areas.crew_pay.service.linked import _current_linked_name, _settings_value
from foms.areas.crew_pay.service.settings_phone import phone_is_hidden
from foms.areas.crew_pay.service.statement_words import _MONTH_RE
from foms.areas.crew_pay.service.statements import is_month_closed
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services import datetime_kst
from foms.services.installer_pay import phone_view


# --------------------------------------------------------------------------
# 화면
# --------------------------------------------------------------------------
@login_required
def my_installer_pay():
    """기사님 한 사람 · 달 하나의 시공비(기본: 이번 달). 화면 자료는 :func:`phone_view.build` 가 만든다.

    ``?month=YYYY-MM`` 로 달을 고르고, ``&ask=<문의 번호>`` 면 그 문의 줄이 있는 날을 펼친다(내 문의일 때만).
    """
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        abort(403)
    db = get_db()
    if phone_is_hidden(_settings_value(db)):   # 막아 두었으면 옛 명세서도 읽지 않고 안내 한 줄만 보인다
        return render_template("installer_pay/my_statement.html", view=phone_view.hidden_view())
    user_id = int(user.id)
    linked_name = _current_linked_name(fresh=True)
    keys = phone_view.linked_keys(db, linked_name)
    months = phone_view.my_months(db, user_id, keys)
    today = datetime_kst.get_today_kst()
    this_month = today.strftime("%Y-%m")
    asked = request.args.get("month", "")
    month = asked if _MONTH_RE.match(asked) and asked <= this_month else this_month

    def link(target: str) -> str:
        return url_for("installer_pay_web.my_installer_pay", month=target)

    unlinked = linked_name is None and not months
    row = None if unlinked else phone_view.my_statement(db, user_id, month, keys)
    closed = row is not None or (not unlinked and is_month_closed(db, month))
    view = phone_view.build(db, user_id=user_id, keys=keys, month=month, this_month=this_month, months=months,
                            row=row, month_closed=closed, ask=request.args.get("ask"), today=today, link=link,
                            unlinked=unlinked)
    return render_template("installer_pay/my_statement.html", view=view)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_web.my_installer_pay": my_installer_pay,
}
