"""공유 화면 · 내려받기 · 직원 주소: 나눈 함수에 옛 함수와 같은 요청을 보내 답과 남는 기록이 같은지 견준다."""

from __future__ import annotations

import datetime
import io
import itertools
import json
import re
import zipfile
from types import SimpleNamespace

import pytest
from PIL import Image

import foms.api.share as old_share
import foms.areas.share.queries.token as new_query
import foms.areas.share.routes.customer as new_customer
import foms.areas.share.routes.staff as new_staff
import foms.areas.share.service.customer_target as new_target
import foms.areas.share.service.sheet as new_sheet
import foms.areas.share.service.snapshot as new_snapshot
import foms.areas.share.service.token as new_token
import foms.areas.share.service.zip as new_zip
import foms.services.order_share as old_token
from db import db_session
from foms.areas.share.service.drawing_files import collect_drawing_files
from foms.platform import area_switch
from foms.services import audit_writer, estimate_service
from foms.services.orders import estimate_defaults
from models import (
    AccessLog,
    Order,
    OrderAttachment,
    OrderShareSnapshot,
    OrderShareToken,
    PartnerOrg,
    SecurityLog,
    User,
)
from tests.support.rate_limit_test_env import reset_limiter

_numbers = itertools.count(1)
_KINDS = ("drawing", "estimate", "bundle")
_PATHS = ("", "/drawings.zip", "/drawings-sheet.png", "/drawings-sheet.png?download=1")
_ENDPOINTS = {**new_customer.NEW_VIEWS, **new_staff.NEW_VIEWS}
_KAKAO = "Mozilla/5.0 (iPhone) KAKAOTALK 10.8.0"


def _png(width=40, height=30, color=(200, 10, 10), mode="RGB"):
    out = io.BytesIO()
    Image.new(mode, (width, height), color).save(out, format="PNG")
    return out.getvalue()


class _Bucket:
    """버킷 흉내. 무엇을 물었는지 차례대로 적는다."""

    def __init__(self, *, kind="r2", blobs=None, no_open=(), no_save=()):
        self.storage_type = kind
        self.blobs = blobs or {}
        self.no_open, self.no_save = no_open, no_save
        self.asked = []

    def get_download_url(self, key, expires_in=3600, response_content_disposition=None):
        self.asked.append(("주소", key, expires_in, response_content_disposition))
        name = key.rsplit("/", 1)[-1]
        blocked = self.no_save if response_content_disposition else self.no_open
        return None if name in blocked else f"https://bucket.test/{key}?exp={expires_in}&d={bool(response_content_disposition)}"

    def read_file_bytes(self, key):
        self.asked.append(("읽기", key, db_session().in_transaction()))
        return self.blobs.get(key.rsplit("/", 1)[-1], _png())


def _save(row):
    db_session.add(row)
    db_session.commit()
    return row


def _order(files=("a.png", "b.jpg", "c.pdf"), **more):
    sd = {"customer": {"name": "김철수", "phone": "010-0000-0000"},
          "items": [{"product_name": "붙박이장", "price": 100000, "quantity": 1, "secret": "안"}]}
    sd.update(more.pop("sd", {}))
    order = _save(Order(**{"received_date": "2026-12-16", "customer_name": "김/철수", "phone": "010-0000-0000",
                           "address": "서울", "product": "붙박이장", "status": "RECEIVED", "is_erp_order": True,
                           "structured_data": sd, **more}))
    for name in files:
        _save(OrderAttachment(order_id=order.id, filename=f"도면 {name}", file_type="image", file_size=1,
                              category="drawing", storage_key=f"orders/{order.id}/drawing/{name}"))
    return order.id


