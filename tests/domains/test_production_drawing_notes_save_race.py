"""생산 도면 펜 기록 저장 경쟁 · 실패 정리 시험 — 설계서 2026-12-19 §6.3 (저장 3걸음).

합치는 사이 남이 먼저 저장 · 3걸음의 뜻밖의 오류 · 성공하면 지운 것 없음 · 낡은 버전은 무거운 일 전에 거절 · 기록 크기 합 계산.
도우미 · 고정값은 ``test_production_drawing_notes_api.py`` 것을 그대로 쓴다.
"""
from __future__ import annotations

import json

import pytest

from db import db_session
from foms.services.production import drawing_note_write as writer
from models import Order, ProductionDrawingNote
from tests.domains.test_production_drawing_notes_api import (  # noqa: F401 — fixture 도 가져온다
    URL, _login, _person, _switch_off_by_default, body, code, note_row, order_with_drawings, pen, pictures, put, storage, switch_on)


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
    stale = put(client, body(order_id, keys[0], seen=0, objects=[pen(width=9)]))
    assert stale.status_code == 409 and code(stale) == "NOTE_CHANGED" and storage.deleted == []


def _swap_first_drawing(order_id: int, keys: list[str]) -> str:
    """도면팀이 첫 도면을 새 도면으로 바꿔 넘긴 뒤의 주문으로 만든다. 새 도면의 key 를 돌려준다."""
    order = db_session.get(Order, order_id)
    before = order.structured_data["drawing_current_files"]
    fresh = {"key": keys[0].replace("a.png", "a2.png"), "filename": "a2.png", "sheet_id": "sheet-a"}
    if before[0]["key"] == fresh["key"]:
        return fresh["key"]
    order.structured_data = {**order.structured_data, "drawing_current_files": [fresh, *before[1:]],
                             "drawing_transfer_history": [{"action": "TRANSFER", "files": [fresh], "previous_current_files": before}]}
    db_session.commit()
    return fresh["key"]


def _old_keys_on(order_id: int, key: str, user_id: int) -> list[dict]:
    """그 도면 카드의 [이전] 단추에 실리는 기록."""
    db_session.expire_all()
    from foms.services.production import drawing_notes_read as read
    sd = db_session.get(Order, order_id).structured_data
    index = read.index_notes(read.fetch_note_heads(db_session, [order_id]))
    files = sd["drawing_current_files"]
    number, entry = next((n, e) for n, e in enumerate(files, 1) if e["key"] == key)
    return read.note_fields(index, order_id, entry, number, {e["key"] for e in files}, user_id)["old_notes"]


def test_note_written_while_the_drawing_was_replaced_is_kept_as_the_earlier_record(client, storage, switch_on):
    """쓰는 사이 도면이 바뀌면 버리지 않고 바뀌기 전 도면의 기록으로 남긴다. 새 도면의 [이전] 단추에서 보인다."""
    order_id, keys = order_with_drawings(storage)
    me = _person("김재단")
    _login(client, me)
    fresh = _swap_first_drawing(order_id, keys)
    kept = put(client, body(order_id, keys[0]))
    assert kept.status_code == 200, kept.get_json()
    assert kept.get_json()["data"]["replaced"] is True
    row = note_row(order_id, keys[0], me.id)
    assert (row.sheet_id, row.drawing_no, row.version) == ("sheet-a", 1, 1) and note_row(order_id, fresh) is None
    assert [p.filename for p in pictures(order_id)] == ["도면1_생산기록_김재단.png"]
    assert [n["by"] for n in _old_keys_on(order_id, fresh, me.id)] == ["김재단"]
    opened = client.get(URL, query_string={"order_id": order_id, "drawing_key": keys[0]})  # 이전 기록은 다시 열어 고치지 못한다
    assert opened.status_code == 409 and code(opened) == "DRAWING_NOT_CURRENT"
    normal = put(client, body(order_id, fresh))
    assert normal.status_code == 500  # 새 도면 파일은 저장소 대역에 없다
    storage.objects[fresh] = storage.objects[keys[0]]
    assert put(client, body(order_id, fresh)).get_json()["data"]["replaced"] is False


