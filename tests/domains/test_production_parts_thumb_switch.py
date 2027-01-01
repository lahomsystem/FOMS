"""생산 파트 도면 카드 작은 그림 길 — 스위치 FOMS_PART_THUMB_WORKER (설계서 2026-12-19-image-work-off-web §8).

도우미 · fixture 는 ``test_production_parts_screen.py`` 것을 그대로 쓴다.
"""
from __future__ import annotations

import datetime as dt
import io

import pytest
from PIL import Image

from db import db_session
from models import OrderAttachment
from tests.domains.test_production_parts_screen import (  # noqa: F401 — fixture 도 가져온다
    _files, _login, _order, _thumb, _user, storage)


# --------------------------------------------------------------------------- #
# 작은 그림 길 — 스위치 FOMS_PART_THUMB_WORKER (설계서 2026-12-19-image-work-off-web §8)
# --------------------------------------------------------------------------- #
@pytest.fixture
def worker_switch(monkeypatch, storage):
    """스위치 켜짐 + 저장소를 R2 처럼 + 예약 · 줄이기 호출을 기록."""
    monkeypatch.setenv("FOMS_PART_THUMB_WORKER", "1")
    storage.storage_type = "r2"
    storage.get_download_url = lambda key, expires_in=3600: f"https://r2.example/{key}?sig=1"
    scheduled: list[str] = []
    monkeypatch.setattr("foms.web.production.part_thumb.schedule_part_thumb", lambda key: scheduled.append(key) or True)

    def _no_render(raw):
        raise AssertionError("스위치가 켜지면 web 은 그림을 줄이지 않는다")

    monkeypatch.setattr("foms.web.production.part_thumb.render_part_thumb", _no_render)
    return scheduled


