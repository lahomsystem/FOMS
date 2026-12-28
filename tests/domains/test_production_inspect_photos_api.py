"""최종 검수 사진 API(설계서 2026-12-23 최종 검수 사진 §7) — 권한 표 · 상태 · 도면 바뀜 · 지운 사진 가리기."""

from __future__ import annotations

import copy
import io
import json
import re

import pytest
from PIL import Image
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.files.list_thumb import list_thumb_key
from foms.areas.production_base.service import inspect_photos as new_ip
from foms.areas.production_marks.queries import inspect_photo_write as new_writer
from foms.services.production import inspect_photo_write as old_writer
from foms.services.production import inspect_photos as old_ip
from tests.support.production_marks_paths import module
from tests.support.production_part_marks_play import masked, old_and_new
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderAttachment,
    OrderEvent,
    ProductionInspectPhoto,
    ProductionPartMark,
    SecurityLog,
    User,
)
from tests.domains.test_heic_convert import _heic_bytes
from tests.domains.test_production_drawing_notes_api import FakeStorage
from tests.domains.test_production_part_marks_api import _code, _login, _order, _user
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture
from tests.support.query_count import count_queries

writer = module("inspect_photo_write")
ip = module("inspect_photos")
URL = "/api/production/inspect-photos"


@pytest.fixture
def storage(monkeypatch):
    fake = FakeStorage()
    monkeypatch.setattr(writer, "get_storage", lambda: fake)
    return fake


def _jpg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), (90, 120, 200)).save(out, "JPEG")
    return out.getvalue()


def _inspecting(n: int = 2, *, state: str = "NEED"):
    """검수를 시작한 주문(장마다 검수 줄)."""
    order = _order(n)
    for key in order.keys:
        db_session.add(ProductionPartMark(order_id=order.id, drawing_key=key, part="inspect", state=state))
    db_session.commit()
    return order


def _edit(order, change) -> None:
    row = db_session.get(Order, order.id)
    sd = copy.deepcopy(row.structured_data)
    change(sd)
    row.structured_data = sd
    flag_modified(row, "structured_data")
    db_session.commit()


def _second_factory(order, j: int) -> None:
    from foms.services.orders.drawing_factory import DRAWING_FACTORY_KEY

    _edit(order, lambda sd: sd.update({DRAWING_FACTORY_KEY: {"sheets": {sd["drawing_current_files"][j]["sheet_id"]: 2}}}))


def _person(name: str, *, part=None, role="STAFF", team="PRODUCTION", lead=False, factory=None):
    person = _user(name, part=part, role=role, team=team)
    row = db_session.get(User, person.id)
    row.production_lead = lead or None
    if factory:
        row.production_factory = factory
    db_session.commit()
    return person


def _add(client, order, j=0, *, data=None, name="검수.jpg", key=None, token=None):
    return client.post(URL, data={"order_id": str(order.id), "drawing_key": key or order.keys[j],
                                  "file": (io.BytesIO(data or _jpg()), name)}, content_type="multipart/form-data",
                       headers={"Idempotency-Key": token} if token else None)


def _list(client, order, key=None):
    return client.get(URL, query_string={"order_id": order.id, "drawing_key": key or order.keys[0]})


def _photo(order, j=0, *, ident=None, factory=1) -> int:
    row = ProductionInspectPhoto(order_id=order.id, drawing_ident=ident or f"sheet:{order.keys[j].split('/')[0]}-s{j}",
                                 drawing_key=order.keys[j], factory=factory,
                                 storage_key=f"orders/{order.id}/production/p{j}_{ident or 'x'}_{db_session.query(ProductionInspectPhoto).count()}.jpg".replace(":", "_"),
                                 filename="p.jpg", file_size=1, created_by_name="검수담당")
    db_session.add(row)
    db_session.commit()
    return int(row.id)


def _made(order) -> None:
    row = db_session.get(Order, order.id)
    row.status = row.erp_stage_code = "CONSTRUCTION"
    db_session.commit()
    _edit(order, lambda sd: sd["workflow"].update(stage="CONSTRUCTION"))