def _share(order_id, kind, state="alive"):
    snapshot = old_token.build_estimate_snapshot(db_session.get(Order, order_id)) if kind != "drawing" else None
    row, token = old_token.create_share_token(db_session, order_id, kind, snapshot=snapshot)
    if state == "revoked":
        old_token.revoke_token(row)
    elif state == "expired":
        row.expires_at = old_token.now_utc_naive() - datetime.timedelta(seconds=1)
    elif state == "deleted":
        db_session.get(Order, order_id).status = "DELETED"
        db_session.get(Order, order_id).deleted_at = "2026-12-16 10:00:00"
    db_session.commit()
    return row.id, token


def _person(role="STAFF", company=None):
    return _save(User(username=f"share-new-{next(_numbers)}", password="x", role=role, name="홍길동", is_active=True,
                      team=None if role == "PARTNER" else "CS", partner_org_id=company)).id


@pytest.fixture(autouse=True)
def _fresh(app):
    reset_limiter(app)
    audit_writer.reset_dedupe_cache()
    with app.app_context():
        yield
    reset_limiter(app)
    audit_writer.reset_dedupe_cache()


def _rows(model, *names):
    return [tuple(getattr(row, name) for name in names) for row in db_session.query(model).order_by(model.id)]


def _left():
    """남은 것: 연 횟수 · 회수 · 계약서 기록 · 파일 기록 · 직원 기록. 때마다 다른 시각은 있는지만 본다."""
    db_session.expire_all()
    return {
        "links": [(kind, order, views, bool(last), bool(revoked), snap) for kind, order, views, last, revoked, snap in
                  _rows(OrderShareToken, "kind", "order_id", "view_count", "last_viewed_at", "revoked_at", "snapshot")],
        "seen": _rows(OrderShareSnapshot, "share_token_id", "kind", "source", "content_hash", "snapshot", "view_count"),
        "files": _rows(AccessLog, "action", "user_id", "ip_address", "user_agent", "additional_data"),
        "staff": _rows(SecurityLog, "action", "user_id", "message", "target_type", "target_id"),
    }


def _ask(app, monkeypatch, new, method, path, *, storage=None, who=None, agent="FOMS-share-test", **body):
    """옛 함수나 새 함수로 한 번 묻고, 답과 남은 것을 받은 뒤 남은 것을 되돌린다."""
    module = new_customer if new else old_share
    storage = storage or _Bucket()
    storage.asked = []
    monkeypatch.setattr(module, "get_storage", lambda: storage)
    reset_limiter(app)
    audit_writer.reset_dedupe_cache()
    kept = _rows(OrderShareToken, "id", "view_count", "last_viewed_at", "revoked_at")
    with monkeypatch.context() as swap:
        for endpoint, view in _ENDPOINTS.items():
            swap.setitem(app.view_functions, endpoint, view if new else getattr(old_share, view.__name__))
        client = app.test_client()
        if who:
            with client.session_transaction() as session:
                session["user_id"] = who
        response = client.open(path, method=method, headers={"User-Agent": agent}, **body)
        data = response.get_data()
    left = _left()
    headers = {k: v for k, v in response.headers if k not in ("Date", "Set-Cookie", "X-Request-ID", "Server-Timing",
                                                             "X-FOMS-REQ-DIAG")}
    ids = {row[0] for row in kept}
    for model in (OrderShareSnapshot, AccessLog, SecurityLog):
        db_session.query(model).delete()
    db_session.query(OrderShareToken).filter(OrderShareToken.id.notin_(ids)).delete()
    for number, views, last, revoked in kept:
        row = db_session.get(OrderShareToken, number)
        row.view_count, row.last_viewed_at, row.revoked_at = views, last, revoked
    db_session.commit()
    return SimpleNamespace(status=response.status_code, headers=headers, data=data, left=left, asked=list(storage.asked))


#: 옛 화면이 싣던 파일과 새 화면이 싣는 파일. 이름만 다르고 자리는 같아야 한다.
SAME_ASSETS = {
    b"css/orders/foms-share-view.css": b"dist/share-page.css",
    b"css/orders/foms-share-contract.css": b"dist/share-contract.css",
    b"js/orders/share-view.js": b"dist/share-drawing.js",
    b"js/orders/share-contract.js": b"dist/share-contract.js",
}


