"""파일 열기 · 작은 그림 · 내려받기: 손으로 나눈 함수에 옛 함수와 같은 자료를 넣어 답이 같은지 견준다."""

from __future__ import annotations

import itertools
import re
import time
from datetime import datetime
from types import SimpleNamespace

import pytest
from flask import g, session

import foms.api.files.image_handoff as old_handoff_routes
import foms.api.files.routes as old_routes
import foms.areas.files.routes.handoff as new_handoff_routes
import foms.areas.files.routes.open as new_routes
import foms.areas.files.service.access as new_access
import foms.areas.files.service.handoff as new_handoff
import foms.areas.files.service.list_thumb_schedule as new_list
import foms.areas.files.service.part_thumb_schedule as new_part
import foms.services.files.list_thumb_schedule as old_list
import foms.services.files.part_thumb_schedule as old_part
import foms.services.image_handoff as old_handoff
import foms.services.jobs.queue as queue_mod
from db import db_session
from foms.services import audit_writer
from models import Order, OrderAttachment, PartnerOrg, ProductionInspectPhoto, User

_numbers = itertools.count(1)
_AGENT = "FOMS-files-test"
_JPEG = b"\xff\xd8small"
_VIEWS = ("view", "thumb", "download")


class _Bucket:
    """저장소 흉내. 무엇을 물었는지 차례대로 적는다."""

    def __init__(self, small=(), *, kind="r2", has_link=True):
        self.storage_type = kind
        self.small = dict(small)
        self.has_link = has_link
        self.asked = []

    def object_exists(self, key):
        self.asked.append(("있나", key))
        return key in self.small

    def read_file_bytes(self, key):
        self.asked.append(("읽기", key))
        return self.small.get(key)

    def get_download_url(self, key, **options):
        self.asked.append(("주소", key, options))
        return f"https://bucket.test/{key}?sig=1" if self.has_link else None


class _Folder:
    storage_type = "local"

    def __init__(self, folder):
        self.upload_folder = str(folder)
        self.asked = []


def _save(row):
    db_session.add(row)
    db_session.commit()
    return row


def _person(role="STAFF", team="CS", company=None):
    n = next(_numbers)
    return _save(User(username=f"files-new-{n}", password="x", role=role, team=team, name="홍길동", is_active=True,
                      partner_org_id=company)).id


def _order(company=None):
    return _save(Order(received_date="2026-12-16", customer_name="김철수", phone="010-0000-0000",
                       address="서울", product="붙박이장", status="RECEIVED", partner_org_id=company)).id


def _attachment(order_id, key, thumbnail_key=None, deleted=False):
    _save(OrderAttachment(order_id=order_id, filename=key.rsplit("/", 1)[-1], file_type="image", file_size=10,
                          storage_key=key, thumbnail_key=thumbnail_key,
                          deleted_at=datetime(2026, 12, 16) if deleted else None))