def test_inspector_adds_sees_and_deletes(client, storage):
    order = _inspecting()
    _login(client, _person("이검수", part="inspect"))
    resp = _add(client, order)
    assert resp.status_code == 200, resp.get_json()
    photo = resp.get_json()["data"]["photo"]
    assert photo["by"] == "이검수" and photo["url"].startswith("/api/files/view/orders/")
    body = _list(client, order).get_json()["data"]
    assert [p["id"] for p in body["photos"]] == [photo["id"]] and body["can_add"] and body["can_delete"]
    assert _list(client, order, order.keys[1]).get_json()["data"]["photos"] == []
    assert client.delete(f"{URL}/{photo['id']}").status_code == 200
    assert _list(client, order).get_json()["data"]["photos"] == []
    assert client.delete(f"{URL}/{photo['id']}").status_code == 404
    db_session.expire_all()
    row = db_session.get(ProductionInspectPhoto, photo["id"])
    assert row.deleted_by_name == "이검수" and row.deleted_at is not None
    kinds = [e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=order.id).order_by(OrderEvent.id)]
    assert kinds == ["PRODUCTION_INSPECT_PHOTO_ADDED", "PRODUCTION_INSPECT_PHOTO_DELETED"]
    assert db_session.query(SecurityLog).filter(SecurityLog.action.in_(kinds)).count() == 2
    job = db_session.query(DomainSideEffectOutbox).filter_by(effect_type="STORAGE_DELETE").one()
    assert job.payload["object_key"] == row.storage_key and job.available_at > row.deleted_at
    # 주문 첨부로는 만들지 않는다(첨부 목록 · 채널톡에 안 섞임)
    assert db_session.query(OrderAttachment).filter_by(order_id=order.id).count() == 0


@pytest.mark.parametrize("person,status", [
    (dict(part="cut"), 403), (dict(part="inspect"), 200), (dict(part="inspect", factory=2), 403),
    (dict(lead=True), 200), (dict(lead=True, factory=2), 403), (dict(role="ADMIN", team=None), 200),
    (dict(team="CONSTRUCTION"), 403), (dict(team="SHIPMENT"), 403),
])
def test_who_may_add_and_delete_before_made(client, storage, policy_on, person, status):
    order = _inspecting()
    photo = _photo(order)
    _login(client, _person("누구", **person))
    assert _add(client, order).status_code == status
    assert client.delete(f"{URL}/{photo}").status_code == status
    assert len(storage.objects) == (1 if status == 200 else 0)


@pytest.mark.parametrize("person,status", [
    (dict(part="inspect"), 403), (dict(lead=True), 403), (dict(role="ADMIN", team=None), 200)])
def test_after_made_only_admin_deletes(client, storage, person, status):
    order = _inspecting()
    photo = _photo(order)
    _made(order)
    _login(client, _person("누구", **person))
    assert _list(client, order).get_json()["data"]["can_delete"] is (status == 200)
    resp = client.delete(f"{URL}/{photo}")
    assert resp.status_code == status
    if status == 403:
        assert _code(resp) == "ALREADY_MADE"
    assert _add(client, order).status_code == 409  # 제작 완료 뒤에는 아무도 더 올리지 않는다


def test_second_factory_sheet_belongs_to_second_factory(client, storage):
    order = _inspecting()
    _second_factory(order, 1)
    _login(client, _person("이공장", part="inspect", factory=2))
    assert _add(client, order, 1).status_code == 200
    assert _add(client, order, 0).status_code == 403
    assert db_session.query(ProductionInspectPhoto).one().factory == 2


def test_date_done_sheet_is_made(monkeypatch):
    sd = {"workflow": {"stage": "PRODUCTION"}}
    monkeypatch.setattr(ip, "date_done_map", lambda _sd: {"2026-12-24": {"keys": ["a"]}, "2026-12-25": None})
    assert ip.sheet_made(sd, "a", 1) and not ip.sheet_made(sd, "b", 1)


def test_not_before_inspection_starts(client, storage):
    order = _order(1)
    _login(client, _person("이검수", part="inspect"))
    resp = _add(client, order)
    assert (resp.status_code, _code(resp)) == (409, "INSPECT_NOT_STARTED")
    assert _list(client, order).get_json()["data"]["can_add"] is False


def test_finished_inspection_still_accepts(client, storage):
    for state in ("DONE",):
        order = _inspecting(1, state=state)
        _login(client, _person("이검수", part="inspect"))
        assert _add(client, order).status_code == 200


def test_old_drawing_key_and_bad_files_are_refused(client, storage):
    order = _inspecting()
    _login(client, _person("이검수", part="inspect"))
    resp = _add(client, order, key="old/d0.png")
    assert (resp.status_code, _code(resp)) == (409, "DRAWING_NOT_CURRENT")
    assert _add(client, order, data=b"%PDF-1.4", name="a.jpg").status_code == 400
    assert _add(client, order, data=b"<svg xmlns='http://www.w3.org/2000/svg'/>", name="a.svg").status_code == 400
    assert client.post(URL, data={"order_id": "x"}).status_code == 400
    assert client.get(URL).status_code == 400
    assert storage.objects == {} and db_session.query(ProductionInspectPhoto).count() == 0