def test_note_is_kept_when_the_drawing_is_replaced_while_composing(client, storage, switch_on, monkeypatch):
    order_id, keys = order_with_drawings(storage)
    _login(client, _person("김재단"))
    real = writer.compose_note_png
    monkeypatch.setattr(writer, "compose_note_png", lambda *a: (_swap_first_drawing(order_id, keys), real(*a))[1])
    kept = put(client, body(order_id, keys[0]))
    assert kept.status_code == 200 and kept.get_json()["data"]["replaced"] is True and storage.deleted == []


def test_only_drawings_this_order_really_had_are_accepted(client, storage, switch_on):
    """주문의 확정 도면이었던 적이 없는 key 와, 이미 바뀐 도면의 기록 지우기는 그대로 거절한다."""
    order_id, keys = order_with_drawings(storage)
    _other, foreign = order_with_drawings(storage)
    _login(client, _person("김재단"))
    _swap_first_drawing(order_id, keys)
    for key in (foreign[0], f"orders/{order_id}/drawing/never.png"):
        refused = put(client, body(order_id, key))
        assert refused.status_code == 409 and code(refused) == "DRAWING_NOT_CURRENT"
    gone = client.delete(URL, json={"order_id": order_id, "drawing_key": keys[0], "seen_version": 0})
    assert gone.status_code == 409 and code(gone) == "DRAWING_NOT_CURRENT"
    storage.objects.pop(keys[0])
    unreadable = put(client, body(order_id, keys[0]))
    assert unreadable.status_code == 409 and code(unreadable) == "OLD_DRAWING_UNREADABLE"
    assert pictures(order_id) == []


def test_same_save_sent_again_after_a_lost_reply_succeeds_once(client, storage, switch_on):
    """저장은 됐는데 답이 안 와 같은 내용을 다시 보내면 앞의 답을 그대로 준다. 기록 · 첨부 · 이력이 늘지 않는다."""
    order_id, keys = order_with_drawings(storage)
    me = _person("김재단")
    _login(client, me)
    first = put(client, body(order_id, keys[0])).get_json()
    again = put(client, body(order_id, keys[0]))
    assert again.status_code == 200 and again.get_json() == first
    assert note_row(order_id, keys[0], me.id).version == 1 and len(pictures(order_id)) == 1 and storage.deleted == []
    sent = {"order_id": order_id, "drawing_key": keys[0], "seen_version": 1}
    assert client.delete(URL, json=sent).status_code == 200
    assert client.delete(URL, json=sent).get_json() == {"success": True, "data": {"note": None}, "error": None}


def test_same_save_that_finished_meanwhile_drops_the_second_picture(client, storage, switch_on, monkeypatch):
    """앞 저장이 아직 끝나지 않았을 때 다시 눌러도, 둘째가 올린 그림만 지우고 앞의 답을 준다."""
    order_id, keys = order_with_drawings(storage)
    _login(client, _person("김재단"))
    real, calls = writer._saved_already, []

    def blind_at_first(*args):
        calls.append(1)
        return real(*args) if len(calls) != 3 else None  # 둘째 요청의 첫 걸음에서는 앞 저장이 아직 안 보였다

    compared = writer._compare
    monkeypatch.setattr(writer, "_saved_already", blind_at_first)
    monkeypatch.setattr(writer, "_compare", lambda row, seen: None if len(calls) == 3 else compared(row, seen))
    first = put(client, body(order_id, keys[0])).get_json()
    again = put(client, body(order_id, keys[0]))
    assert again.status_code == 200 and again.get_json() == first
    assert len(pictures(order_id)) == 1 and len(storage.deleted) == 1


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