@pytest.fixture
def scene(app):
    """권한이 갈리는 사람들과, 열쇠 꼴이 저마다 다른 파일들."""
    with app.app_context():
        mine = _save(PartnerOrg(name=f"협력사 {next(_numbers)}")).id
        other = _save(PartnerOrg(name=f"협력사 {next(_numbers)}")).id
        order, partner_order = _order(), _order(mine)
        owner = _person()
        base = f"orders/{order}"
        _attachment(order, f"{base}/attachments/gone.png", f"{base}/attachments/thumb_gone.png", deleted=True)
        _attachment(order, f"{base}/attachments/kept.png", f"{base}/attachments/thumb_kept.png")
        _attachment(order, "old/kept.png", "old/thumb_kept.png")
        _attachment(order, "old/gone.png", deleted=True)
        for name, deleted_at in (("gone.png", datetime(2026, 12, 16)), ("live.png", None)):
            _save(ProductionInspectPhoto(order_id=order, drawing_ident=name, drawing_key="d", factory=1,
                                         storage_key=f"{base}/production/{name}", filename=name, file_size=1,
                                         deleted_at=deleted_at))
        keys = [
            f"{base}/a.png", f"{base}/a.pdf", f"{base}/a.txt", f'{base}/따옴"표.png', f"{base}/", f"{base}/./a.png",
            f"{base}/attachments/gone.png", f"{base}/attachments/thumb_gone.png",
            f"{base}/attachments/kept.png", f"{base}/attachments/thumb_kept.png", f"{base}/production/live.png",
            f"{base}/production/gone.png", f"{base}/production/sthumb320_gone.png.jpg",
            f"{base}/production/sthumb640_gone.png.jpg", f"{base}/production/kept.png",
            f"{base}//a.png", f"orders/{partner_order}/a.png", "orders/999999/a.png", "orders/no/a.png", "orders",
            f"order-drafts/{owner}/a.png", "order-drafts/999999/a.png",
            "old/kept.png", "old/thumb_kept.png", "old/gone.png", "old/none.png",
            f"old/{order}/a.png", f"old/{partner_order}/a.png", base, f" {base}/a.png ",
            "/etc/a.png", f"{base}/../a.png", "../a.png", "a..png", " ", "",
        ]
        people = [None, owner, _person(), _person("ADMIN"), _person("MANAGER"), _person("VIEWER"),
                  _person("PARTNER", None, mine), _person("PARTNER", None, other), _person("FREELANCER"), _person(team="PRODUCTION")]
        yield SimpleNamespace(order=order, base=base, owner=owner, admin=people[3], keys=keys, people=people)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    audit_writer.reset_dedupe_cache()
    monkeypatch.setattr(old_list, "_enqueue_backoff_until", 0.0)
    monkeypatch.setattr(old_part, "_enqueue_backoff_until", 0.0)
    monkeypatch.setattr(new_list.PAUSE, "until", 0.0)
    monkeypatch.setattr(new_part.PAUSE, "until", 0.0)
    yield
    audit_writer.reset_dedupe_cache()


def _answer(app, monkeypatch, module, view, key, *, who, storage, query=None):
    """view 하나를 바로 불러 (답 번호, 머리글, 본문, 저장소에 물은 것, 남긴 기록, 맡긴 일)을 준다."""
    records, jobs = [], []
    monkeypatch.setattr(module, "get_storage", lambda: storage)
    monkeypatch.setattr(module, "schedule_list_thumb", lambda *a: jobs.append(a))
    monkeypatch.setattr(audit_writer, "record_file_access", lambda *a, **k: records.append((a, k)))
    storage.asked = []
    with app.test_request_context("/", query_string=query, headers={"User-Agent": _AGENT},
                                  environ_base={"REMOTE_ADDR": "203.0.113.9"}):
        g.current_user = db_session.get(User, who) if who else None
        if who:
            session["user_id"] = who
        response = app.make_response(getattr(module, view)(key))
        response.direct_passthrough = False
        headers = [(k, v) for k, v in response.headers if k != "Date"]
        return response.status_code, headers, response.get_data(), list(storage.asked), records, jobs


def _both(app, monkeypatch, view, key, **given):
    old = _answer(app, monkeypatch, old_routes, view, key, **given)
    new = _answer(app, monkeypatch, new_routes, view, key, **given)
    assert new == old, (view, key, given)
    return new


@pytest.mark.parametrize("view", _VIEWS)
def test_every_person_and_key_gets_the_same_answer(app, monkeypatch, scene, view):
    seen = set()
    for who, key in itertools.product(scene.people, scene.keys):
        seen.add(_both(app, monkeypatch, view, key, who=who, storage=_Bucket())[0])
    assert seen == {302, 400, 403, 404}


@pytest.mark.parametrize("view", _VIEWS)
@pytest.mark.parametrize("kind", ["r2", "s3"])
def test_missing_link_is_404_and_leaves_no_record(app, monkeypatch, scene, view, kind):
    storage = _Bucket(kind=kind, has_link=False)
    status, _, _, _, records, _ = _both(app, monkeypatch, view, f"{scene.base}/a.png", who=scene.admin, storage=storage)
    assert (status, records) == (404, [])


def test_a_key_without_a_file_name_is_refused(app, monkeypatch, scene):
    status, *_ = _both(app, monkeypatch, "download", f"{scene.base}/", who=scene.admin, storage=_Bucket())
    assert status == 403


