"""협력사 사이와 협력사 · 직원 사이를 가르는 벽.

협력사 구역의 주소를 새 코드가 적어 둔 ``NEW_VIEWS`` 에서 모두 읽어 하나씩 부른다. 주소가 늘었는데 여기에 부르는
법이 없으면 실패한다. 막혔다고 볼 때는 답만 보지 않는다. 남의 손님 이름과 금액이 답에 섞였는지, 막힌 요청이 무엇을
고치거나 저장소에 파일을 올리지는 않았는지도 함께 본다. 남의 것을 막는 답은 임자가 똑같이 불렀을 때는 나오지 않아야
한다. 그래야 주소를 잘못 적어서 막힌 것을 벽이 막은 것으로 착각하지 않는다.
"""
from __future__ import annotations

import io
import re
from datetime import date
from typing import Any, Callable, NamedTuple

import pytest
from sqlalchemy import select

from db import Base, db_session
from foms.areas.partner_admin.routes import NEW_VIEWS as ADMIN_VIEWS
from foms.areas.partner_bills.routes import NEW_VIEWS as BILLS_VIEWS
from foms.areas.partner_portal.routes import NEW_VIEWS as PORTAL_VIEWS
from foms.services import channel_client
from foms.services.auth.partner_scope import PARTNER_ALLOWED_ENDPOINTS
from foms.services.orders import dashboard_control_tower as tower
from models import (
    Notification,
    Order,
    OrderAttachment,
    OrderScheduleDate,
    PartnerOrg,
    PartnerPayment,
    PartnerPriceList,
    PartnerStatementQuestion,
    User,
)
from tests.security import partner_fixtures
from tests.security.partner_fixtures import _client, _create, _to_confirm
from tests.security.test_partner_item_options import SHEET, _item
from tests.security.test_partner_statements import _confirmed_order, _cs, _draft
from tests.support.partner_admin_paths import save_price_list
from tests.support.partner_bills_paths import order_statements
from tests.support.partner_portal_paths import create_partner_notice, partner_turn_count, patch_target, request_partner_revision

# pytest 는 준비물을 이 파일에 있는 이름으로 찾는다.
world = partner_fixtures.world
fake_storage = partner_fixtures.fake_storage

VIEWS = {**ADMIN_VIEWS, **BILLS_VIEWS, **PORTAL_VIEWS}
STAFF = sorted(set(VIEWS) - PARTNER_ALLOWED_ENDPOINTS)

THEIRS = {"customer_name": "남의손님", "customer_phone": "010-9876-5432", "address": "비밀시 감춘로 77"}
THEIR_PERSON, THEIR_NOTICE = "남의직원", "감춘 공지"
OURS_CUSTOMER = "본사손님"
PAID, PAYMENT_MEMO = 734219, "감춘 입금"
SHIPPING_PRICE, SHIPPING_LABEL = 9_990_000, "999만"
#: 주문 화면에서 협력사가 고른 옵션을 읽는 주소. 직원이면 누구나 본다.
OPEN_TO_ALL_STAFF = {"partner_options_staff_api.order_partner_options"}
GATE_MESSAGE = "협력사 계정으로는 이 화면을 쓸 수 없습니다."


class Call(NamedTuple):
    """협력사가 쓰는 주소 하나를 부르는 법."""

    #: 주소에 누구 것인지가 들어 있다. 남의 번호로 부르면 404 여야 한다.
    owned: bool = False
    #: 임자의 답에는 남에게 보이면 안 되는 이 값들이 있다. 남의 답에 없다는 확인이 헛돌지 않게 한다.
    shows: tuple[str, ...] = ()
    query: str = ""
    json: Any = None
    form: Callable[[], dict[str, Any]] | None = None


def _photo(**fields: str) -> dict[str, Any]:
    return {**fields, "file": (io.BytesIO(b"x" * 10), "a.jpg")}


def _with_photo(**fields: str) -> dict[str, Any]:
    return {**fields, "photos": [(io.BytesIO(b"x" * 10), "a.jpg")]}