def _plain(data):
    """부를 때마다 달라지는 글자(nonce · 방금 회수한 시각)와 파일 이름을 같게 맞춘다."""
    if b"<html" in data[:300]:
        for old, new in SAME_ASSETS.items():
            data = data.replace(old, new)
        data = re.sub(rb'(/static/dist/share-[a-z]+)[^"?]*(\.css|\.js)(\?[^"]*)?"', rb'\1\2"', data)
        data = re.sub(rb"[ \t]+\n", b"\n", data)
    data = re.sub(rb'"revoked_at":\s*"[^"]+"', b"revoked", data)
    return re.sub(rb'nonce="[^"]*"|nonce-[\w+/=-]+', b"nonce", data)


def _both(app, monkeypatch, method, path, **given):
    old = _ask(app, monkeypatch, False, method, path, **given)
    new = _ask(app, monkeypatch, True, method, path, **given)
    drop = {"Content-Security-Policy", "Content-Security-Policy-Report-Only"}
    if b"<html" in old.data[:300]:
        drop.add("Content-Length")  # 싣는 파일 이름의 길이가 달라서. 본문은 아래에서 견준다.
    assert new.status == old.status, path
    assert {k: v for k, v in new.headers.items() if k not in drop} == {k: v for k, v in old.headers.items() if k not in drop}
    if old.data[:2] == b"PK":
        assert _unzip(new.data) == _unzip(old.data)
    else:
        assert _plain(new.data) == _plain(old.data), path
    assert new.left == old.left, path
    assert new.asked == old.asked, path
    return new


def _unzip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return [(info.filename, info.compress_type, archive.read(info)) for info in archive.infolist()]


@pytest.mark.parametrize("kind", _KINDS)
@pytest.mark.parametrize("state", ["alive", "revoked", "expired", "deleted", "unknown"])
def test_every_link_state_and_kind_gets_the_same_answer(app, monkeypatch, kind, state):
    _, token = _share(_order(), kind, state)
    if state == "unknown":
        token = "no-such-link"
    for path in _PATHS:
        got = _both(app, monkeypatch, "GET", f"/s/{token}{path}", agent=_KAKAO)
        expected = {"alive": 404 if path and kind == "estimate" else 200, "revoked": 410, "expired": 410,
                    "deleted": 404, "unknown": 404}[state]
        assert got.status == expected, path
        assert got.headers["X-Robots-Tag"] == "noindex, nofollow"
        assert got.headers["Referrer-Policy"] == "no-referrer"
        actions = [row[0] for row in got.left["files"]]
        assert actions == ([] if expected != 200 else ["FILE_DOWNLOAD" if path else "FILE_VIEW"])
        assert token not in str(got.left["files"])


def test_link_ends_at_the_exact_moment(app, monkeypatch):
    number, token = _share(_order(), "drawing")
    end = db_session.get(OrderShareToken, number).expires_at
    for shift, status in ((-1, 200), (0, 410), (1, 410)):
        now = end + datetime.timedelta(seconds=shift)
        monkeypatch.setattr(old_token, "now_utc_naive", lambda now=now: now)
        monkeypatch.setattr(new_query, "now_utc_naive", lambda now=now: now)
        assert _both(app, monkeypatch, "GET", f"/s/{token}").status == status, shift


@pytest.mark.parametrize("kind", ["drawing", "bundle"])
def test_addresses_live_five_minutes_and_view_is_counted_once(app, monkeypatch, kind):
    _, token = _share(_order(), kind)
    got = _both(app, monkeypatch, "GET", f"/s/{token}")
    assert {ask[2] for ask in got.asked} == {300}
    assert [ask[3] is None for ask in got.asked] == [True, False] * 3
    assert got.left["links"][0][2:4] == (1, True)
    assert len(got.left["seen"]) == (1 if kind == "bundle" else 0)


