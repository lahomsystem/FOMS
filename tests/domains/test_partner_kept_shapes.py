"""협력사 구역이 저장하는 이름과 모양을 글자로 굳힌다.

새 코드에 탈이 나면 옛 코드로 되돌린다. 그때 옛 코드는 그동안 새 코드가 저장한 것을 읽어야 한다. 그래서 설정 열쇠,
주문 문서의 칸, 알림 종류, 감사 이름, 비우는 캐시, 쿠키 이름을 옛 코드에서 읽어 ``tests/support/partner_kept_shapes.py``
에 적어 두고, 주문 접수부터 명세서와 AS 까지 한 줄거리를 돌려 견준다.

줄거리는 세 번 돌린다. 한 번은 켜 둔 코드로만 돌리고, 두 번은 한 걸음마다 옛 코드와 새 코드를 번갈아 돌린다. 번갈아
돌려도 끝까지 가면 한쪽이 쓴 것을 다른 쪽이 읽고 이어서 고칠 수 있다는 뜻이다. 옛 코드를 지울 때는 ``TURNS`` 에서
번갈아 돌리는 두 줄을 함께 지운다.
"""
from __future__ import annotations

import ast
import copy
import io
import itertools
import os
import re
from collections.abc import Callable, Iterator
from typing import Any, NamedTuple

import pytest

from db import db_session
from foms.services import channel_client
from foms.services.common import dashboard_cache
from foms.services.common.partner_order_filter import PARTNER_FILTER_COOKIE, PARTNER_FILTER_KEY
from foms.services.notifications.partner_push import PARTNER_PUSH_TITLES
from models import (
    Notification,
    Order,
    OrderAttachment,
    OrderItemOption,
    PartnerOrg,
    PartnerPayment,
    PartnerPriceList,
    PartnerStatement,
    PartnerStatementQuestion,
    SecurityLog,
    SystemSetting,
    User,
)
from tests.security import partner_fixtures, test_partner_item_options
from tests.security.partner_fixtures import _PAYLOAD, _client, _FakeStorage, _to_stage
from tests.security.test_partner_drawing_receipt import _send_drawing
from tests.security.test_partner_item_options import SHEET, _item
from tests.security.test_partner_option_fill import _body, _old_order
from tests.security.test_partner_statement_reminder import NOW
from tests.security.test_partner_statements import API, _confirmed_order, _cs
from tests.support import partner_admin_paths, partner_bills_paths, partner_kept_shapes as kept, partner_portal_paths
from tests.support.area_paths import AREAS_ENV, ROOT

# pytest 는 준비물을 이 파일에 있는 이름으로 찾는다.
world = partner_fixtures.world
priced = test_partner_item_options.priced

NEW_AREAS = ("partner_admin", "partner_bills", "partner_portal")
ALL_NEW = ",".join(NEW_AREAS)
#: 걸음마다 켤 구역. None 이면 시험을 돌릴 때 켜 둔 대로 둔다.
TURNS: dict[str, tuple[str, str] | None] = {
    "켜 둔 코드로만": None,
    "옛 코드부터 번갈아": ("", ALL_NEW),
    "새 코드부터 번갈아": (ALL_NEW, ""),
}
#: 설정 줄과 그 줄을 쓰는 구역.
SETTINGS = {
    "partner_statement_profile": "partner_admin",
    "partner_width_presets": "partner_bills",
    "partner_statement_reminder_state": "partner_bills",
}
TABLES = (PartnerOrg, PartnerPriceList, OrderItemOption, PartnerStatement, PartnerStatementQuestion, PartnerPayment)


# ── 값에서 모양만 남기기 ───────────────────────────────────────────────────
def _text_shape(text: str) -> str:
    """코드가 정한 글자는 그대로 두고, 날짜와 파일 길은 숫자만 가리고, 사람이 적은 글은 "글자" 로 줄인다."""
    if not text:
        return "빈 글자"
    if re.fullmatch(r"[A-Z][A-Z_]+|[a-z][a-z_]+", text):
        return text
    if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?([T ][\d:]+(\.\d+)?(\+00:00|Z)?)?|\d{2}:\d{2}", text):
        return re.sub(r"\d", "9", re.sub(r"\.\d+", "", text))
    if re.fullmatch(r"[\d,.]+", text):
        return "숫자 글자"
    if re.fullmatch(r"[\w./-]+/[\w./-]+", text, re.ASCII):
        return re.sub(r"\d+", "9", text)
    return "글자"