_ORDER = {**THEIRS, "measured_on": "2026-10-07", "items": [_item()]}

CALLS: dict[str, Call] = {
    # 주소에 임자가 있는 것
    "partner_api.upload_file": Call(owned=True, form=lambda: _photo(kind="measurement")),
    "partner_api.link_attachment": Call(owned=True, json={"item_index": 0}),
    "partner_api.change_manager": Call(owned=True, json={"user_id": "me"}),
    "partner_api.update_items": Call(owned=True, json={"items": [_item()]}),
    "partner_api.update_info": Call(owned=True, json={"customer_name": "바꾼이름"}),
    "partner_api.approve_drawing": Call(owned=True, json={}),
    "partner_api.confirm_drawing_receipt": Call(owned=True, json={}),
    "partner_api.request_revision": Call(owned=True, form=lambda: _with_photo(note="문 방향을 바꿔 주세요")),
    "partner_channel_push.preview_channel_push": Call(owned=True, shows=(THEIRS["customer_name"],)),
    "partner_channel_push.send_channel_push": Call(owned=True, json={"kind": "measurement"}),
    "partner_channel_push.request_drawing": Call(owned=True, json={}),
    "partner_notice.ack_notice": Call(owned=True),
    "partner_order_delete.delete_order": Call(owned=True, json={"reason": "손님이 그만두셨습니다"}),
    "partner_as.as_form": Call(owned=True),
    "partner_as.register_as": Call(owned=True, form=lambda: _with_photo(content="문짝이 처졌습니다", defer_push="1")),
    "partner_as.edit_as": Call(owned=True, form=lambda: {"content": "문짝이 처졌습니다", "change_note": "더 적음"}),
    "partner_as.upload_as_file": Call(owned=True, form=lambda: _photo(as_log_id="x")),
    "partner_as.push_as": Call(owned=True, json={}),
    "partner_portal.order_detail": Call(owned=True, shows=(THEIRS["customer_name"], THEIR_PERSON)),
    "partner_statements_api.ack": Call(owned=True),
    "partner_statements_api.ask": Call(owned=True, json={"text": "금액이 다릅니다"}),
    "partner_statements_portal.view": Call(owned=True, shows=("{total:,}",)),
    "partner_statements_portal.print_form": Call(owned=True, shows=("{total:,}",)),
    # 로그인한 사람의 것만 모아 보여 주거나, 로그인한 사람의 것만 새로 쓰는 것
    "partner_api.create_order": Call(json={**_ORDER, "customer_name": "내손님", "customer_phone": "010-1111-0000",
                                           "address": "우리시 보통로 1"}),
    "partner_api.update_my_phone": Call(json={"contact_phone": "010-2222-3333"}),
    "partner_api.construction_calendar": Call(query="month=2026-11", shows=(SHIPPING_LABEL,)),
    "partner_portal.home": Call(query="view=orders", shows=(THEIRS["customer_name"], THEIR_PERSON, THEIR_NOTICE)),
    "partner_portal.notices": Call(),
    "partner_portal.shipments": Call(query="date=2026-11-10", shows=(THEIRS["customer_name"],)),
    "partner_portal.new_order": Call(shows=("감춘 제품",)),
    "partner_statements_portal.ledger": Call(query="month=2026-11", shows=("{total:,}", "{balance:,}", PAYMENT_MEMO)),
    "partner_statements_portal.export": Call(query="month=2026-11", shows=("{total}", PAYMENT_MEMO)),
}


class Wall(NamedTuple):
    """가 협력사(``a``)와 나 협력사(``b``)와 우리 것."""

    a: int
    b: int
    staff: int
    a_order: int
    a_attachment: int
    #: 나 협력사의 것. 주소의 인자 이름 → 번호
    theirs: dict[str, int]
    #: 우리 본사 주문. 주소의 인자 이름 → 번호
    ours: dict[str, int]
    total: int
    balance: int
    #: 가 협력사의 답 어디에도 나오면 안 되는 글
    secrets: tuple[str, ...]