@pytest.mark.parametrize("storage", [
    {"kind": "local"}, {"kind": "s3"}, {"no_open": ("a.png", "b.jpg", "c.pdf")}, {"no_open": ("a.png",)},
    {"no_save": ("a.png",)}, {"no_open": ("a.png", "b.jpg")}, {"blobs": {"b.jpg": None}},
    {"blobs": {"a.png": None, "b.jpg": None, "c.pdf": None}}, {"blobs": {"a.png": b"broken"}},
    {"blobs": {"a.png": _png(1800, 900), "b.jpg": _png(60, 60, (0, 0, 0, 0), "RGBA")}},
], ids=str)
@pytest.mark.parametrize("kind", ["drawing", "bundle"])
def test_storage_trouble_gets_the_same_answer(app, monkeypatch, storage, kind):
    _, token = _share(_order(), kind)
    for path in _PATHS:
        got = _both(app, monkeypatch, "GET", f"/s/{token}{path}", storage=_Bucket(**storage))
        assert got.status == (503 if storage.get("kind") == "local" else got.status)
        if got.status == 503:
            assert got.left["files"] == []
            assert got.left["links"][0][2] == 0


@pytest.mark.parametrize("files", [(), ("c.pdf",), ("a.png",), ("a.png", "a.png")])
@pytest.mark.parametrize("path", _PATHS)
def test_number_and_kind_of_files(app, monkeypatch, files, path):
    _, token = _share(_order(files), "drawing")
    got = _both(app, monkeypatch, "GET", f"/s/{token}{path}")
    images = [name for name in files if name.endswith(".png")]
    assert got.status == (200 if not path or (images if "sheet" in path else files) else 404)


@pytest.mark.parametrize("path", _PATHS[1:])
def test_too_big_is_refused(app, monkeypatch, path):
    _, token = _share(_order(("a.png", "b.png")), "drawing")
    size = len(_png())
    for limit, status in ((size * 2, 200), (size * 2 - 1, 503)):
        monkeypatch.setattr(old_share, "_ZIP_MAX_TOTAL_BYTES", limit)
        monkeypatch.setattr(new_zip, "ZIP_MAX_TOTAL_BYTES", limit)
        monkeypatch.setattr(new_sheet, "ZIP_MAX_TOTAL_BYTES", limit)
        assert _both(app, monkeypatch, "GET", f"/s/{token}{path}").status == status


@pytest.mark.parametrize("pixels", [16_000_000, 1500, 1])
def test_long_sheet_is_shrunk_or_refused(app, monkeypatch, pixels):
    _, token = _share(_order(("a.png", "b.png")), "drawing")
    monkeypatch.setattr(old_share, "_SHEET_MAX_PIXELS", pixels)
    monkeypatch.setattr(new_sheet, "_SHEET_MAX_PIXELS", pixels)
    assert _both(app, monkeypatch, "GET", f"/s/{token}/drawings-sheet.png").status == (503 if pixels == 1 else 200)


def test_old_and_new_sheets_stand_in_one_line(app, monkeypatch):
    assert new_sheet._SHEET_GATE is old_share._SHEET_GATE
    monkeypatch.setattr(old_share, "_SHEET_WAIT_SECONDS", 0.01)
    monkeypatch.setattr(new_sheet, "_SHEET_WAIT_SECONDS", 0.01)
    _, token = _share(_order(), "drawing")
    with old_share._SHEET_GATE:
        got = _both(app, monkeypatch, "GET", f"/s/{token}/drawings-sheet.png")
    assert (got.status, got.asked) == (503, [])
    assert _both(app, monkeypatch, "GET", f"/s/{token}/drawings-sheet.png").status == 200


