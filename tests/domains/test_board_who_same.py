"""'내 담당'을 켜 둔 사람과 현황판에 못 들어오는 사람에게도 새 현황판의 답이 옛것과 같은지 본다."""

from __future__ import annotations

import pytest

from db import db_session
from foms.services.common.erp_mine_filter import ERP_MINE_ONLY_COOKIE
from models import User
from tests.domains.test_board_page_same import PC, PHONE, URL, _hold, ask, phone_shell, world  # noqa: F401 — 준비물을 함께 쓴다
from tests.domains.test_history_same import _log_in


@pytest.mark.parametrize("device", [PHONE, PC], ids=["phone", "pc"])
@pytest.mark.parametrize("role, team", [("ADMIN", None), ("STAFF", "SALES"), ("FREELANCER", "SALES")])
def test_mine_cookie_is_the_same(client, ask, world, phone_shell, device, role, team) -> None:  # noqa: F811
    _log_in(client, world, role, team)
    _hold(client, device)
    client.set_cookie(ERP_MINE_ONLY_COOKIE, "1", domain="localhost")
    for address in ("", "view=queue", "page=2", "q=김가나", "q=없는말", "stage=실측", "risk=balance_due", "mine=0", f"focus_order={world['past']}"):
        assert ask(f"{URL}?{address}").status in (200, 302)


@pytest.mark.parametrize("who", ["시공팀", "협력사", "생산팀"])
def test_other_people_get_the_same(client, ask, world, who) -> None:  # noqa: F811
    team = {"시공팀": "CONSTRUCTION", "생산팀": "PRODUCTION"}.get(who, "SALES")
    _log_in(client, world, "STAFF", team)
    if who == "협력사":
        with client.session_transaction() as session:
            user_id = session["user_id"]
        user = db_session.get(User, user_id)
        user.role, user.team, user.partner_org_id = "PARTNER", None, world["partner"]
        db_session.commit()
    addresses = [URL, f"{URL}?q=김가나", f"{URL}?alert_type=production_d2"]
    addresses += [f"{URL}/{path}" for path in ("field-ops", "field-calendar", "calendar-colors")]
    addresses += [f"{URL}/tablet-sheet/{world[order]}" for order in ("photo", "plain", "gone")]
    found = {address: ask(address) for address in addresses}
    assert (found[URL].status == 200) == (who == "생산팀")