def _attachment(order_id: int) -> int:
    row = OrderAttachment(order_id=order_id, filename="a.jpg", file_type="image", category="measurement",
                          storage_key=f"orders/{order_id}/partner_measurement/a.jpg")
    db_session.add(row)
    db_session.commit()
    return row.id


@pytest.fixture
def wall(app, world, fake_storage, monkeypatch) -> Wall:
    monkeypatch.setattr(channel_client, "CHANNEL_APP_SECRET", "")  # 진짜 채널톡으로 글이 나가지 않게 한다
    # 달력은 오늘에서 여섯 달 넘게 떨어진 달을 열지 않으니 오늘을 묶는다. 출고가 셈법은 이 시험이 볼 것이 아니라 값을 바로 준다.
    monkeypatch.setattr(*patch_target("calendar_today"), lambda: date(2026, 11, 3))
    monkeypatch.setattr(tower, "erp_shipping_price_from_structured", lambda sd: int(sd.get("_price") or 0) or None)
    monkeypatch.setattr(tower, "TOWER_PRICE_SD_SPEC", {**tower.TOWER_PRICE_SD_SPEC, "_price": None})
    sheet = {**SHEET, "categories": [
        *SHEET["categories"][:1],
        {**SHEET["categories"][1], "rows": [
            *SHEET["categories"][1]["rows"],
            {"cells": ["감춘 제품", 55557], "items": [{
                "key": "r99", "name_col": 0, "price_col": 1, "role": "option", "unit": "개", "kind": "count", "cond": {},
                "partner_label": "", "pick_names": ["감춘 제품"], "for_products": [], "pickable": True}]}]}]}
    save_price_list(db_session, world["org_b"], sheet, label="나 협력사 단가", effective_from="2026-11-01", base_id=None,
                    user_id=None)
    db_session.commit()
    db_session.get(User, world["partner_b"]).name = THEIR_PERSON
    db_session.commit()
    as_b = {**world, "partner_a": world["partner_b"]}
    b_order = _confirmed_order(app, as_b, [_item(lines=[{"key": "r4", "qty": 1}])])
    order = db_session.get(Order, b_order)
    assert order.partner_org_id == world["org_b"]
    client = _client(app, db_session.get(User, world["partner_b"]))
    renamed = client.put(f"/api/partner/orders/{b_order}/info", json=THEIRS)
    assert renamed.status_code == 200, renamed.get_json()
    cs = _cs(app)
    draft = _draft(cs, b_order)
    issued = cs.post(f"/api/partner-statements/{draft['id']}/issue", json={"version": draft["version"]})
    assert issued.status_code == 200, issued.get_json()
    total, doc_no = issued.get_json()["data"]["total"], issued.get_json()["data"]["doc_no"]
    payment = PartnerPayment(partner_org_id=world["org_b"], paid_on=date(2026, 11, 11), amount=PAID, memo=PAYMENT_MEMO)
    question = PartnerStatementQuestion(statement_id=draft["id"], text="왜 이 금액인가요")
    ours = Order(received_date="2026-10-08", customer_name=OURS_CUSTOMER, phone="010-0000-0000", address="addr",
                 product="p", status="RECEIVED", structured_data={"parties": {"customer": {"name": OURS_CUSTOMER}}})
    order = db_session.get(Order, b_order)
    order.structured_data = {**order.structured_data, "_price": SHIPPING_PRICE}
    planned = OrderScheduleDate(order_id=b_order, kind="construction", date="2026-11-10", source="test")
    db_session.add_all([payment, question, ours, planned])
    db_session.flush()
    payment_id, question_id, ours_id = payment.id, question.id, ours.id
    create_partner_notice(db_session, title="안내", message="내용", actor_user_id=None, actor_name="본사", apply=True)
    notice_row = db_session.query(Notification).filter_by(notification_type="PARTNER_NOTICE",
                                                          target_user_id=world["partner_b"]).one()
    notice_row.message = THEIR_NOTICE  # 공지는 모두에게 같은 글로 나간다. 누가 받은 것인지 가려 보려고 글을 바꿔 둔다.
    db_session.commit()
    notice, balance = notice_row.id, total - PAID
    price_list = db_session.query(PartnerPriceList.id).filter_by(partner_org_id=world["org_b"]).scalar()
    a_order = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    theirs = {"order_id": b_order, "attachment_id": _attachment(b_order), "statement_id": draft["id"], "notice_id": notice,
              "org_id": world["org_b"], "user_id": world["partner_b"], "list_id": price_list, "payment_id": payment_id,
              "question_id": question_id}
    return Wall(
        a=world["partner_a"], b=world["partner_b"], staff=world["staff"], a_order=a_order,
        a_attachment=_attachment(a_order), theirs=theirs,
        ours={**theirs, "order_id": ours_id, "attachment_id": _attachment(ours_id)}, total=total, balance=balance,
        secrets=(*THEIRS.values(), THEIR_PERSON, THEIR_NOTICE, OURS_CUSTOMER, PAYMENT_MEMO, doc_no, "감춘 제품", SHIPPING_LABEL,
                 str(total), f"{total:,}", str(PAID), f"{PAID:,}", str(abs(balance)), f"{abs(balance):,}"))


