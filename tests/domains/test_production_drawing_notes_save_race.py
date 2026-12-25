"""생산 도면 펜 기록 저장 경쟁 · 실패 정리 시험 — 설계서 2026-12-19 §6.3 (저장 3걸음).

합치는 사이 남이 먼저 저장 · 3걸음의 뜻밖의 오류 · 성공하면 지운 것 없음 · 낡은 버전은 무거운 일 전에 거절 · 기록 크기 합 계산.
도우미 · 고정값은 ``test_production_drawing_notes_api.py`` 것을 그대로 쓴다.
"""
from __future__ import annotations

import json

import pytest

from db import db_session
from tests.support.production_marks_paths import module
from models import ProductionDrawingNote
from tests.domains.test_production_drawing_notes_api import (  # noqa: F401 — fixture 도 가져온다
    _login, _person, _switch_off_by_default, body, code, note_row, order_with_drawings, pen, pictures, put, storage, switch_on)
writer = module("drawing_note_write")


def test_save_that_loses_during_compose_is_note_changed_and_drops_the_picture(client, storage, switch_on, monkeypatch):
    """합치는 사이 같은 사람이 다른 기기에서 먼저 저장하면 3걸음의 다시 견줌이 409 로 거절하고, 올린 그림은 바로 지운다
    (설계서 2026-12-19 §6.3). 기록은 사람마다 한 줄이라, 남의 저장은 내 줄과 다투지 않는다."""
    order_id, keys = order_with_drawings(storage)
    me = _person("김재단")
    _login(client, me)
    real_compose = writer.compose_note_png

    def compose_then_other_saves(raw, ink_bytes):
        out = real_compose(raw, ink_bytes)
        db_session.add(ProductionDrawingNote(order_id=order_id, drawing_key=keys[0], version=1, base_w=1478, base_h=1035,
                                             objects=[pen()], owner_user_id=me.id, owner_name="김재단",
                                             updated_by_name="김재단"))
        db_session.commit()  # 합치는 동안 같은 사람이 다른 기기에서 같은 장을 저장(첫 저장 = 버전 1)
        return out

    monkeypatch.setattr(writer, "compose_note_png", compose_then_other_saves)
    before = set(storage.objects)
    lost = put(client, body(order_id, keys[0], seen=0))
    assert lost.status_code == 409 and code(lost) == "NOTE_CHANGED"
    assert lost.get_json()["error"] == "다른 곳에서 먼저 저장했어요. 닫고 다시 열어 주세요."
    assert set(storage.objects) == before and len(storage.deleted) == 1
    assert pictures(order_id) == [] and note_row(order_id, keys[0], me.id).version == 1


def test_unexpected_error_in_step_three_drops_the_uploaded_picture(client, storage, switch_on, monkeypatch):
    """3걸음에서 거절 · DB 오류가 아닌 예외(RuntimeError)가 나도 2걸음에 올린 그림은 지우고 예외는 그대로 올린다."""
    order_id, keys = order_with_drawings(storage)
    _login(client, _person("김재단"))

    def boom(*args, **kwargs):
        raise RuntimeError("뜻밖의 오류")

    monkeypatch.setattr(writer, "_retire_picture", boom)
    before = set(storage.objects)
    try:
        resp = put(client, body(order_id, keys[0]))
        assert resp.status_code == 500
    except RuntimeError as exc:  # 시험 클라이언트가 예외를 전달하는 설정이면 여기로 온다
        assert str(exc) == "뜻밖의 오류"
    assert set(storage.objects) == before and len(storage.deleted) == 1  # 올린 새 그림을 바로 지웠다
    assert pictures(order_id) == [] and note_row(order_id, keys[0]) is None


def test_successful_save_deletes_nothing(client, storage, switch_on):
    order_id, keys = order_with_drawings(storage)
    _login(client, _person("김재단"))
    assert put(client, body(order_id, keys[0])).status_code == 200
    assert storage.deleted == []


def test_stale_version_is_refused_before_any_heavy_work(client, storage, switch_on, monkeypatch):
    """1걸음(잠금 없이 먼저 보기)이 낡은 버전을 거른다 — 합치지도 올리지도 않는다."""
    order_id, keys = order_with_drawings(storage)
    _login(client, _person("김재단"))
    assert put(client, body(order_id, keys[0])).status_code == 200
    monkeypatch.setattr(writer, "compose_note_png", lambda *a: pytest.fail("낡은 버전인데 합쳤다"))
    stale = put(client, body(order_id, keys[0], seen=0))
    assert stale.status_code == 409 and code(stale) == "NOTE_CHANGED" and storage.deleted == []


def test_clean_objects_running_size_sum_equals_one_shot_dump():
    """객체마다 더해 가는 크기 합이 통째로 잰 값과 같다 — 한도 경계도 그대로(한 바이트 차이로 갈린다)."""
    objects = [pen(points=[1234.5, 6.25] * 40), {"type": "text", "x": 1, "y": 2, "text": "깊이 620", "fill": "#000000", "fontSize": 24},
               pen()]
    cleaned = writer.clean_objects(objects)
    whole = len(json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    for limit, ok in ((whole, True), (whole - 1, False)):
        writer.MAX_NOTE_BYTES, saved = limit, writer.MAX_NOTE_BYTES
        try:
            if ok:
                assert writer.clean_objects(objects) == cleaned
            else:
                with pytest.raises(writer.NoteRefusal) as err:
                    writer.clean_objects(objects)
                assert err.value.code == "NOTE_TOO_LARGE"
        finally:
            writer.MAX_NOTE_BYTES = saved