def test_files_are_read_after_the_database_is_let_go(app, monkeypatch):
    _, token = _share(_order(), "drawing")
    for path in _PATHS[1:]:
        asked = _both(app, monkeypatch, "GET", f"/s/{token}{path}").asked
        assert asked and not any(ask[2] for ask in asked)


@pytest.mark.parametrize("kind", ["estimate", "bundle"])
@pytest.mark.parametrize("stored", [True, False])
@pytest.mark.parametrize("trouble", ["too_large", "empty", "history"])
def test_estimate_trouble(app, monkeypatch, kind, stored, trouble):
    """다시 만들지 못하면 담아 둔 계약서를, 그것도 없으면 503 을 준다. 기록에 실패해도 화면은 보인다."""
    number, token = _share(_order(), kind)
    if not stored:
        db_session.get(OrderShareToken, number).snapshot = None
        db_session.commit()

    def broken(error):
        def run(*_args, **_more):
            raise error
        return run

    if trouble == "history":
        monkeypatch.setattr(old_share.share_history, "record_snapshot_view", broken(RuntimeError("기록 실패")))
        monkeypatch.setattr(new_target, "record_snapshot_view", broken(RuntimeError("기록 실패")))
    elif trouble == "empty":
        monkeypatch.setattr(old_token, "build_estimate_snapshot", lambda _order: {})
        monkeypatch.setattr(new_target, "build_estimate_snapshot", lambda _order: {})
    else:
        monkeypatch.setattr(old_token, "build_estimate_snapshot", broken(old_token.SnapshotTooLargeError("큼")))
        monkeypatch.setattr(new_target, "build_estimate_snapshot", broken(new_target.SnapshotTooLargeError("큼")))
    got = _both(app, monkeypatch, "GET", f"/s/{token}")
    assert got.status == (200 if stored or trouble == "history" else 503)
    assert [row[2] for row in got.left["seen"]] == (["stored"] if stored and trouble != "history" else [])


@pytest.mark.parametrize("kind", ["estimate", "bundle"])
@pytest.mark.parametrize("stored", [{}, ["글"], "글"])
def test_a_broken_kept_copy_is_not_shown(app, monkeypatch, kind, stored):
    number, token = _share(_order(), kind)
    db_session.get(OrderShareToken, number).snapshot = stored
    db_session.commit()
    for module in (old_token, new_target):
        monkeypatch.setattr(module, "build_estimate_snapshot", lambda _order: {})
    assert _both(app, monkeypatch, "GET", f"/s/{token}").status == 503


def test_a_drawing_link_never_builds_a_contract(app, monkeypatch):
    built = []
    for module in (old_token, new_target):
        monkeypatch.setattr(module, "build_estimate_snapshot", lambda _order: built.append(1) or {"가": 1})
    _, token = _share(_order(), "drawing")
    assert _both(app, monkeypatch, "GET", f"/s/{token}").status == 200
    assert built == []


@pytest.mark.parametrize("kind", ["drawing", "bundle"])
@pytest.mark.parametrize(("switch", "sent", "shown"), [("1", 2, True), ("1", 1, False), ("0", 2, False)])
def test_title_carries_the_round_from_the_second_drawing_on(app, monkeypatch, kind, switch, sent, shown):
    monkeypatch.setenv("FOMS_SHARE_ROUND_DOC_LABEL", switch)
    steps = ("TRANSFER", "REQUEST_REVISION", "TRANSFER")[:sent * 2 - 1]
    history = [{"action": step, "at": f"2026-12-1{day} 01:00:00"} for day, step in enumerate(steps)]
    _, token = _share(_order(sd={"drawing_transfer_history": history}), kind)
    page = _both(app, monkeypatch, "GET", f"/s/{token}").data.decode()
    assert ("2차" in page) == shown