def _rule(app, endpoint: str):
    """주소 규칙 하나. endpoint 하나에 주소가 둘이면 어느 쪽을 볼지 모르니 실패한다."""
    [rule] = app.url_map.iter_rules(endpoint)
    [method] = rule.methods - {"HEAD", "OPTIONS"}
    return rule, method


def _url(app, endpoint: str, ids: dict[str, int]) -> tuple[str, str]:
    rule, method = _rule(app, endpoint)
    missing = rule.arguments - set(ids)
    assert not missing, f"{endpoint}: 주소의 {sorted(missing)} 에 무엇을 넣을지 이 시험이 모른다"
    return rule.build({name: ids[name] for name in rule.arguments}, append_unknown=False)[1], method


def _ask(app, client, endpoint: str, ids: dict[str, int], me: int | None = None):
    path, method = _url(app, endpoint, ids)
    call = CALLS.get(endpoint, Call())
    options: dict[str, Any] = {}
    if call.form is not None:
        options = {"data": call.form(), "content_type": "multipart/form-data"}
    elif call.json is not None:
        body = call.json
        options = {"json": {k: me if v == "me" else v for k, v in body.items()}}
    elif method != "GET":
        options = {"json": {}}
    return client.open(f"{path}?{call.query}" if call.query else path, method=method, **options)


def _readable(resp) -> str:
    """답의 글. JSON 과 화면 안의 자료는 한글을 ``\\uXXXX`` 로 적기도 해서 풀어서 본다."""
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda found: chr(int(found[1], 16)), resp.get_data(as_text=True))


def _leaked(wall: Wall, resp) -> list[str]:
    text = _readable(resp)
    return [secret for secret in wall.secrets if secret in text]


def _everything() -> dict[str, list[tuple]]:
    """모든 표의 모든 줄."""
    db_session.expire_all()
    rows = {name: [tuple(row) for row in db_session.execute(select(table))] for name, table in Base.metadata.tables.items()}
    db_session.rollback()
    return rows


def _changed(before: dict[str, list[tuple]], after: dict[str, list[tuple]]) -> list[str]:
    return [name for name in before if before[name] != after[name]]


def _is_login_wall(resp, path: str) -> bool:
    if "/api/" in path:
        return resp.status_code == 401 and not (resp.get_json(silent=True) or {}).get("success")
    return resp.status_code == 302 and "/login" in resp.headers.get("Location", "")


def _is_gate_wall(resp, path: str, method: str) -> bool:
    if "/api/" in path or method != "GET":
        return resp.status_code == 403 and (resp.get_json(silent=True) or {}).get("error") == GATE_MESSAGE
    return resp.status_code == 302 and resp.headers.get("Location", "").endswith("/partner")


# ── 빠진 주소가 없는지 ─────────────────────────────────────────────────────
def test_every_partner_address_has_a_way_to_be_called():
    allowed = set(VIEWS) & PARTNER_ALLOWED_ENDPOINTS
    assert allowed - set(CALLS) == set(), "협력사가 쓰는 주소가 늘었다. CALLS 에 부르는 법을 적는다"
    assert set(CALLS) - allowed == set(), "CALLS 에 협력사가 쓰지 않는 주소가 있다"


