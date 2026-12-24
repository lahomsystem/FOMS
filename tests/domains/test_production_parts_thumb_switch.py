"""생산 파트 도면 카드 작은 그림 길 — 스위치 FOMS_PART_THUMB_WORKER (설계서 2026-12-19-image-work-off-web §8).

도우미 · fixture 는 ``test_production_parts_screen.py`` 것을 그대로 쓴다.
"""
from __future__ import annotations

import io

import pytest
from PIL import Image

from tests.domains.test_production_parts_screen import _files, _order, _thumb, storage  # noqa: F401 — fixture 도 가져온다
from tests.support.production_orders import worker
from tests.support.production_part_claim_seed import login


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
    login(client, worker("cut", name="김재단"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 302 and resp.headers["Location"] == "https://r2.example/oa/d0.png?sig=1"
    assert "no-store" in resp.headers["Cache-Control"]
    assert worker_switch == ["oa/d0.png"] and storage.puts == {}  # 예약만 — 저장도 줄이기도 없음


def test_thumb_switch_on_serves_stored_thumb_immutable(client, storage, worker_switch):
    order = _order("한빛", _files("oa", 2))
    storage.puts["oa/pthumb720_d0.png.jpg"] = b"\xff\xd8stored"
    login(client, worker("cut", name="김재단"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 200 and resp.data == b"\xff\xd8stored"
    assert "immutable" in resp.headers["Cache-Control"] and worker_switch == []


def test_thumb_switch_on_keeps_gatekeeping_404(client, storage, worker_switch):
    order = _order("한빛", _files("oa", 1))
    login(client, worker("cut", name="김재단"))
    assert _thumb(client, order.id, "ob/d0.png").status_code == 404
    assert worker_switch == []


def test_thumb_switch_off_by_default_renders_in_web(client, storage, monkeypatch):
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    monkeypatch.setattr("foms.web.production.part_thumb.schedule_part_thumb",
                        lambda key: (_ for _ in ()).throw(AssertionError("꺼짐이면 예약하지 않는다")))
    order = _order("한빛", _files("oa", 2))
    login(client, worker("cut", name="김재단"))
    resp = _thumb(client, order.id, "oa/d0.png")
    assert resp.status_code == 200 and Image.open(io.BytesIO(resp.data)).size == (720, 288)