def _shape(value: Any) -> Any:
    if value is None or isinstance(value, bool):
        return "없음" if value is None else "참거짓"
    if isinstance(value, str):
        return _text_shape(value)
    if isinstance(value, dict):
        return {re.sub(r"\d+", "9", str(key)): _shape(inner) for key, inner in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        shapes = [_shape(inner) for inner in value]
        return sorted((s for i, s in enumerate(shapes) if s not in shapes[:i]), key=repr)
    return "수"


# ── 줄거리를 한 걸음씩 돌리며 적기 ─────────────────────────────────────────
def _setting_keys() -> set[str]:
    return {key for (key,) in db_session.query(SystemSetting.setting_key).filter(SystemSetting.setting_key.in_(SETTINGS))}


class Story:
    """걸음마다 새로 생긴 알림 종류, 감사 이름과 그 내용의 칸, 비운 캐시를 적는다."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, turns: tuple[str, str] | None):
        self._monkeypatch = monkeypatch
        self._turns: Iterator[str] | None = itertools.cycle(turns) if turns else None
        self._families: set[str] = set()
        self.steps: dict[str, dict[str, Any]] = {}
        #: 새 코드가 처음 만든 설정 줄. 바탕의 저장 함수는 설명 글을 받지 않아 이 줄의 설명 칸만 빈다.
        self.settings_from_new: set[str] = set()
        monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_family", lambda family: self._families.add(family) or 0)

    def _marks(self) -> tuple[int, int]:
        db_session.expire_all()
        return tuple(max((row.id for row in db_session.query(model.id)), default=0) for model in (Notification, SecurityLog))

    def step(self, name: str, work: Callable[[], Any]) -> Any:
        if self._turns is not None:
            self._monkeypatch.setenv(AREAS_ENV, next(self._turns))
        notice, log = self._marks()
        self._families.clear()
        had_settings = _setting_keys()
        answer = work()
        if hasattr(answer, "status_code"):
            assert answer.status_code in (200, 201, 302), (name, answer.status_code, answer.get_data(as_text=True)[:400])
            answer = answer.get_json()["data"] if answer.is_json else None
        db_session.commit()
        new_areas = os.environ.get(AREAS_ENV, "").split(",")
        self.settings_from_new |= {key for key in _setting_keys() - had_settings if SETTINGS[key] in new_areas}
        self.steps[name] = {
            "알림": sorted({n.notification_type for n in db_session.query(Notification).filter(Notification.id > notice)}),
            "감사": {row.action: sorted(row.detail or {}) for row in db_session.query(SecurityLog).filter(SecurityLog.id > log)
                   if row.action},
            "캐시": sorted(self._families),
        }
        return answer


def _photo() -> tuple[io.BytesIO, str]:
    return io.BytesIO(b"x" * 10), "a.jpg"


def _stand_ins(monkeypatch: pytest.MonkeyPatch) -> None:
    """바깥으로 나가는 길을 옛 코드와 새 코드에서 모두 막는다. 번갈아 돌리면 두 코드가 다 불린다."""
    storage = _FakeStorage()
    monkeypatch.setattr(channel_client, "CHANNEL_APP_SECRET", "")
    with pytest.MonkeyPatch.context() as switch:
        for areas in ("", ALL_NEW):
            switch.setenv(AREAS_ENV, areas)
            for name, value in (("get_storage", lambda: storage),
                                ("schedule_order_attachment_thumbnail_generation", lambda *a, **k: None),
                                ("revision_push", lambda *a, **k: None), ("partner_push", lambda *a, **k: None),
                                ("as_channel_push", lambda *a, **k: ({"success": True}, 200))):
                partner_portal_paths.patch_all(monkeypatch, name, value)
            monkeypatch.setattr(*partner_admin_paths.patch_target("get_storage"), lambda: storage)


def _orders(story: Story, partner) -> tuple[int, int]:
    """주문을 넣고, 고치고, 도면을 주고받아 확정하고, AS 까지 접수한다.

    담당 바꾸기는 SQLite 가 담당 표의 조건 붙은 유일 규칙을 몰라 여기서 못 돌린다. ``test_partner_manager_pg`` 가 본다.
    """
    choice = _item(lines=[{"key": "r4", "qty": 1, "memo": "왼쪽"}], customs=[{"text": "선반 하나 더"}])
    order = {**_PAYLOAD, "items": [choice], "measured_time": "10:30",
             "requested_construction_date": "2026-11-20", "requested_construction_time": "09:00"}
    oid = story.step("주문 넣기", lambda: partner.post("/api/partner/orders", json=order))["order_id"]
    url = f"/api/partner/orders/{oid}"
    for kind in ("photo", "draft"):
        sent = story.step(f"파일 올리기 {kind}", lambda kind=kind: partner.post(
            f"{url}/files", data={"kind": kind, "file": _photo()}, content_type="multipart/form-data"))
        if kind == "photo":
            photo = sent["attachment_id"]
    story.step("사진을 제품에 잇기", lambda: partner.patch(f"{url}/attachments/{photo}", json={"item_index": 0}))
    items = db_session.get(Order, oid).structured_data["items"]
    edited = {**choice, "uid": items[0]["uid"], "options": {"lines": [{"key": "r4", "qty": 2}]}}
    story.step("품목 고치기", lambda: partner.put(f"{url}/items", json={"items": [edited]}))
    story.step("정보 고치기", lambda: partner.put(f"{url}/info", json={
        "customer_name": "홍길순", "customer_phone": "010-1234-5679", "address": "서울시 어딘가 2", "measured_on": "2026-10-08",
        "requested_construction_date": "2026-11-21", "requested_construction_time": "10:00"}))
    _send_drawing(oid)
    story.step("도면 수정 요청", lambda: partner.post(f"{url}/revision", content_type="multipart/form-data",
                                                data={"note": "문 방향을 바꿔 주세요", "photos": [_photo()]}))
    _send_drawing_again(oid)
    story.step("도면 받음", lambda: partner.post(f"{url}/drawing-receipt", json={}))
    story.step("도면 확정", lambda: partner.post(f"{url}/approve-drawing", json={"idempotency_key": "k1"}))
    _to_stage(oid, "COMPLETED")
    first = story.step("AS 접수", lambda: partner.post(f"{url}/as", content_type="multipart/form-data",
                                                     data={"content": "문짝 처짐", "defer_push": "1"}))
    story.step("AS 사진", lambda: partner.post(f"{url}/as/files", content_type="multipart/form-data",
                                             data={"as_log_id": first["reception_log_id"], "file": _photo()}))
    story.step("AS 고치기", lambda: partner.post(f"{url}/as/edit", data={"content": "문 두 짝 처짐", "change_note": "두 짝"}))
    story.step("AS 방에 보내기", lambda: partner.post(f"{url}/as/push", json={}))

    waiting = story.step("실측 전 주문 넣기", lambda: partner.post(
        "/api/partner/orders", json={**order, "measured_done": False}))["order_id"]
    return oid, waiting


def _waiting_order(story: Story, partner, order_id: int) -> None:
    """실측 전 주문의 도면을 요청하고, 다른 주문 하나는 지운다."""
    url = "/api/partner/orders"
    story.step("도면 요청", lambda: partner.post(f"{url}/{order_id}/request-drawing", json={}))
    again = story.step("지울 주문 넣기", lambda: partner.post(url, json={**_PAYLOAD, "items": [_item(state="none")]}))["order_id"]
    story.step("주문 지우기", lambda: partner.post(f"{url}/{again}/delete", json={"reason": "손님이 그만두셨습니다"}))
    story.step("내 전화 고치기", lambda: partner.post("/api/partner/me/phone", json={"contact_phone": "010-2222-3333"}))


def _statements(story: Story, app, w: dict[str, int], partner) -> None:
    """명세서를 쓰고, 고치고, 발행하고, 문의에 답하고, 수정본을 내고, 입금을 적는다."""
    cs = _cs(app)
    oid = _confirmed_order(app, w, [_item(lines=[{"key": "r4", "qty": 1}], customs=[{"text": "선반 하나 더"}])])
    uid = db_session.get(Order, oid).structured_data["items"][0]["uid"]

    def send(name: str, path: str, **body: Any) -> dict[str, Any]:
        return story.step(name, lambda: cs.post(f"{API}/{path}", json=body))

    paper = send("명세서 초안", f"orders/{oid}/draft")
    paper = send("명세서 옵션 고치기", f"{paper['id']}/options", version=paper["version"], items={
        uid: {"lines": [{"key": "r4", "qty": 2}], "customs": [{"text": "선반 하나 더"}], "reason": "도면 기준"}})
    paper = send("명세서 저장", f"{paper['id']}/save", version=paper["version"], edits=[
        {"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 자리"},
        {"ref": "1-2", "unit_price": 150000, "reason": "협의 단가"}, {"ref": "1-3", "amount": 50000}])
    paper = send("명세서 발행", f"{paper['id']}/issue", version=paper["version"])
    page = partner.get(f"/partner/statements/{paper['id']}")
    assert page.status_code == 200
    asks = f"/api/partner/statements/{paper['id']}"
    story.step("명세서 문의", lambda: partner.post(f"{asks}/questions", json={"text": "금액이 다릅니다", "line_ref": "1-2"}))
    question = db_session.query(PartnerStatementQuestion.id).filter_by(statement_id=paper["id"]).scalar()
    send("명세서 문의에 답하기", f"{paper['id']}/questions/{question}/answer", text="협의한 단가입니다")
    story.step("명세서 확인", lambda: partner.post(f"{asks}/ack", json={}))
    paid = story.step("입금 적기", lambda: cs.post("/api/partner-payments", json={
        "org_id": w["org_a"], "paid_on": "2026-11-11", "amount": "100,000", "memo": "입금", "statement_id": paper["id"]}))
    story.step("입금 지우기", lambda: cs.post(f"/api/partner-payments/{paid['payments'][0]['id']}/void", json={"reason": "잘못"}))
    fixed = send("명세서 수정본", f"{paper['id']}/revise", reason="단가 다시 협의")
    fixed = send("수정본 발행", f"{fixed['id']}/issue", version=fixed["version"])
    send("명세서 무르기", f"{fixed['id']}/void", reason="출고 취소", version=fixed["version"])
    other = _confirmed_order(app, w, [_item(lines=[{"key": "r4", "qty": 1}])])
    story.step("발행 재촉", lambda: partner_bills_paths.remind_unissued_partner_statements(db_session, now=NOW))
    spare = send("버릴 초안", f"orders/{other}/draft")
    send("초안 버리기", f"{spare['id']}/discard", version=spare["version"])


def _office(story: Story, app, w: dict[str, int]) -> None:
    """관리 화면에서 저장하는 것과 협력사 직원에게 알리는 것."""
    admin, org = _client(app, db_session.get(User, w["admin"])), w["org_a"]
    prices = {"sheet": SHEET, "label": "12월판", "effective_from": "2026-12-01"}
    base = db_session.query(PartnerPriceList.id).filter_by(partner_org_id=org).scalar()
    story.step("단가표 저장", lambda: admin.post(f"/api/admin/partners/{org}/price-lists", json={**prices, "base_id": base}))
    story.step("양식 정보 저장", lambda: admin.post(f"/api/admin/partners/{org}/statement-profile", json={
        "version": 0, "supplier": {"name": "가짜공급", "doc_prefix": "ab", "accounts": "가짜은행 000-0"},
        "receiver": {"ceo": "가나대표", "doc_prefix": "rd"}}))
    story.step("빼는 폭 저장", lambda: admin.post(f"{API}/width-presets/{org}", json={
        "version": 0, "presets": [{"name": "스타일러 자리", "minus": "680", "product": "슬라이딩"}]}))
    _accounts(story, admin)
    story.step("공지", _notice)
    notice = db_session.query(Notification.id).filter_by(notification_type="PARTNER_NOTICE", target_user_id=w["partner_a"]).scalar()
    partner = _client(app, db_session.get(User, w["partner_a"]))
    story.step("공지 확인", lambda: partner.post(f"/api/partner/notices/{notice}/ack"))
    old = _old_order(app, {**w, "partner_a": w["partner_b"], "org_a": w["org_b"]}, names=("슬라이딩",))
    story.step("옵션 채우기", lambda: admin.post(f"{API}/orders/{old}/options", json=_body(
        old, {"base": "슬라이딩", "lines": [{"key": "r4", "qty": 2}]})))


def _accounts(story: Story, admin) -> None:
    """협력사와 그 직원 계정을 만들고 고친다."""
    pages = "/admin/partners"
    story.step("협력사 만들기", lambda: admin.post(pages, data={"name": "마바가구", "contact_name": "마바", "contact_phone": "02-000-0000"}))
    org = db_session.query(PartnerOrg.id).filter_by(name="마바가구").scalar()
    story.step("로고 바꾸기", lambda: admin.post(f"{pages}/{org}/logo", data={"logo": (io.BytesIO(b"x"), "logo.png")},
                                             content_type="multipart/form-data"))
    story.step("직원 만들기", lambda: admin.post(f"{pages}/{org}/users", data={
        "username": "mabastaff", "name": "마바 직원", "password": "Passw0rd!23", "contact_phone": "010-5555-6666"}))
    user = db_session.query(User.id).filter_by(username="mabastaff").scalar()
    story.step("직원 전화 고치기", lambda: admin.post(f"{pages}/users/{user}/phone", data={"contact_phone": "010-5555-7777"}))
    story.step("직원 비밀번호 바꾸기", lambda: admin.post(f"{pages}/users/{user}/password", data={"password": "Passw0rd!45"}))
    story.step("직원 끄기", lambda: admin.post(f"{pages}/users/{user}/toggle"))
    story.step("협력사 끄기", lambda: admin.post(f"{pages}/{org}/toggle"))


def _notice() -> None:
    partner_portal_paths.create_partner_notice(db_session, title="안내", message="내용", actor_user_id=None, actor_name="본사", apply=True)


class Played(NamedTuple):
    """줄거리를 끝까지 돌린 뒤에 남은 것."""

    story: Story
    done_order: int
    waiting_order: int
    waiting_doc: dict[str, Any]


@pytest.fixture(params=list(TURNS))
def played(request, app, priced, monkeypatch) -> Played:
    _stand_ins(monkeypatch)
    partner = _client(app, db_session.get(User, priced["partner_a"]))
    partner.get("/partner")
    story = Story(monkeypatch, TURNS[request.param])
    done, waiting = _orders(story, partner)
    waiting_doc = _shape(db_session.get(Order, waiting).structured_data)
    _waiting_order(story, partner, waiting)
    _statements(story, app, priced, partner)
    _office(story, app, priced)
    return Played(story, done, waiting, waiting_doc)


def _rows(model: Any) -> list[dict[str, Any]]:
    """표의 줄에서 JSON 칸과 상태 칸만 모양으로 읽는다. 나머지 칸은 이름만 본다(test_table_columns)."""
    db_session.expire_all()
    names = [c.name for c in model.__table__.columns if c.type.python_type in (dict, list) or c.name in ("status", "stage", "state")]
    return _shape([{name: getattr(row, name) for name in names} for row in db_session.query(model)])


def _measure(played: Played) -> dict[str, Any]:
    """굳힌 글자와 견줄 것을 한데 모은다."""
    settings = {row.setting_key: {"value": _shape(row.setting_value), "description": row.description}
                for row in db_session.query(SystemSetting).filter(SystemSetting.setting_key.in_(SETTINGS))}
    doc = db_session.get(Order, played.done_order).structured_data
    return {
        "STEPS": played.story.steps,
        "SETTINGS": settings,
        "WAITING_ORDER": played.waiting_doc,
        "DONE_ORDER": _shape(doc),
        "FILE_KEYS": _shape([row.storage_key for row in db_session.query(OrderAttachment)]),
        "ROWS": {model.__tablename__: _rows(model) for model in (PartnerPriceList, OrderItemOption, PartnerStatement)},
    }


def test_everything_saved_keeps_its_name_and_shape(played):
    found = _measure(played)
    expected = copy.deepcopy(kept.SAVED)
    for key in played.story.settings_from_new:
        expected["SETTINGS"][key]["description"] = None
    assert set(found) == set(expected)
    for name, value in found.items():
        assert value == expected[name], name


def _send_drawing_again(order_id: int) -> None:
    """수정 요청에 맞춰 도면을 다시 보낸 것. 앞의 이력은 그대로 둔다."""
    history = list(db_session.get(Order, order_id).structured_data["drawing_transfer_history"])
    _send_drawing(order_id)
    order = db_session.get(Order, order_id)
    sent = order.structured_data["drawing_transfer_history"]
    order.structured_data = {**order.structured_data, "drawing_transfer_history": [*history, *sent]}
    db_session.commit()


def test_table_columns():
    for model in TABLES:
        assert [column.name for column in model.__table__.columns] == kept.COLUMNS[model.__tablename__]


def test_push_kinds_and_titles(app, priced, monkeypatch):
    """협력사 직원의 휴대폰에 가는 다섯 알림. 이미 받은 알림을 누르면 이 종류 이름을 보고 주문 화면을 연다."""
    _stand_ins(monkeypatch)
    assert PARTNER_PUSH_TITLES == kept.PUSH_TITLES
    partner = _client(app, db_session.get(User, priced["partner_a"]))
    made = partner.post("/api/partner/orders", json={**_PAYLOAD, "items": [_item(state="none")]})
    order = db_session.get(Order, made.get_json()["data"]["order_id"])
    for kind, title in kept.PUSH_TITLES.items():
        partner_portal_paths.notify_partner_staff(db_session, order, kind, {
            "before": "2026-11-10", "after": "2026-11-11", "date": "2026-11-11", "time": "10:00"})
        db_session.flush()
        sent = db_session.query(Notification).filter_by(notification_type=kind)
        assert {(n.title, n.target_type) for n in sent} == {(f"협력사 주문 · {title}", "USER")}


def _written_names() -> dict[str, str]:
    """새 구역 코드에 글자로 적힌 알림 종류 · 감사 이름 · 쓰기 정책 이름과, 그 글자가 있는 파일."""
    found: dict[str, str] = {}
    for area in NEW_AREAS:
        for path in sorted((ROOT / "foms/areas" / area).rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Constant) and re.fullmatch(r"(PARTNER|DRAWING_REVISION|QUEST)_[A-Z_]+", str(node.value)):
                    found[node.value] = path.relative_to(ROOT).as_posix()
    return found


def test_new_code_makes_no_new_names():
    """줄거리가 지나가지 않는 갈래에서도 새 이름을 쓰지 않는다. 옛 코드는 모르는 이름을 읽지 못한다."""
    names = _written_names()
    assert "PARTNER_ORDER_CREATED" in names, "새 코드에서 이름을 하나도 읽지 못했다"
    assert {name: place for name, place in names.items() if name not in kept.NAMES} == {}


def test_partner_choice_cookie_keeps_its_name(app, world):
    """직원이 고른 협력사를 30일 동안 기억하는 쿠키. 이름이 바뀌면 모두의 선택이 한꺼번에 풀린다."""
    assert (PARTNER_FILTER_COOKIE, PARTNER_FILTER_KEY) == ("foms_partner_org", "partner_org")
    staff = _client(app, db_session.get(User, world["staff"]))
    answer = staff.get(f"/erp/dashboard?partner_org={world['org_a']}")
    [cookie] = [line for line in answer.headers.getlist("Set-Cookie") if line.startswith("foms_partner_org=")]
    assert cookie.startswith(f"foms_partner_org={world['org_a']};")
    assert {"Max-Age=2592000", "HttpOnly", "Path=/", "SameSite=Lax"} <= {part.strip() for part in cookie.split(";")}