def test_every_owned_address_is_marked_owned(app):
    """주소에 번호가 있으면 남의 번호를 넣어 볼 수 있다. 그 주소를 벽 시험에서 빼놓지 않는다."""
    unmarked = [name for name, call in CALLS.items() if _rule(app, name)[0].arguments and not call.owned]
    assert unmarked == []


def test_new_views_cover_every_address_of_their_blueprints(app):
    """같은 Blueprint 에 주소가 새로 달렸는데 ``NEW_VIEWS`` 에 없으면 이 벽 시험도 그 주소를 못 본다."""
    blueprints = {name.split(".")[0] for name in VIEWS} - {"admin"}
    left_out = {rule.endpoint for rule in app.url_map.iter_rules()
                if rule.endpoint not in VIEWS and (rule.endpoint.split(".")[0] in blueprints
                                                   or rule.rule.startswith(("/admin/partners", "/api/admin/partners")))}
    assert left_out == set()


# ── 협력사 사이 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("target", ["theirs", "ours"])
def test_partner_cannot_touch_what_is_not_theirs(app, wall, fake_storage, target):
    client = _client(app, db_session.get(User, wall.a))
    ids = getattr(wall, target)
    client.get("/partner")  # 로그인 흔적처럼 처음 한 번만 쓰는 것은 견주기 전에 끝낸다
    fake_storage.calls.clear()
    before, wrong = _everything(), []
    for name in (name for name, call in CALLS.items() if call.owned):
        resp = _ask(app, client, name, ids, me=wall.a)
        after = _everything()
        if resp.status_code != 404 or _leaked(wall, resp) or _changed(before, after):
            wrong.append((name, resp.status_code, _leaked(wall, resp), _changed(before, after)))
        before = after
    assert wrong == []
    assert fake_storage.calls == [], "막힌 요청이 남의 주문 폴더에 파일을 올렸다"


@pytest.mark.parametrize("name", [name for name, call in CALLS.items() if call.owned])
def test_owner_is_not_stopped_by_the_same_call(app, wall, name):
    """대조군. 임자가 똑같이 부르면 "없다"는 답이 아니다. 때가 안 맞아 거절되는 것(400 · 409)은 벽이 아니다."""
    resp = _ask(app, _client(app, db_session.get(User, wall.b)), name, wall.theirs, me=wall.b)
    assert resp.status_code in (200, 400, 409, 502, 503), (resp.status_code, resp.get_data(as_text=True)[:300])


def test_partner_lists_hold_only_their_own(app, wall):
    client = _client(app, db_session.get(User, wall.a))
    wrong = []
    for name in (name for name, call in CALLS.items() if not call.owned):
        resp = _ask(app, client, name, wall.theirs)
        if resp.status_code != 200 or _leaked(wall, resp):
            wrong.append((name, resp.status_code, _leaked(wall, resp)))
    assert wrong == []


def test_owner_sees_what_the_other_partner_must_not(app, wall):
    """대조군. 숨겨야 할 글이 임자의 답에는 정말 나온다. 안 나오면 위의 확인은 아무것도 보지 않은 것이다."""
    client = _client(app, db_session.get(User, wall.b))
    wrong = []
    for name, call in CALLS.items():
        if not call.shows:
            continue
        resp = _ask(app, client, name, wall.theirs)
        text = _readable(resp)
        hidden = [shown for shown in (raw.format(total=wall.total, balance=abs(wall.balance)) for raw in call.shows)
                  if shown not in text]
        if resp.status_code != 200 or hidden:
            wrong.append((name, resp.status_code, hidden))
    assert wrong == []