@pytest.mark.parametrize("name", ["IMG_1.HEIC", "IMG_1.jpg", "photo"])
def test_heic_is_stored_as_shrunk_jpeg(client, storage, name):
    """이름이 아니라 내용으로 본다. 태블릿이 못 줄이는 형식이라 서버가 다른 사진과 같은 크기로 줄인다."""
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    assert _add(client, order, data=_heic_bytes((2400, 1200)), name=name).status_code == 200
    key, data = next(iter(storage.objects.items()))
    image = Image.open(io.BytesIO(data))
    assert key.endswith(".jpg") and (image.format, image.size) == ("JPEG", (1920, 960))


def test_server_keeps_the_jpeg_it_got(client, storage):
    """줄이기는 올리는 태블릿이 한다. 서버는 받은 JPEG 를 다시 줄이지 않는다."""
    raw = io.BytesIO()
    Image.new("RGB", (4000, 3000), (90, 120, 200)).save(raw, "JPEG")
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    assert _add(client, order, data=raw.getvalue()).status_code == 200
    assert next(iter(storage.objects.values())) == raw.getvalue()


def test_same_upload_sent_twice_is_one_photo(client, storage):
    """답만 끊겨 다시 눌렀다 — 같은 번호면 먼저 저장한 사진을 답한다. 지운 뒤에 온 같은 번호는 되살리지 않는다."""
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    first = _add(client, order, token="a1").get_json()["data"]["photo"]
    assert _add(client, order, token="a1").get_json()["data"]["photo"]["id"] == first["id"]
    assert len(storage.objects) == 1 and db_session.query(ProductionInspectPhoto).count() == 1
    assert _add(client, order, token="a2").get_json()["data"]["photo"]["id"] != first["id"]
    assert client.delete(f"{URL}/{first['id']}").status_code == 200
    again = _add(client, order, token="a1")
    assert (again.status_code, _code(again)) == (409, "PHOTO_GONE")


def test_same_upload_racing_keeps_the_first_file_only(client, storage, monkeypatch):
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    first = _add(client, order, token="r1").get_json()["data"]["photo"]
    real, calls = ip.find_upload, []

    def not_yet(*args):
        calls.append(1)
        return None if len(calls) == 1 else real(*args)  # 먼저 볼 때는 아직 없었다

    monkeypatch.setattr(ip, "find_upload", not_yet)
    assert _add(client, order, token="r1").get_json()["data"]["photo"]["id"] == first["id"]
    assert len(calls) == 2 and len(storage.objects) == 1 and len(storage.deleted) == 1


def test_photo_file_cannot_become_an_attachment(client, storage, monkeypatch):
    """첨부로 등록했다가 지우면 검수 사진 파일이 없어진다 — 등록부터 막는다(지운 사진 · 작은 그림도)."""
    from foms.api.files import direct_upload

    monkeypatch.setattr(storage, "object_exists", lambda key: True, raising=False)
    monkeypatch.setattr(direct_upload, "get_storage", lambda: storage)
    order = _inspecting(1)
    _login(client, _person("관리자", role="ADMIN", team=None))
    photo = _add(client, order).get_json()["data"]["photo"]
    key = next(iter(storage.objects))

    def attach(k):
        return client.post(f"/api/orders/{order.id}/attachments/complete",
                           json={"key": k, "filename": "a.jpg", "category": "production", "item_index": 0, "size": 10})

    for k in (key, list_thumb_key(key)):
        resp = attach(k)
        assert resp.status_code == 400 and "검수 사진" in resp.get_json()["message"], resp.get_json()
    assert client.delete(f"{URL}/{photo['id']}").status_code == 200
    assert attach(key).status_code == 400
    assert db_session.query(OrderAttachment).filter_by(order_id=order.id).count() == 0


def test_deleted_photo_file_is_really_removed_after_grace(client, storage, monkeypatch):
    """다른 지우기 길에서 지키는 규칙이 검수 사진 자신의 지우기까지 막지는 않는다."""
    from foms.services import storage_delete_handler as handler

    gone: list[str] = []
    monkeypatch.setattr(handler, "_delete_object", gone.append)
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    photo = _add(client, order).get_json()["data"]["photo"]
    key = next(iter(storage.objects))
    assert client.delete(f"{URL}/{photo['id']}").status_code == 200
    for job in db_session.query(DomainSideEffectOutbox).filter_by(effect_type="STORAGE_DELETE"):
        handler.handle_storage_delete(job)
    assert key in gone


