"""협력사 거래명세서 — 화면과 답의 겉모양(없는 것은 404, 남겨 두지 않는 답, 고른 협력사, 옵션 채우기가 덮어쓰는 줄)."""
from __future__ import annotations

from db import db_session
from models import Notification, Order, OrderItemOption, PartnerOrg
from tests.security.partner_fixtures import world  # noqa: F401 — 시험 준비물
from tests.security.test_partner_item_options import _item, _rows, priced  # noqa: F401 — 시험 준비물
from tests.security.test_partner_option_fill import _body, _old_order, _uids
from tests.security.test_partner_statement_reminder import NOW, _bare_order
from tests.security.test_partner_statements import API, _confirmed_order, _cs, _draft
from tests.support.partner_bills_paths import remind_unissued_partner_statements

PAGES = "/erp/partner-statements"
PAY = "/api/partner-payments"
NO_STORE = "private, no-store"


def _made(app, w, client):
    oid = _confirmed_order(app, w, [_item(lines=[{"key": "r4", "qty": 1}])])
    return oid, _draft(client, oid)


def test_answers_have_three_fields_and_are_not_kept(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    _made(app, priced, cs)
    for url in (f"{API}/pending", f"{PAY}?org_id={priced['org_a']}"):
        answer = cs.get(url)
        body = answer.get_json()
        assert set(body) == {"success", "data", "error"}, url
        assert body["success"] is True and body["error"] is None, url
        assert answer.headers["Cache-Control"] == NO_STORE, url


def test_pages_are_not_kept_by_the_browser(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    oid, data = _made(app, priced, cs)
    for url in (f"{PAGES}/{data['id']}", f"{PAGES}/{data['id']}/print", f"{PAGES}/orders/{oid}/options", f"{PAGES}/width-presets"):
        page = cs.get(url)
        assert page.status_code == 200, url
        assert page.headers["Cache-Control"] == NO_STORE, url


def test_print_of_a_missing_statement_is_404(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    _oid, data = _made(app, priced, cs)
    assert cs.get(f"{PAGES}/{data['id']}/print").status_code == 200  # 대조군
    assert cs.get(f"{PAGES}/{data['id'] + 999}/print").status_code == 404


def test_fill_page_only_for_a_live_partner_order(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    assert f'data-order="{oid}"' in cs.get(f"{PAGES}/orders/{oid}/options").get_data(as_text=True)  # 대조군
    assert cs.get(f"{PAGES}/orders/{oid + 999}/options").status_code == 404
    order = db_session.get(Order, oid)
    order.status = "DELETED"
    db_session.commit()
    assert cs.get(f"{PAGES}/orders/{oid}/options").status_code == 404


def test_list_page_marks_even_the_first_order(app):
    assert 'data-ps-focus-order="1"' in _cs(app).get(f"{PAGES}?order=1").get_data(as_text=True)


def test_width_page_opens_the_asked_partner_or_the_first_by_name(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    orgs = db_session.query(PartnerOrg).order_by(PartnerOrg.name).all()
    assert len(orgs) >= 2
    for query, wanted in (("", orgs[0]), (f"?org={orgs[-1].id}", orgs[-1]), ("?org=999999", orgs[0])):
        html = cs.get(f"{PAGES}/width-presets{query}").get_data(as_text=True)
        assert [o.id for o in orgs if f'<option value="{o.id}" selected>' in html] == [wanted.id], query


def test_option_fix_with_a_list_is_refused(app, priced):  # noqa: F811 — 시험 준비물
    cs = _cs(app)
    _oid, data = _made(app, priced, cs)
    answer = cs.post(f"{API}/{data['id']}/options", json={"version": data["version"], "items": ["r4"]})
    assert answer.status_code == 400 and answer.get_json()["error"] == "고칠 옵션이 없습니다."


def test_fill_reuses_the_row_already_there_for_that_stage(app, world):  # noqa: F811 — 시험 준비물
    """확정본 한 줄만 남은 품목을 채우면 그 줄을 고쳐 쓴다. 단계마다 한 줄뿐이다."""
    oid = _old_order(app, world, names=("슬라이딩",))
    uid = _uids(oid)[0]
    left = OrderItemOption(order_id=oid, item_uid=uid, stage="CONFIRMED", state="none", lines=[], customs=[], changes=[])
    db_session.add(left)
    db_session.commit()
    left_id = left.id
    answer = _cs(app).post(f"{API}/orders/{oid}/options",
                           json=_body(oid, {"base": "슬라이딩", "lines": [{"key": "r4", "qty": 2}]}))
    assert answer.status_code == 200, answer.get_json()
    db_session.expire_all()
    assert sorted(row.stage for row in _rows(oid)) == ["CONFIRMED", "CURRENT", "PARTNER"]
    confirmed = _rows(oid, "CONFIRMED")[0]
    assert confirmed.id == left_id and [line["key"] for line in confirmed.lines] == ["r4"]


def test_reminder_is_signed_by_foms(app, priced):  # noqa: F811 — 시험 준비물
    oid = _bare_order(app, priced, "2026-11-10")
    remind_unissued_partner_statements(db_session, now=NOW)
    db_session.commit()
    assert [n.created_by_name for n in db_session.query(Notification).filter(
        Notification.order_id == oid, Notification.title.contains("명세서"))] == ["FOMS"]