def test_records_only_when_the_file_really_opens(app, monkeypatch, scene):
    kept = {}
    for view in _VIEWS:
        answer = _both(app, monkeypatch, view, f"{scene.base}/a.png", who=scene.admin, storage=_Bucket())
        kept[view] = [(args[0], more["order_id"], more["user_id"], more["ip"], more["user_agent"],
                       more["dedupe_window_seconds"]) for args, more in answer[4]]
    who = (scene.order, scene.admin, "203.0.113.9", _AGENT)
    assert kept == {
        "view": [("FILE_VIEW", *who, audit_writer.ACCESS_VIEW_DEDUPE_WINDOW_SECONDS)],
        "thumb": [],
        "download": [("FILE_DOWNLOAD", *who, None)],
    }


@pytest.mark.parametrize("query", [None, "w=320", "w=640", "w=0640", "w=", "w=100", "w= 640", "w=６４０"])
@pytest.mark.parametrize("saved", ["none", "both", "empty"])
def test_small_image_sizes(app, monkeypatch, scene, query, saved):
    small = {"none": {}, "both": {f"{scene.base}/sthumb{n}_a.png.jpg": _JPEG + bytes([n % 256]) for n in (320, 640)},
             "empty": {f"{scene.base}/sthumb{n}_a.png.jpg": b"" for n in (320, 640)}}[saved]
    given = {"who": scene.admin, "storage": _Bucket(small), "query": query}
    status, _, body, _, _, jobs = _both(app, monkeypatch, "thumb", f"{scene.base}/a.png", **given)
    if query not in (None, "w=320", "w=640"):
        assert status == 400
    elif saved == "both":
        assert (status, body[:7], jobs) == (200, _JPEG, [])
    else:
        assert (status, jobs) == (302, [(f"{scene.base}/a.png", 640 if query == "w=640" else 320)])


@pytest.mark.parametrize("view", _VIEWS)
@pytest.mark.parametrize("files", [(), ("a.png",), ("a.png", "sthumb320_a.png.jpg"), ("sthumb320_a.png.jpg",)])
def test_server_folder(app, monkeypatch, scene, tmp_path, view, files):
    folder = tmp_path / scene.base
    folder.mkdir(parents=True)
    for name in files:
        (folder / name).write_bytes(name.encode())
    given = {"who": scene.admin, "storage": _Folder(tmp_path)}
    status, _, body, _, records, jobs = _both(app, monkeypatch, view, f"{scene.base}/a.png", **given)
    small = view == "thumb" and "sthumb320_a.png.jpg" in files
    assert status == (200 if small or "a.png" in files else 404)
    assert (records, jobs) == ([], [])
    if status == 200:
        assert body == (b"sthumb320_a.png.jpg" if small else b"a.png")


@pytest.mark.parametrize("view", _VIEWS)
def test_broken_storage_is_500_with_the_same_log(app, monkeypatch, scene, view, caplog):
    storage = _Bucket()
    storage.get_download_url = lambda *a, **k: 1 / 0
    assert _both(app, monkeypatch, view, f"{scene.base}/a.png", who=scene.admin, storage=storage)[0] == 500
    old, new = [r for r in caplog.records if r.exc_info]
    assert (new.name, new.levelname, new.getMessage()) == (old.name, old.levelname, old.getMessage())


def test_access_rule_alone(app, scene):
    """주소를 거치지 않는 부름까지 권한 판단이 같다."""
    people = [db_session.get(User, who) if who else None for who in scene.people]
    people.append(SimpleNamespace(id=scene.admin, role="ADMIN", team="CS", is_active=False))
    people += [SimpleNamespace(id=scene.admin, role=role, team="CS", is_active=True) for role in (" admin ", "Manager")]
    people.append(SimpleNamespace(id="글자", role=None, team=None, is_active=True))
    for user, key in itertools.product(people, [*scene.keys, None]):
        with app.test_request_context("/"):
            g.current_user = user
            assert new_access.deny_file_access(user, key) == old_routes._deny_file_access(key), (user, key)