def test_the_temporary_file_is_closed_when_the_customer_hangs_up():
    spool = io.BytesIO(b"x" * (new_customer._ZIP_CHUNK_BYTES + 1))
    stream = new_customer._stream_and_close(spool)
    assert next(stream) == b"x" * new_customer._ZIP_CHUNK_BYTES
    stream.close()
    assert spool.closed


def test_only_chosen_columns_go_into_the_copy():
    """다른 브랜드의 계좌와 회사 안에서만 쓰는 칸은 고객에게 가는 사본에 담지 않는다."""
    for factory2 in (False, True):
        for sd in ({}, {"items": []}, {"items": [None, {"product_name": "장", "price": "3", "note": "안"}]},
                   {"payments": {"discount": 1000, "deposit": 5000}, "free_input_lines": [{"label": None, "amount": 3}, "x"]}):
            order = db_session.get(Order, _order((), sd={**sd, "factory2": factory2}))
            old, new = old_token.build_estimate_snapshot(order), new_snapshot.build_estimate_snapshot(order)
            assert new == old
            assert list(new) == list(old)
            assert {key for item in new["items"] for key in item} <= set(old_token._SNAPSHOT_ITEM_KEYS)


def test_copy_values_and_size_limit(monkeypatch):
    """값이 비었거나 모양이 다른 줄이 섞여도 옛 함수와 같고, 크기 한도에서 똑같이 막는다."""
    data = {"customer_name": None, "customer_phone": "010-0000-0000", "construction_date": None, "manager_name": "이영희",
            "items": [{"product_name": "장", "secret": 1}, "x", None], "items_subtotal": "12", "shipping_price": None,
            "free_input_lines": [{"label": None, "amount": None}, {"label": 7, "amount": "3"}, 5], "deposit_amount": 9,
            "discount_amount": 4, "balance_amount": 5, "free_input_amount": 6, "factory2": 1}
    pay = {"notice": None, "secret": "안", "accounts": [{"bank": "은행", "memo": "안"}, None]}
    # 옛 함수는 부를 때마다 이 두 모듈에서 찾고, 새 함수는 이름으로 받아 둔다.
    for data_from, texts_from in ((estimate_service, estimate_defaults), (new_snapshot, new_snapshot)):
        monkeypatch.setattr(data_from, "extract_estimate_data_from_order", lambda _order: data)
        monkeypatch.setattr(texts_from, "resolve_estimate_company_info", lambda f2: {"name": f"회사{f2}", "secret": "안"})
        monkeypatch.setattr(texts_from, "resolve_estimate_payment_info", lambda _f2: pay)
    old, new = old_token.build_estimate_snapshot(None), new_snapshot.build_estimate_snapshot(None)
    assert new == old
    assert "안" not in str(new)
    size = len(json.dumps(old, ensure_ascii=False).encode())
    for module, error in ((old_token, old_token.SnapshotTooLargeError), (new_snapshot, new_snapshot.SnapshotTooLargeError)):
        monkeypatch.setattr(module, "SNAPSHOT_MAX_BYTES", size)
        assert module.build_estimate_snapshot(None) == old
        monkeypatch.setattr(module, "SNAPSHOT_MAX_BYTES", size - 1)
        with pytest.raises(error, match=re.escape(old_token.SNAPSHOT_TOO_LARGE_MSG)):
            module.build_estimate_snapshot(None)