def test_own_order_screen_and_next_month_hold_only_their_own(app, wall):
    """내 주문 화면의 담당 고르기와 다음 달 장부의 이월 금액에도 남의 것이 섞이지 않는다."""
    mine, other = (_client(app, db_session.get(User, who)) for who in (wall.a, wall.b))
    for path in (f"/partner/orders/{wall.a_order}", "/partner/statements?month=2026-12"):
        resp = mine.get(path)
        assert (resp.status_code, _leaked(wall, resp)) == (200, [])
    assert f"{abs(wall.balance):,}" in _readable(other.get("/partner/statements?month=2026-12"))  # 대조군


def test_notices_left_after_reading_one_are_only_their_own(app, wall):
    """공지 하나를 확인하면 답에 남은 공지가 온다. 거기에 다른 회사 직원이 받은 공지가 섞이지 않는다."""
    first = db_session.query(Notification.id).filter_by(notification_type="PARTNER_NOTICE", target_user_id=wall.a).scalar()
    create_partner_notice(db_session, title="둘째 안내", message="둘째 내용", actor_user_id=None, actor_name="본사", apply=True)
    db_session.commit()
    second = {n.target_user_id: n.id for n in db_session.query(Notification).filter_by(title="둘째 안내")}
    # 저마다 다른 공지를 확인하므로 남는 것도 다르다. 나 협력사에는 글을 바꿔 둔 공지가 남는다.
    for who, read, message in ((wall.a, first, "둘째 내용"), (wall.b, second[wall.b], THEIR_NOTICE)):
        resp = _client(app, db_session.get(User, who)).post(f"/api/partner/notices/{read}/ack")
        assert resp.status_code == 200
        assert [notice["message"] for notice in resp.get_json()["data"]["pending"]] == [message]


def test_drawing_turn_count_counts_only_their_own(app, wall):
    made = _create(app, wall.b, {**_ORDER, "items": [_item(lines=[{"key": "r4", "qty": 1}])]})
    assert made.status_code == 200, made.get_json()
    waiting = made.get_json()["data"]["order_id"]
    _to_confirm(waiting)
    counts = [partner_turn_count(db_session, db_session.get(User, who).partner_org_id) for who in (wall.a, wall.b)]
    assert counts == [0, 1]


def test_second_locks_hold_without_the_first(app, wall):
    """주소가 먼저 막아 주는 두 곳은 안쪽 함수도 스스로 막는다. 주소 쪽 확인이 빠져도 남의 것이 나가지 않는다."""
    mine, other = (db_session.get(User, who) for who in (wall.a, wall.b))
    with pytest.raises(ValueError, match="주문을 찾을 수 없습니다"):
        request_partner_revision(db_session, mine, wall.theirs["order_id"], "문 방향을 바꿔 주세요", [])
    db_session.rollback()
    assert order_statements(db_session, mine.partner_org_id, wall.theirs["order_id"]) == []
    assert len(order_statements(db_session, other.partner_org_id, wall.theirs["order_id"])) == 1  # 대조군


def test_staff_cannot_mix_two_companies(app, world, wall):
    """직원이 불러도 가 협력사 주소에 나 협력사의 단가표나 명세서를 넣으면 거절한다."""
    client, org = _client(app, db_session.get(User, world["admin"])), world["org_a"]
    client.get("/")  # 로그인 흔적은 견주기 전에 남겨 둔다
    before = _everything()
    prices = client.get(f"/api/admin/partners/{org}/price-lists/{wall.theirs['list_id']}")
    paid = client.post("/api/partner-payments", json={
        "org_id": org, "paid_on": "2026-11-12", "amount": 1000, "statement_id": wall.theirs["statement_id"]})
    assert (prices.status_code, paid.status_code) == (404, 400), paid.get_json()
    assert "고른 명세서를 찾을 수 없습니다" in _readable(paid)
    assert [_leaked(wall, resp) for resp in (prices, paid)] == [[], []]
    assert _changed(before, _everything()) == []