@pytest.mark.parametrize("key", ["orders/7/a.png", "orders/x/a.png", "order-drafts/7/a.png", "a", "", None])
@pytest.mark.parametrize("user", [None, SimpleNamespace(id=3), SimpleNamespace(id="글자")])
def test_access_record_values(app, monkeypatch, key, user):
    records = []
    monkeypatch.setattr(audit_writer, "record_file_access", lambda *a, **k: records.append((a, k)))
    with app.test_request_context("/", headers={"User-Agent": _AGENT}, environ_base={"REMOTE_ADDR": "203.0.113.9"}):
        g.current_user = user
        old_routes._record_file_access("FILE_VIEW", key, dedupe_window_seconds=5)
        new_access.record_file_access("FILE_VIEW", key, user=user, ip="203.0.113.9", user_agent=_AGENT,
                                      dedupe_window_seconds=5)
    assert records[0] == records[1]


_SCHEDULES = [
    pytest.param(old_list, new_list, "schedule_list_thumb", "enqueue_list_thumb_generation", id="목록"),
    pytest.param(old_part, new_part, "schedule_part_thumb", "enqueue_part_thumb_generation", id="생산카드"),
]


@pytest.mark.parametrize(("old", "new", "name", "enqueue"), _SCHEDULES)
@pytest.mark.parametrize("result", [queue_mod.LIST_THUMB_ENQUEUE_QUEUED, queue_mod.LIST_THUMB_ENQUEUE_UNAVAILABLE,
                                    "그 밖의 답"])
def test_schedules_pause_for_a_minute_after_a_failure(monkeypatch, old, new, name, enqueue, result):
    now = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    seen = {}
    for module in (old, new):
        calls = []
        monkeypatch.setattr(module, enqueue, lambda *a, _calls=calls, **k: _calls.append((a, k)) or result)
        answers = []
        for now[0], key in [(1000.0, " a/b.png "), (1059.9, "a/c.png"), (1060.0, "a/d.png"), (1200.0, "a/e.txt"),
                            (1200.0, ""), (1200.0, None), (1200.0, "a/sthumb320_b.png.jpg")]:
            answers.append(getattr(module, name)(key))
        seen[module] = (answers, calls)
    assert seen[old] == seen[new]
    asked = [args[0] for args, _ in seen[new][1]]
    paused = result == queue_mod.LIST_THUMB_ENQUEUE_UNAVAILABLE
    assert asked[: 2 if paused else 3] == (["a/b.png", "a/d.png"] if paused else ["a/b.png", "a/c.png", "a/d.png"])