def test_uploaded_file_is_removed_when_the_write_fails(client, storage, monkeypatch):
    order = _inspecting(1)
    _login(client, _person("이검수", part="inspect"))
    real, calls = ip.sheet_made, []

    def made_meanwhile(*args):
        calls.append(1)
        return len(calls) > 1 or real(*args)  # 올리는 사이에 제작 완료가 됐다

    monkeypatch.setattr(ip, "sheet_made", made_meanwhile)
    resp = _add(client, order)
    assert (resp.status_code, _code(resp)) == (409, "ALREADY_MADE")
    assert storage.objects == {} and len(storage.deleted) == 1


def test_photos_follow_replaced_drawing(client):
    order = _inspecting(2)
    ident = f"sheet:{order.keys[0].split('/')[0]}-s0"
    kept = _photo(order, 0, ident=ident)
    moved = {ident: "sheet:new"}
    sd = {"drawing_current_files": [{"key": "new.png", "filename": "n.png", "sheet_id": "new"},
                                    {"key": order.keys[1], "filename": "b.png", "sheet_id": f"{order.keys[1].split('/')[0]}-s1"}]}
    rows = ip.rows_by_order(db_session, [order.id])[order.id]
    from unittest.mock import patch

    with patch.object(ip, "successor_idents", return_value=moved):
        assert [p["id"] for p in ip.views_by_key(sd, rows)["new.png"]] == [kept]
        groups = ip.drawing_groups(sd, rows)
        assert [(g["label"], g["by"]) for g in groups] == [("도면 1/2", "검수담당")]
        assert ip.drawing_groups(sd, rows, hidden_keys=["new.png"]) == []
    with patch.object(ip, "successor_idents", return_value={}):
        assert ip.views_by_key(sd, rows) == {}  # 품목이 취소돼 빠진 도면


def test_order_card_photo_moves_to_first_drawing(client, storage):
    order = _order(0)
    db_session.add(ProductionPartMark(order_id=order.id, drawing_key="@order", part="inspect", state="NEED"))
    db_session.commit()
    _login(client, _person("이검수", part="inspect"))
    assert _add(client, order, key="@order").status_code == 200
    rows = ip.rows_by_order(db_session, [order.id])[order.id]
    assert list(ip.views_by_key({}, rows)) == ["@order"]
    assert list(ip.views_by_key({"drawing_current_files": [{"key": "k1", "filename": "a.png"}]}, rows)) == ["k1"]


def test_deleted_photo_url_is_404(client):
    order = _inspecting(1)
    photo = _photo(order)
    key = db_session.get(ProductionInspectPhoto, photo).storage_key
    folder, name = key.rsplit("/", 1)
    _login(client, _person("관리자", role="ADMIN", team=None))
    from foms.api.files import routes

    with client.application.test_request_context():
        assert routes._deny_deleted_attachment(key) is None
    assert client.delete(f"{URL}/{photo}").status_code == 200
    for url in (f"/api/files/view/{key}", f"/api/files/view/{folder}/sthumb320_{name}.jpg", f"/api/files/view/{folder}/sthumb640_{name}.jpg"):
        assert client.get(url).status_code == 404
    with client.application.test_request_context():
        assert routes._deny_deleted_attachment(key)[0] == 404


def test_list_reads_all_orders_in_one_query(client):
    ids = [o.id for o in (_inspecting(1), _inspecting(1), _inspecting(1))]
    assert count_queries(lambda: ip.rows_by_order(db_session, ids))[1] == 1


def test_login_required(client):
    assert client.get(URL).status_code in (302, 401)


def _rows_left(order) -> list:
    """그 주문에 남은 사진 · 기록 · 감사 · 파일 지우기 예약 줄. 번호 칸은 뺀다."""
    db_session.expire_all()
    seen = []
    for model, chosen in ((ProductionInspectPhoto, ProductionInspectPhoto.order_id == order.id), (OrderEvent, OrderEvent.order_id == order.id),
                          (SecurityLog, SecurityLog.target_id == order.id), (DomainSideEffectOutbox, DomainSideEffectOutbox.payload.isnot(None))):
        rows = db_session.query(model).filter(chosen).order_by(model.id).all()
        seen.append([{c.name: getattr(row, c.name) for c in model.__table__.columns if c.name not in ("id", "source_id")} for row in rows
                     if model is not DomainSideEffectOutbox or row.payload["order_id"] == order.id])
    return seen