def test_partner_cannot_mix_others_things_into_their_own_order(app, wall):
    """내 주문 주소에 남의 사진 · 남의 직원 · 남의 도면을 섞어도 붙지 않는다."""
    client = _client(app, db_session.get(User, wall.a))
    mine = f"/api/partner/orders/{wall.a_order}"
    assert client.patch(f"{mine}/attachments/{wall.a_attachment}", json={"item_index": 0}).status_code == 200  # 대조군
    before = _everything()
    photo = client.patch(f"{mine}/attachments/{wall.theirs['attachment_id']}", json={"item_index": 0})
    person = client.post(f"{mine}/manager", json={"user_id": wall.b})
    staff = client.post(f"{mine}/manager", json={"user_id": wall.staff})
    assert (photo.status_code, person.status_code, staff.status_code) == (404, 400, 400)
    assert [_leaked(wall, resp) for resp in (photo, person, staff)] == [[], [], []]
    assert _changed(before, _everything()) == []


@pytest.mark.parametrize("kind", ["view", "thumb", "download"])
def test_partner_cannot_open_others_files(app, wall, kind):
    client = _client(app, db_session.get(User, wall.a))
    for ids in (wall.theirs, wall.ours):
        resp = client.get(f"/api/files/{kind}/orders/{ids['order_id']}/partner_measurement/a.jpg")
        assert resp.status_code == 403 and _leaked(wall, resp) == []


# ── 직원 주소 · 로그인하지 않은 사람 ────────────────────────────────────────
@pytest.mark.parametrize("who", ["a", "b"])
def test_partner_cannot_use_staff_addresses(app, wall, who):
    """자기 회사 것을 물어도(``b``) 직원 주소는 열리지 않는다."""
    client = _client(app, db_session.get(User, getattr(wall, who)))
    client.get("/partner")
    before, wrong = _everything(), []
    for name in STAFF:
        path, method = _url(app, name, wall.theirs)
        resp = _ask(app, client, name, wall.theirs)
        if not _is_gate_wall(resp, path, method) or _leaked(wall, resp):
            wrong.append((name, resp.status_code, _leaked(wall, resp)))
    assert wrong == []
    assert _changed(before, _everything()) == []


@pytest.mark.parametrize("who, addresses", [("staff", ADMIN_VIEWS), ("sales", BILLS_VIEWS)])
def test_staff_without_the_job_cannot_use_staff_addresses(app, world, wall, who, addresses):
    """협력사 관리와 단가표는 관리자만, 거래명세서는 CS 직원과 관리자만 쓴다."""
    client = _client(app, db_session.get(User, world[who]))
    client.get("/")  # 로그인 흔적은 견주기 전에 남겨 둔다
    before, wrong = _everything(), []
    for name in set(addresses) - OPEN_TO_ALL_STAFF:
        resp = _ask(app, client, name, wall.theirs)
        sent_home = resp.status_code == 302 and resp.headers["Location"] == "/"
        if not (resp.status_code == 403 or sent_home) or _leaked(wall, resp):
            wrong.append((name, resp.status_code, resp.headers.get("Location"), _leaked(wall, resp)))
    assert wrong == []
    assert set(_changed(before, _everything())) <= {"security_logs"}  # 거절한 기록만 남는다


def test_nobody_gets_in_without_login(app, wall):
    before, wrong = _everything(), []
    for name in sorted(VIEWS):
        path, _method = _url(app, name, wall.theirs)
        resp = _ask(app, app.test_client(), name, wall.theirs)
        if not _is_login_wall(resp, path) or _leaked(wall, resp):
            wrong.append((name, resp.status_code, resp.headers.get("Location"), _leaked(wall, resp)))
    assert wrong == []
    assert _changed(before, _everything()) == []


def test_partner_of_a_closed_company_is_signed_out(app, wall):
    client = _client(app, db_session.get(User, wall.a))
    org = db_session.get(PartnerOrg, db_session.get(User, wall.a).partner_org_id)
    org.is_active = False
    db_session.commit()
    wrong = []
    for name in sorted(CALLS):
        with client.session_transaction() as session:
            session["user_id"] = wall.a
        path, _method = _url(app, name, wall.theirs)
        resp = _ask(app, client, name, wall.theirs, me=wall.a)
        if not _is_login_wall(resp, path) or _leaked(wall, resp):
            wrong.append((name, resp.status_code, _leaked(wall, resp)))
    assert wrong == []
