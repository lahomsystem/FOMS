"""주문 주소마다 누가 부르면 어떤 답 번호가 오는지 적은 표.

표의 번호는 옛 코드가 낸 답이다. 다른 곳으로 보내는 답에는 가는 곳을 붙인다. 새 코드로도 같은 표를 돌린다::

    FOMS_NEW_AREAS=order_stage python -m pytest tests/areas/order_rules/test_who_can.py

부르는 사람마다 새 주문을 만들고, 주문이 있는 주소는 그 주문으로 부른다. 앞의 여덟 칸에서 프리랜서와 협력사는 제 주문을
부르고, 뒤의 두 칸에서는 남의 주문을 부른다.
"""
from __future__ import annotations

import datetime
import importlib
import io
import itertools
import re
from typing import Any, NamedTuple
from urllib.parse import urlsplit

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_actions.lifecycle import propose
from foms.services.erp_sync_columns import sync_erp_flat_columns
from models import Order, OrderDraft, OrderEvent, OrderFieldChange, OrderFreelancerLink, PartnerOrg, User
from tests.support.client_helpers import client_for_user_or_anon
from tests.support.freelancer_designate import designate
from tests.support.graft_switches import switches  # noqa: F401
from tests.support.policy_fixtures import policy_on  # noqa: F401
from tests.support.quest_seed import confirm_quest_open
from tests.support.solapi_fixtures import solapi_env, stub_solapi_ok  # noqa: F401
from tests.support.users import create_user

AREAS = ("changes", "detail", "edit", "field", "inbox", "list", "lookup", "new", "quest", "save", "stage", "trash")

#: 칸 이름 → (역할, 팀). 뒤의 두 칸은 남의 주문을 부른다.
PEOPLE = {
    "관리자": ("ADMIN", "CS"),
    "영업": ("STAFF", "SALES"),
    "프리랜서": ("STAFF", "SALES"),
    "도면": ("STAFF", "DRAWING"),
    "생산": ("STAFF", "PRODUCTION"),
    "시공": ("STAFF", "CONSTRUCTION"),
    "협력사": ("PARTNER", None),
    "로그인 안 함": None,
    "프리랜서(남의 주문)": ("STAFF", "SALES"),
    "협력사(남의 주문)": ("PARTNER", None),
}

ITEM = "aaaaaaaa-0000-4000-8000-0000000000a1"
DRAFT_KEY = "new.who-can"
MEASURED_ON = "2030-05-10"
_seq = itertools.count(1)


class Call(NamedTuple):
    """부르는 주소 하나. ``{order}`` 같은 자리와 몸통의 같은 글자는 만든 줄의 번호로 바꾼다."""

    endpoint: str
    method: str
    path: str
    sent: dict[str, Any]
    answers: str
    stage: str = "RECEIVED"


def _json(**body: Any) -> dict[str, Any]:
    return {"json": body}


def _form(**body: Any) -> dict[str, Any]:
    return {"data": body}


_OVERRIDE = {"confirm": True, "to_stage": "MEASURE", "reason": "시험"}
_DRAFT = {"schema_version": 1, "step": 4, "data": {
    "customer_name": "가짜고객", "orderer": "라홈", "phone": "010-0000-0000", "address": "가짜시 가짜로 1",
    "items": [{"product_name": "가짜장", "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2400"}]}],
    "schedule": {"measurement_date": MEASURED_ON, "measurement_time": "오전"},
}}


def _structured(stage: str) -> dict[str, Any]:
    return {
        "entity_type": "order_structured",
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": "가짜고객", "phone": "010-0000-0000"}, "orderer": {"name": "라홈"}},
        "site": {"address_full": "가짜시 가짜로 1", "address_main": "가짜시 가짜로 1"},
        "schedule": {"measurement": {"date": MEASURED_ON, "time": "오전"}, "construction": {"date": "2030-05-20"}},
        "items": [{"uid": ITEM, "product_name": "가짜장", "construction_date": "2030-05-20"},
                  {"uid": "b" + ITEM[1:], "product_name": "가짜책장", "construction_date": "2030-05-21"}],
        "item_construction_done": {ITEM: {"date": "2030-05-20", "at": "2030-05-20T17:40:00+09:00", "by_user_id": None,
                                          "by_name": "가짜", "source": "visit", "attempt_id": None}},
        "payments": {"deposit": 100000},
    }