def _hide_numbers(seen, order):
    """두 번 만든 주문이라 다를 수밖에 없는 것(주문 번호 · 도면 열쇠 · 사진 번호 · 파일 앞 번호)을 가린다."""
    text = json.dumps(masked(seen), ensure_ascii=False).replace(order.keys[0].split("/")[0], "도면")
    for pattern, word in ((rf"orders/{order.id}/", "orders/O/"), (r"/\d{4}_inspect_[0-9a-f]{12}", "/파일"), (rf"#{order.id}\b", "#O"),
                          (r'"(order_id|target_id|photo_id|deleted)": \d+', r'"\1": 0'), (r"inspect_photo:\d+:", "inspect_photo:0:")):
        text = re.sub(pattern, word, text)
    return json.loads(text)


def _photo_story(client, fake, people: dict) -> list:
    """사진을 보고 · 올리고 · 지우는 요청을 차례로 보내고 답과 남은 것을 모은다."""
    order, seen = _inspecting(), []

    def keep(resp):
        seen.append((resp.status_code, resp.get_json(), resp.headers.get("Cache-Control")))
        return resp.get_json()["data"]

    for person in (None, people["cut"], people["inspect"]):
        with client.session_transaction() as sess:
            sess.clear()
        if person:
            _login(client, person)
        keep(_list(client, order))
        keep(_add(client, order))
        keep(client.delete(f"{URL}/999999"))
    first = keep(_add(client, order, 1, token="once"))["photo"]["id"]
    keep(_add(client, order, 1, token="once"))
    keep(_add(client, order, data=b"not a picture"))
    keep(_add(client, order, key="없는 도면"))
    keep(client.post(URL, data={"order_id": str(order.id), "drawing_key": order.keys[0]}))
    for asked in ({"order_id": "글자"}, {"order_id": 999999, "drawing_key": "K"}, {"order_id": order.id}, {"order_id": order.id, "drawing_key": "없음"}):
        keep(client.get(URL, query_string=asked))
    second = keep(_add(client, order, 1, name="둘째.png"))["photo"]["id"]
    keep(client.delete(f"{URL}/{first}"))
    keep(client.delete(f"{URL}/{first}"))
    keep(_add(client, order, 1, token="once"))
    _made(order)
    for key in order.keys:
        keep(_list(client, order, key))
    keep(_add(client, order))
    for person in (people["inspect"], people["admin"]):
        _login(client, person)
        keep(client.delete(f"{URL}/{second}"))
    return _hide_numbers([seen, _rows_left(order), sorted(fake.objects), fake.deleted], order)


def test_new_photo_code_answers_and_stores_the_same(client, monkeypatch):
    """로그인하지 않은 사람 · 재단 담당 · 검수 담당 · 관리자가 보낸 요청의 답, 남은 줄, 저장소에 남은 파일이 같다."""
    people = {"cut": _person("김재단", part="cut"), "inspect": _person("이검수", part="inspect"), "admin": _person("관리", role="ADMIN", team=None)}

    def ask():
        fake = FakeStorage()
        for code in (old_writer, new_writer):
            monkeypatch.setattr(code, "get_storage", lambda: fake)
        return _photo_story(client, fake, people)

    old, new = old_and_new(client, monkeypatch, ask)
    assert new == old
    assert {step[0] for step in old[0]} == {200, 400, 401, 403, 404, 409}
    assert [len(rows) for rows in old[1]] == [3, 5, 5, 2] and len(old[2]) == 3


def test_new_photo_code_throws_away_the_file_when_the_sheet_was_finished_meanwhile(client, monkeypatch):
    """파일을 올리는 사이에 제작이 끝나면, 옛 코드와 새 코드 모두 거절하고 올린 파일을 지운다."""
    _login(client, _person("이검수", part="inspect"))

    def ask():
        fake, order, asked = FakeStorage(), _inspecting(), []

        def made(*_args):
            asked.append(1)
            return len(asked) > 1

        for code in (old_writer, new_writer):
            monkeypatch.setattr(code, "get_storage", lambda: fake)
        for code in (old_ip, new_ip):
            monkeypatch.setattr(code, "sheet_made", made)
        resp = _add(client, order)
        return _hide_numbers([resp.status_code, resp.get_json(), _rows_left(order), len(fake.objects), fake.deleted], order)

    old, new = old_and_new(client, monkeypatch, ask)
    assert new == old
    assert old[0] == 409 and old[3] == 0 and len(old[4]) == 1