@pytest.mark.parametrize("size", [320, 640, 100, 0])
def test_list_schedule_sizes(monkeypatch, size):
    calls = []
    for module in (old_list, new_list):
        monkeypatch.setattr(module, "enqueue_list_thumb_generation",
                            lambda *a, **k: calls.append((a, k)) or queue_mod.LIST_THUMB_ENQUEUE_QUEUED)
    assert old_list.schedule_list_thumb("a/b.png", size) == new_list.schedule_list_thumb("a/b.png", size)
    assert calls[: len(calls) // 2] == calls[len(calls) // 2:]
    assert len(calls) == (2 if size in (320, 640) else 0)


@pytest.mark.parametrize(("old", "new", "name", "enqueue"), _SCHEDULES)
@pytest.mark.parametrize(("keys", "count"), [(["a/b.png", "a/sthumb320_b.png.jpg", "", "a/c.png"], 2), ([""], 0), ([], 0), (None, 0)])
def test_scheduling_many_counts_only_the_new_ones(monkeypatch, old, new, name, enqueue, keys, count):
    for module in (old, new):
        monkeypatch.setattr(module, enqueue, lambda *a, **k: queue_mod.LIST_THUMB_ENQUEUE_QUEUED)
        assert getattr(module, f"{name}s")(keys) == count


@pytest.mark.parametrize("value", [None, "", "0", "1", " TRUE ", "yes", "On", "off", "2"])
def test_part_thumb_switch(monkeypatch, value):
    monkeypatch.delenv(old_part.PART_THUMB_WORKER_ENV, raising=False)
    if value is not None:
        monkeypatch.setenv(old_part.PART_THUMB_WORKER_ENV, value)
    assert new_part.part_thumb_worker_enabled() == old_part.part_thumb_worker_enabled()


class _Rows:
    def __init__(self):
        self.rows = {}

    def set(self, key, value, ex):
        self.rows[key] = (value, ex)

    def get(self, key):
        return self.rows.get(key, (None, 0))[0]


def test_handoff_shares_one_store_with_the_old_code(monkeypatch):
    """옛 화면이 맡긴 그림을 새 코드가 꺼내고, 그 반대도 된다."""
    store = _Rows()
    monkeypatch.setattr(old_handoff, "_client", lambda: store)
    from_old, from_new = old_handoff.put_image(7, b"old"), new_handoff.put_image(7, b"new")
    assert new_handoff.get_image(7, from_old) == b"old"
    assert old_handoff.get_image(7, from_new) == b"new"
    assert new_handoff.get_image(8, from_old) is None
    assert new_handoff.get_image(7, "짧은 열쇠") is None
    assert [ex for _, ex in store.rows.values()] == [600, 600]
    assert all(re.fullmatch(r"foms:image_handoff:7:[\w-]{32}", key) for key in store.rows)
    store.set("foms:image_handoff:7:short", b"x", ex=600)
    assert old_handoff.get_image(7, "short") is new_handoff.get_image(7, "short") is None


def test_handoff_without_redis(monkeypatch):
    monkeypatch.setattr(old_handoff, "_client", lambda: None)
    assert new_handoff.put_image(7, b"x") is None
    assert new_handoff.get_image(7, "a" * 32) is None


def _handed_over(app, monkeypatch, module, data, *, name, user, store):
    """그림을 맡기고 돌려받은 (답 번호, 본문, 머리글). 주소에 든 무작위 열쇠는 가린다."""
    monkeypatch.setattr(old_handoff, "_client", lambda: store)
    with app.test_request_context("/", method="POST", data=data, query_string={"name": name}):
        g.current_user = user
        response = app.make_response(module.api_image_handoff_put())
        body = re.sub(r"/[\w-]{32}/", "/열쇠/", response.get_data(as_text=True))
        return response.status_code, body, response.headers.get("Cache-Control")


@pytest.mark.parametrize(("size", "head", "signed_in", "has_store", "expected"), [
    (10 * 1024 * 1024, old_handoff.PNG_MAGIC, True, True, 200),
    (10 * 1024 * 1024 + 1, old_handoff.PNG_MAGIC, True, True, 413),
    (20, b"GIF89a", True, True, 400),
    (0, b"", True, True, 400),
    (20, old_handoff.PNG_MAGIC, True, False, 503),
    (20, old_handoff.PNG_MAGIC, False, True, 401),
])
def test_handing_over_an_image_answers_the_same(app, monkeypatch, size, head, signed_in, has_store, expected):
    user = SimpleNamespace(id=7) if signed_in else None
    answers = [
        _handed_over(app, monkeypatch, module, head.ljust(size, b"x"), name="견적서", user=user,
                     store=_Rows() if has_store else None)
        for module in (old_handoff_routes, new_handoff_routes)
    ]
    assert answers[0] == answers[1]
    assert answers[1][0] == expected


@pytest.mark.parametrize("name", ["", " . ", "견적서.PNG", "a/b:c*?.png", "가" * 100, "x.png.png", "50%#1"])
def test_image_file_name_is_the_same(name):
    assert new_handoff_routes._safe_name(name) == old_handoff_routes._safe_name(name)


@pytest.mark.parametrize("signed_in", [True, False])
@pytest.mark.parametrize("kept", [True, False])
def test_taking_the_image_back_answers_the_same(app, monkeypatch, signed_in, kept):
    store = _Rows()
    monkeypatch.setattr(old_handoff, "_client", lambda: store)
    token = old_handoff.put_image(7 if kept else 8, old_handoff.PNG_MAGIC)
    answers = []
    for module in (old_handoff_routes, new_handoff_routes):
        with app.test_request_context("/"):
            g.current_user = SimpleNamespace(id=7) if signed_in else None
            response = app.make_response(module.api_image_handoff_get(token, "a.png"))
            headers = sorted((k, v) for k, v in response.headers if k != "Date")
            answers.append((response.status_code, response.get_data(), headers))
    assert answers[0] == answers[1]
    assert answers[1][0] == (401 if not signed_in else 200 if kept else 404)


@pytest.mark.parametrize("key", ["", "orders", "orders/5", "orders/5/a.png", "orders/no/a.png", "old/5/a.png"])
def test_order_number_in_the_record_is_the_same(key):
    assert new_access._order_id_from_key(key) == old_routes._order_id_from_key(key)