@pytest.mark.parametrize("value", [None, "", " ", "7", " 7 ", "0", "-3", "x", "1.5", "３"])
def test_how_many_days_a_link_lives(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("FOMS_SHARE_TOKEN_DAYS", raising=False)
    else:
        monkeypatch.setenv("FOMS_SHARE_TOKEN_DAYS", value)
    assert new_token.token_days() == old_token.token_days()


@pytest.mark.parametrize("extra", ["changed", "replaced", "partner"])
def test_which_drawings_are_collected(extra):
    number = _order()
    base = f"orders/{number}"
    current = [{"key": f"{base}/drawing/a.png", "filename": "겹침.png"}, {"key": f"{base}/drawing_wizard/w.png"},
               {"key": f"{base}/attachments/m.png"}, {"key": "orders/999/drawing/x.png"}, {"key": " "}, None,
               {"key": f"{base}/drawing/../../x"}]
    order = db_session.get(Order, number)
    order.structured_data = {"drawing_current_files": current, "drawing_transfer_history": [
        {"replaced_keys": [f"{base}/drawing/b.jpg"], "files": [{"key": f"{base}/drawing/b.jpg"}]}] if extra == "replaced" else []}
    _save(OrderAttachment(order_id=number, filename="", file_type="image", file_size=1, category="drawing",
                          storage_key=f"{base}/partner_original/p.png" if extra == "partner" else f"{base}/drawing/z.png"))
    old, new = old_share._collect_drawing_files(order), collect_drawing_files(order)
    assert new == old
    assert not any("999" in entry["key"] or "m.png" in entry["key"] for entry in new)


@pytest.fixture
def staff():
    mine = _save(PartnerOrg(name=f"협력사 {next(_numbers)}")).id
    number = _order()
    freelancer = _person("FREELANCER")
    return SimpleNamespace(order=number, partner_order=_order(partner_org_id=mine), freelancer=freelancer,
                           people=[None, _person(), _person("ADMIN"), _person("MANAGER"), _person("VIEWER"),
                                   _person("PARTNER", mine), freelancer])


def test_create_link_for_every_person(app, monkeypatch, staff):
    # 링크 열쇠는 부를 때마다 달라서 하나로 묶고, 끝나는 때도 시각을 묶어 견준다.
    now = old_token.now_utc_naive()
    for module in (old_token, new_token):
        monkeypatch.setattr(module, "now_utc_naive", lambda: now)
        monkeypatch.setattr(module.secrets, "token_urlsafe", lambda *_a: "same-token-for-both")
    seen = set()
    for who, order, body in itertools.product(
            staff.people, (staff.order, staff.partner_order, 999999),
            ({"kind": "drawing"}, {"kind": "estimate"}, {"kind": "bundle"}, {}, {"kind": "x"})):
        old = _ask(app, monkeypatch, False, "POST", f"/api/share/create/{order}", who=who, json=body)
        new = _ask(app, monkeypatch, True, "POST", f"/api/share/create/{order}", who=who, json=body)
        mask = re.compile(rb'"share_id":\s*\d+')
        assert (new.status, mask.sub(b"", new.data)) == (old.status, mask.sub(b"", old.data)), (who, order, body)
        assert new.left == old.left
        seen.add(new.status)
        if new.status == 200:
            assert (b'"sms_text":""' in new.data.replace(b" ", b"")) is (order == staff.partner_order)
            assert "same-token" not in str(new.left["staff"])
            assert new.left["links"][-1][5] is None or body["kind"] != "drawing"
    assert {200, 400, 404} <= seen


@pytest.mark.parametrize("sent, status", [
    ({}, 200), ({"data": "{깨진 글", "content_type": "application/json"}, 200), ({"data": "kind=estimate"}, 200),
    ({"json": None}, 200), ({"json": []}, 200),
])
def test_create_link_without_a_usable_body_makes_a_drawing_link(app, monkeypatch, staff, sent, status):
    answers = [_ask(app, monkeypatch, new, "POST", f"/api/share/create/{staff.order}", who=staff.people[2], **sent)
               for new in (False, True)]
    assert [answer.status for answer in answers] == [status] * 2
    assert all(b'"kind":"drawing"' in answer.data.replace(b" ", b"") for answer in answers)


def test_trashed_order_gets_no_link(app, monkeypatch, staff):
    trashed = _order(status="DELETED", deleted_at="2026-12-16 10:00:00")
    answer = _both(app, monkeypatch, "POST", f"/api/share/create/{trashed}", who=staff.people[2], json={})
    assert (answer.status, b"order_not_found" in answer.data) == (404, True)


def test_contract_too_large_to_keep_gets_no_link(app, monkeypatch, staff):
    large = _order(files=(), sd={"items": [{"product_name": "가" * 400_000, "price": 1, "quantity": 1}]})
    answer = _both(app, monkeypatch, "POST", f"/api/share/create/{large}", who=staff.people[2], json={"kind": "estimate"})
    assert (answer.status, answer.left["links"]) == (400, [])


def test_link_is_saved_before_it_is_written_down(app, monkeypatch, staff):
    kept = []

    def look(*_args, **_more):
        db_session.rollback()
        kept.append(db_session.query(OrderShareToken).filter_by(order_id=staff.order).count())

    for module in (old_share, new_staff):
        monkeypatch.setattr(module, "log_access", look)
    for new in (False, True):
        _ask(app, monkeypatch, new, "POST", f"/api/share/create/{staff.order}", who=staff.people[2], json={})
    assert kept == [1, 1]


def test_list_shows_the_latest_twenty_of_that_order_only(app, monkeypatch, staff):
    mine = [_share(staff.order, "drawing", "alive")[0] for _ in range(22)]
    _share(staff.partner_order, "drawing", "alive")
    answer = _both(app, monkeypatch, "GET", f"/api/share/list/{staff.order}", who=staff.people[2])
    assert [item["share_id"] for item in json.loads(answer.data)["data"]["items"]] == mine[:1:-1]


def test_list_history_and_revoke_for_every_person(app, monkeypatch, staff):
    share_ids = [_share(staff.order, kind, state)[0] for kind in _KINDS for state in ("alive", "revoked", "expired")]
    snapshot = old_token.build_estimate_snapshot(db_session.get(Order, staff.order))
    for who in staff.people:
        got = _both(app, monkeypatch, "GET", f"/api/share/list/{staff.order}", who=who)
        for number in (*share_ids, 999999):
            _both(app, monkeypatch, "GET", f"/api/share/history/{number}", who=who)
            _both(app, monkeypatch, "POST", f"/api/share/revoke/{number}", who=who)
        for source, content in (("live", snapshot), ("stored", {}), ("live", None)):
            pages = []
            for new in (False, True):
                row = _save(OrderShareSnapshot(share_token_id=share_ids[3], order_id=staff.order, kind="estimate",
                                               source=source, content_hash="h", snapshot=content or {},
                                               first_viewed_at=datetime.datetime(2026, 12, 16), view_count=2,
                                               last_viewed_at=datetime.datetime(2026, 12, 17)))
                answer = _ask(app, monkeypatch, new, "GET", f"/api/share/history/{row.id}/page", who=who)
                pages.append((answer.status, _plain(answer.data), [log[:4] for log in answer.left["staff"]]))
            assert pages[0] == pages[1], who
    assert got.status in (200, 302, 403)


def test_sheet_limit_covers_the_new_code(app, client, monkeypatch):
    """합본 사진을 연달아 달라고 하면 새 코드로 켠 뒤에도 옛 코드와 같은 횟수에서 막는다."""
    _, token = _share(_order(), "drawing")
    counted = {}
    for new in (False, True):
        reset_limiter(app)
        monkeypatch.setattr(area_switch, "uses_new", lambda area, new=new: new and area == "share")
        made = []
        for module, name in ((old_share, "_build_sheet_png"), (new_customer, "build_sheet_png")):
            monkeypatch.setattr(module, "get_storage", _Bucket)
            monkeypatch.setattr(module, name, lambda *_a, module=module: (made.append(module), (b"PNG", None))[1])
        statuses = [client.get(f"/s/{token}/drawings-sheet.png").status_code for _ in range(12)]
        assert set(made) == {new_customer if new else old_share}
        counted[new] = statuses
    assert counted[True] == counted[False] == [200] * 10 + [429] * 2