def test_thumb_switch_on_missing_store_schedules_and_redirects_to_original(client, storage, worker_switch):
    order = _order("한빛", _files("oa", 2))
    _login(client, _user("김재단", part="cut"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 302 and resp.headers["Location"] == "https://r2.example/oa/d0.png?sig=1"
    assert "no-store" in resp.headers["Cache-Control"]
    assert worker_switch == ["oa/d0.png"] and storage.puts == {}  # 예약만 — 저장도 줄이기도 없음


def test_thumb_switch_on_serves_stored_thumb_immutable(client, storage, worker_switch):
    order = _order("한빛", _files("oa", 2))
    storage.puts["oa/pthumb720_d0.png.jpg"] = b"\xff\xd8stored"
    _login(client, _user("김재단", part="cut"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 200 and resp.data == b"\xff\xd8stored"
    assert "immutable" in resp.headers["Cache-Control"] and worker_switch == []


def test_thumb_switch_on_keeps_gatekeeping_404(client, storage, worker_switch):
    order = _order("한빛", _files("oa", 1))
    _login(client, _user("김재단", part="cut"))
    assert _thumb(client, order.id, "ob/d0.png").status_code == 404
    assert worker_switch == []


def test_thumb_switch_off_by_default_renders_in_web(client, storage, monkeypatch):
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    monkeypatch.setattr("foms.web.production.part_thumb.schedule_part_thumb",
                        lambda key: (_ for _ in ()).throw(AssertionError("꺼짐이면 예약하지 않는다")))
    order = _order("한빛", _files("oa", 2))
    _login(client, _user("김재단", part="cut"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 200 and Image.open(io.BytesIO(resp.data)).size == (720, 288)


# --------------------------------------------------------------------------- #
# 크게 보기 그림(긴 변 1,920 WebP, 2027-01-01 사장님 "가로 1,920") — 같은 길에 size=big · note=
# --------------------------------------------------------------------------- #
def _big(client, order_id: int, key: str):
    return client.get(f"/erp/production/parts/thumb/{order_id}?key={key}&size=big")


def _note(client, order_id: int, key: str):
    return client.get(f"/erp/production/parts/thumb/{order_id}?note={key}")


def _note_row(order_id: int, key: str, **more) -> OrderAttachment:
    row = OrderAttachment(**{"order_id": order_id, "filename": "n.png", "file_type": "image", "category": "production",
                             "file_size": 1, "storage_key": key, **more})
    db_session.add(row)
    db_session.commit()
    return row


def test_big_picture_is_1920_webp_cached_for_a_month(client, storage, monkeypatch):
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    wide = io.BytesIO()
    Image.new("RGBA", (3508, 2480), (0, 0, 0, 0)).save(wide, "PNG")
    storage.files["oa/d0.png"] = wide.getvalue()
    order = _order("한빛", _files("oa", 1))
    _login(client, _user("김재단", part="cut"))
    resp = _big(client, order.id, "oa/d0.png")
    assert resp.status_code == 200 and resp.mimetype == "image/webp"
    assert Image.open(io.BytesIO(resp.data)).size == (1920, 1357)
    assert "immutable" in resp.headers["Cache-Control"] and "private" in resp.headers["Cache-Control"]
    assert list(storage.puts) == ["oa/pview1920_d0.png.webp"]
    storage.reads.clear()
    assert _big(client, order.id, "oa/d0.png").data == resp.data and storage.reads == ["oa/pview1920_d0.png.webp"]
    assert _big(client, order.id, "oa/d1.png").status_code == 404  # 지금 확정 도면이 아니면 문지기가 막는다


def test_big_picture_waits_for_the_worker_with_the_original(client, storage, worker_switch, monkeypatch):
    big: list[str] = []
    monkeypatch.setattr("foms.web.production.part_thumb.schedule_part_view", lambda key: big.append(key) or True)
    order = _order("한빛", _files("oa", 1))
    _login(client, _user("김재단", part="cut"))
    resp = _big(client, order.id, "oa/d0.png")
    assert resp.status_code == 302 and resp.headers["Location"] == "https://r2.example/oa/d0.png?sig=1"
    assert "no-store" in resp.headers["Cache-Control"]
    assert big == ["oa/d0.png"] and worker_switch == [] and storage.puts == {}
    storage.puts["oa/pview1920_d0.png.webp"] = b"made"
    resp = _big(client, order.id, "oa/d0.png")
    assert resp.data == b"made" and resp.mimetype == "image/webp" and "immutable" in resp.headers["Cache-Control"]


def test_big_picture_falls_back_to_the_original_when_it_cannot_be_made(client, storage, monkeypatch):
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    storage.files["oa/d0.png"] = b"broken"
    order = _order("한빛", _files("oa", 1))
    _login(client, _user("김재단", part="cut"))
    resp = _big(client, order.id, "oa/d0.png")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/api/files/view/oa/d0.png")
    assert "no-store" in resp.headers["Cache-Control"]
    assert _thumb(client, order.id, "oa/d0.png").status_code == 404  # 카드는 예전처럼 파일 표


def test_pen_record_picture_opens_only_while_that_order_keeps_it(client, storage, monkeypatch):
    """이전 기록은 지금 도면이 아니어도 열려야 하고, 지운 기록 · 남의 주문 · 다른 분류 첨부는 막는다."""
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    for name in ("live", "gone", "as"):
        storage.files[f"note/{name}.png"] = storage.files["oa/d0.png"]
    a, b = _order("한빛", _files("oa", 1)), _order("늘봄", _files("ob", 1))
    a_id, b_id = a.id, b.id
    _note_row(a.id, "note/live.png")
    _note_row(a_id, "note/gone.png", deleted_at=dt.datetime(2026, 12, 1))
    _note_row(a_id, "note/as.png", category="as")
    _login(client, _user("김재단", part="cut"))
    resp = _note(client, a_id, "note/live.png")
    assert resp.status_code == 200 and resp.mimetype == "image/webp"
    assert list(storage.puts) == ["note/pview1920_live.png.webp"]
    for order_id, key in ((b_id, "note/live.png"), (a_id, "note/gone.png"), (a_id, "note/as.png"), (a_id, "oa/d0.png")):
        assert _note(client, order_id, key).status_code == 404