#: 답 번호의 차례는 PEOPLE 과 같다.
CALLS = (
    Call("events.api_order_events", "GET", "/api/orders/{order}/events", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("events.api_order_field_changes", "GET", "/api/orders/{order}/field-changes", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("events.api_change_reason_stats", "GET", "/api/orders/change-reason-stats", {},
         "200 302/ 403 302/ 302/erp/production/home 302/ 403 302/login 403 403"),
    Call("events.api_change_reason_codes", "GET", "/api/orders/change-reason-codes", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("events.api_set_order_change_reason", "POST", "/api/orders/{order}/change-reason", _json(change_set="{change_set}", code="customer_request"),
         "200 200 200 200 200 200 403 401 404 403"),
    Call("events.api_order_change_events", "GET", "/api/orders/{order}/change-events", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("events.api_my_change_events", "GET", "/api/me/change-events", {},
         "200 200 403 200 200 200 403 302/login 403 403"),
    Call("events.api_compensate_change_event", "POST", "/api/orders/{order}/change-events/{event}/compensate", _json(reason="시험"),
         "200 200 200 200 200 200 403 401 404 403"),
    Call("events.api_restore_field_change", "POST", "/api/orders/{order}/field-changes/{change}/restore", _json(reason="시험"),
         "200 200 200 200 200 200 403 401 404 403"),
    Call("erp_dashboard.erp_order_mobile_detail", "GET", "/erp/orders/{order}/mobile", {},
         "200 200 200 200 200 302/erp/shipment 302/partner 302/login 404 302/partner"),
    Call("erp_dashboard.erp_order_label", "GET", "/erp/orders/{order}/label", {},
         "200 200 200 200 200 302/erp/shipment 302/partner 302/login 404 302/partner"),
    Call("foms_fragment.order_timeline_fragment", "GET", "/api/foms/fragment/order/{order}/timeline", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("orders.api_order_call_log", "POST", "/api/orders/{order}/call-log", _json(result="connected", memo="가짜"),
         "200 200 200 403 403 403 403 401 404 403"),
    Call("orders.api_order_qr_svg", "GET", "/api/orders/{order}/qr.svg", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("order_edit.redirect_legacy_erp_order_detail", "GET", "/erp/orders/{order}", {},
         "302/edit/# 302/edit/# 302/edit/# 302/edit/# 302/edit/# 302/erp/shipment 302/partner 302/login 404 302/partner"),
    Call("order_edit.edit_order", "GET", "/edit/{order}", {},
         "200 200 200 302/ 302/ 302/ 302/partner 302/login 404 302/partner"),
    Call("order_edit.edit_order", "POST", "/edit/{order}", _form(customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1", product="가짜장", received_date="2030-01-01", status="RECEIVED"),
         "302/+ 302/+ 302/+ 302/ 302/ 302/ 403 302/login 404 403"),
    Call("foms_fragment.order_edit_fragment", "GET", "/api/foms/fragment/order/{order}/edit", {},
         "200 200 200 403 403 403 403 302/login 404 403"),
    Call("orders.update_order_field", "POST", "/api/update_order_field", _json(order_id="{order}", field="measurement_date", value="2030-05-11"),
         "200 200 403 403 403 403 403 401 403 403"),
    Call("erp_actions_api.erp_actions_badge", "GET", "/api/erp-actions/badge", {},
         "200 200 403 200 200 200 403 401 403 403"),
    Call("erp_actions_api.erp_actions_open", "GET", "/api/erp-actions/open?order_ids={order}", {},
         "200 200 403 200 200 200 403 401 403 403"),
    Call("erp_actions_api.erp_actions_inbox", "GET", "/api/erp-actions/inbox", {},
         "200 200 403 200 200 200 403 401 403 403"),
    Call("erp_actions_api.erp_actions_detail", "GET", "/api/erp-actions/proposals/{proposal}", {},
         "200 200 403 404 404 404 403 401 403 403"),
    Call("erp_actions_api.erp_actions_approve", "POST", "/api/erp-actions/proposals/{proposal}/approve", _json(base_version="{version}"),
         "200 200 403 404 404 404 403 401 403 403"),
    Call("erp_actions_api.erp_actions_reject", "POST", "/api/erp-actions/proposals/{proposal}/reject", _json(code="misread"),
         "200 200 403 404 404 404 403 401 403 403"),
    Call("erp_actions_api.erp_actions_snooze", "POST", "/api/erp-actions/proposals/{proposal}/snooze", {},
         "200 200 403 404 404 404 403 401 403 403"),
    Call("order_pages.orders_index_alias", "GET", "/orders", {},
         "302/ 302/ 302/erp/dashboard 302/ 302/erp/production/home 302/ 302/partner 302/login 302/erp/dashboard 302/partner"),
    Call("order_pages.orders_index_alias", "GET", "/orders/", {},
         "302/ 302/ 302/erp/dashboard 302/ 302/erp/production/home 302/ 302/partner 302/login 302/erp/dashboard 302/partner"),
    Call("order_pages.index", "GET", "/", {},
         "200 200 302/erp/dashboard 200 302/erp/production/home 302/erp/shipment 302/partner 302/login 302/erp/dashboard 302/partner"),
    Call("order_pages.bulk_action", "POST", "/bulk_action", _form(action="delete", selected_order="{order}"),
         "302/+ 302/ 403 302/ 302/ 302/ 403 302/login 403 403"),
    Call("orders.copy_orders", "POST", "/api/orders/copy", _json(order_ids=["{order}"]),
         "403 200 403 200 200 200 403 401 403 403"),
    Call("orders.api_orders_nearby", "GET", "/api/orders/nearby?address=", {},
         "400 400 403 400 400 400 403 302/login 403 403"),
    Call("orders.api_orders", "GET", "/api/orders", {},
         "200 200 403 200 200 200 403 302/login 403 403"),
    Call("orders.api_open_orders_for_customer", "GET", "/api/orders/open-for-customer?phone=010-0000-0000&name=가짜고객", {},
         "200 200 403 200 200 200 403 302/login 403 403"),
    Call("storage_dashboard.storage_dashboard", "GET", "/storage_dashboard", {},
         "200 200 302/erp/dashboard 200 200 302/erp/shipment 302/partner 302/login 302/erp/dashboard 302/partner"),
    Call("storage_dashboard.update_storage_field", "POST", "/api/storage_dashboard/order/{order}/field", _json(field="cabinet_status", value="IN_PRODUCTION"),
         "200 200 200 403 200 403 403 401 404 403"),
    Call("order_pages.add_order", "GET", "/add", {},
         "200 200 200 200 200 200 302/partner 302/login 200 302/partner"),
    Call("order_pages.add_order", "POST", "/add", _form(customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1", product="가짜장", received_date="2030-01-01"),
         "302/add 302/+ 403 302/+ 302/+ 302/+ 403 302/login 403 403"),
    Call("erp_order_draft.api_get_order_draft", "GET", "/api/erp/order-draft?key=new.who-can", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("erp_order_draft.api_list_order_drafts", "GET", "/api/erp/order-draft/list", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("erp_order_draft.api_put_order_draft", "PUT", "/api/erp/order-draft", _json(draft_key=DRAFT_KEY, step=4, payload=_DRAFT),
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_order_draft.api_delete_order_draft", "DELETE", "/api/erp/order-draft?key=new.who-can", {},
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_order_draft.api_upload_order_draft_attachment", "POST", "/api/erp/order-draft/attachments", _form(draft_key=DRAFT_KEY, item_index="0", file="<파일>"),
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_order_draft.api_submit_order_draft", "POST", "/api/erp/order-draft/submit", _json(draft_key=DRAFT_KEY),
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_order_draft_send.api_draft_alimtalk_preview", "GET", "/api/erp/order-draft/alimtalk/preview?draft_key=new.who-can", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("erp_order_draft_send.api_draft_alimtalk_send", "POST", "/api/erp/order-draft/alimtalk/send", _json(draft_key=DRAFT_KEY),
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_order_draft_send.api_draft_channel_push_preview", "GET", "/api/erp/order-draft/channel-push/preview?draft_key=new.who-can", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("erp_order_draft_send.api_draft_channel_push_send", "POST", "/api/erp/order-draft/channel-push/send", _json(draft_key=DRAFT_KEY),
         "503 503 503 503 503 503 403 401 503 403"),
    Call("quest.api_order_quest_get", "GET", "/api/orders/{order}/quest", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("quest.api_order_quest_create", "POST", "/api/orders/{order}/quest", _json(stage="RECEIVED"),
         "200 200 200 200 200 200 403 401 404 403"),
    Call("quest.api_order_quest_approve", "POST", "/api/orders/{order}/quest/approve", {"json": {}},
         "200 200 200 403 403 403 403 401 404 403"),
    Call("quest.api_order_quest_update_status", "PUT", "/api/orders/{order}/quest/status", _json(status="COMPLETED", reason="시험"),
         "200 403 403 403 403 403 403 401 404 403"),
    Call("erp_orders_structured.api_get_order_structured", "GET", "/api/orders/{order}/structured", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("erp_orders_structured.api_get_order_detail_payload", "GET", "/api/orders/{order}/detail-payload", {},
         "200 200 200 200 200 200 403 302/login 404 403"),
    Call("erp_orders_structured.api_patch_order_structured_fields", "PATCH", "/api/orders/{order}/structured/fields", _json(field="schedule.measurement.time", value="오후", ops=[{"path": "schedule.measurement.time", "value": "오후"}]),
         "200 200 200 403 403 403 403 401 404 403"),
    Call("erp_orders_structured.api_put_order_structured", "PUT", "/api/orders/{order}/structured", _json(structured_schema_version=1, structured_data=_structured("RECEIVED")),
         "200 200 200 403 403 403 403 401 404 403"),
    Call("erp_orders_structured.api_payment_confirm", "POST", "/api/orders/{order}/payment-confirm", _json(type="deposit", confirmed=True),
         "200 200 200 403 403 403 403 401 404 403"),
    Call("erp_orders_structured.api_erp_create_draft", "POST", "/api/orders/erp/draft", {"json": {}},
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_orders_structured.api_erp_draft_autosave", "POST", "/api/orders/erp/draft/autosave", _json(draft_token="who-can-token", structured_data=_structured("RECEIVED")),
         "200 200 200 200 200 200 403 401 200 403"),
    Call("erp_orders_structured.api_erp_get_draft", "GET", "/api/orders/erp/draft", {},
         "200 200 200 200 200 200 403 302/login 200 403"),
    Call("erp_orders_structured.api_erp_discard_draft", "POST", "/api/orders/erp/draft/discard", {"json": {}},
         "200 200 200 200 200 200 403 401 200 403"),
    Call("orders.update_order_status", "POST", "/api/update_order_status", _json(order_id="{order}", status="MEASURE"),
         "200 200 403 403 403 403 403 401 403 403"),
    Call("orders.bulk_update_order_status", "POST", "/api/bulk_update_order_status", _json(order_ids=["{order}"], status="MEASURE"),
         "200 200 403 403 403 403 403 401 403 403"),
    Call("orders.api_bulk_stage_override", "POST", "/api/orders/workflow/stage-override/bulk", _json(**_OVERRIDE, order_ids=["{order}"]),
         "200 403 403 403 403 403 403 401 403 403"),
    Call("orders.api_order_stage_override", "POST", "/api/orders/{order}/workflow/stage-override", _json(**_OVERRIDE),
         "200 403 403 403 403 403 403 401 404 403"),
    Call("erp_orders_cs.api_cs_complete", "POST", "/api/orders/{order}/cs/complete", {"json": {}},
         "200 200 200 403 403 403 403 401 404 403", "CS"),
    Call("orders.api_order_item_construction_done_undo", "POST", "/api/orders/{order}/items/aaaaaaaa-0000-4000-8000-0000000000a1/construction-done/undo", _json(reason="시험"),
         "200 403 403 403 403 403 403 401 403 403", "CONSTRUCTION"),
    Call("order_trash.delete_order", "POST", "/delete/{order}", _form(reason_code="other", reason_note="시험"),
         "302/+ 302/ 302/ 302/ 302/ 302/ 403 302/login 404 403"),
    Call("order_trash.trash", "GET", "/trash", {},
         "200 302/ 302/erp/dashboard 302/ 302/erp/production/home 302/erp/shipment 302/partner 302/login 302/erp/dashboard 302/partner"),
    Call("order_trash.restore_orders", "POST", "/restore_orders", _form(selected_order="{order}"),
         "302/trash+ 302/ 403 302/ 302/ 302/ 403 302/login 403 403"),
    Call("orders.mobile_delete_order", "POST", "/api/orders/{order}/mobile-delete", _json(reason_code="other", reason_note="시험"),
         "200 200 200 403 403 403 403 401 404 403"),
    Call("orders.mobile_restore_order", "POST", "/api/orders/{order}/mobile-restore", {"json": {}},
         "200 200 200 403 403 403 403 401 404 403"),
)


def _person(who: str) -> User | None:
    kind = PEOPLE[who]
    if kind is None:
        return None
    role, team = kind
    name = f"who_can_{next(_seq)}"
    if role != "PARTNER":
        user = create_user(name, f"가짜사람{next(_seq)}", role=role, team=team)
        if who.startswith("프리랜서"):
            designate(user.id, user.name)
        return user
    org = PartnerOrg(name=f"가짜협력사{next(_seq)}", is_active=True)
    db_session.add(org)
    db_session.commit()
    return create_user(name, role=role, partner_org_id=org.id)


def _order(call: Call, who: str, user: User | None) -> Order:
    stage, body = call.stage, _structured(call.stage)
    if call.endpoint in ("quest.api_order_quest_approve", "quest.api_order_quest_update_status"):
        body["quests"] = [confirm_quest_open(stage=stage)]
    order = Order(received_date="2030-01-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status=stage, is_erp_order=True, is_cabinet=True, structured_data=body)
    sync_erp_flat_columns(order, body)
    if who == "협력사":
        order.partner_org_id = user.partner_org_id
    db_session.add(order)
    db_session.flush()
    if who == "프리랜서":
        db_session.add(OrderFreelancerLink(order_id=order.id, user_id=user.id, relation="MANAGER_PRIMARY"))
    db_session.commit()
    return order


def _rows(call: Call, order: Order, user: User | None) -> dict[str, Any]:
    """이 주소가 고를 줄들을 만들고 자리 이름마다 번호를 준다."""
    made: dict[str, Any] = {"order": order.id, "version": 0}
    actor = user.id if user else None
    if "{event}" in call.path:
        row = OrderEvent(order_id=order.id, event_type="DRAWING_ASSIGNEE_SET", created_by_user_id=actor,
                         payload={"target": "assignments.drawing_assignee_user_ids", "before_ids": [], "after_ids": []})
        made["event"] = _saved(row)
    if "{change}" in call.path or "{change_set}" in repr(call.sent):
        made["change_set"] = f"who-can-{order.id}"
        row = OrderFieldChange(change_set_id=made["change_set"], order_id=order.id, path="schedule.measurement.time",
                               path_template="schedule.measurement.time", op="set", before_value="오후", after_value="오전",
                               actor_user_id=actor)
        made["change"] = _saved(row)
    if "{proposal}" in call.path:
        row = propose(db_session, action="add_construction_note", proposed_by="agent:cs", order=order,
                      params={"note": "가짜 메모"}, reason="시험",
                      evidence=[{"kind": "order", "ref": f"erp:order/{order.id}", "label": "주문"}],
                      source_kind="sweep", source_ref="1", level=2, now=now_utc_naive())
        db_session.commit()
        made.update(proposal=row.id, version=row.base_version)
    if user and DRAFT_KEY in call.path + repr(call.sent):
        _saved(OrderDraft(user_id=user.id, draft_key=DRAFT_KEY, step=4, payload=_DRAFT, schema_version=1,
                          expires_at=datetime.datetime.now() + datetime.timedelta(days=7)))
    if "restore" in call.endpoint and "field" not in call.endpoint:
        order.original_status, order.deleted_at = call.stage, "2030-01-02 00:00:00"
        if "mobile" not in call.endpoint:
            order.status = "DELETED"
        db_session.commit()
    return made


def _saved(row: Any) -> int:
    db_session.add(row)
    db_session.commit()
    return row.id


def _filled(value: Any, made: dict[str, Any]) -> Any:
    """몸통 속 ``"{order}"`` 는 정수로, 글자 사이의 자리는 글자로 채운다."""
    if isinstance(value, dict):
        return {key: _filled(inner, made) for key, inner in value.items()}
    if isinstance(value, list):
        return [_filled(inner, made) for inner in value]
    if isinstance(value, str) and (whole := re.fullmatch(r"\{(\w+)\}", value)):
        return made[whole.group(1)]
    if value == "<파일>":
        return (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), "a.png")
    return value


def _kept(order_id: int) -> tuple[Any, ...]:
    """주문이 바뀌었는지 견줄 값: 주문 수와 이 주문의 칸 모두."""
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    return db_session.query(Order).count(), [getattr(order, key) for key in Order.__mapper__.column_attrs.keys()]


def answer(app: Any, call: Call, who: str) -> str:
    """이 사람이 이 주소를 불렀을 때의 답. 다른 곳으로 보내면 가는 곳을, 그러면서 주문도 바꿨으면 + 를 붙인다."""
    user = _person(who)
    order = _order(call, who, user)
    made = _rows(call, order, user)
    client = client_for_user_or_anon(app, user)
    before = _kept(made["order"])
    reply = client.open(call.path.format(**made), method=call.method, **_filled(call.sent, made))
    if not reply.location:
        return str(reply.status_code)
    goes_to = re.sub(r"\d+", "#", urlsplit(reply.location).path)
    return f"{reply.status_code}{goes_to}{'+' if _kept(made['order']) != before else ''}"


@pytest.fixture
def everything_open(app, policy_on, switches, solapi_env, stub_solapi_ok):  # noqa: F811
    """운영처럼 문지기를 켜고, 스위치에 막혀 권한까지 가지 못하는 주소가 없게 연다."""
    switches.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "true")
    switches.setenv("FOMS_INLINE_EDIT_ENABLED", "true")
    switches.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "true")
    return app


@pytest.mark.parametrize("call", CALLS, ids=lambda call: f"{call.method} {call.endpoint}")
def test_every_person_gets_the_same_answer(everything_open, call):
    answers = {who: answer(everything_open, call, who) for who in PEOPLE}
    assert answers == dict(zip(PEOPLE, call.answers.split(), strict=True))


def test_no_order_address_is_missing_from_the_table(app):
    """새 구역이 답하는 주소와 방법이 모두 표에 있다."""
    ours = {endpoint for area in AREAS for endpoint in importlib.import_module(f"foms.areas.order_{area}.routes").NEW_VIEWS}
    served = {(rule.endpoint, method) for rule in app.url_map.iter_rules() if rule.endpoint in ours
              for method in rule.methods - {"HEAD", "OPTIONS"}}
    assert served == {(call.endpoint, call.method) for call in CALLS}
