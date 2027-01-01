"""생산 도면 펜 기록 저장 경쟁 · 실패 정리 시험 — 설계서 2026-12-19 §6.3 (저장 3걸음).

합치는 사이 남이 먼저 저장 · 3걸음의 뜻밖의 오류 · 성공하면 지운 것 없음 · 낡은 버전은 무거운 일 전에 거절 · 기록 크기 합 계산.
도우미 · 고정값은 ``test_production_drawing_notes_api.py`` 것을 그대로 쓴다. 뒤쪽 시험은 옛 코드와 새 코드에 같은 요청을 보내 답과 남은 것을 견준다.
"""
from __future__ import annotations

import io
import json

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from tests.support.production_marks_paths import module
from tests.support.production_note_play import WRITERS, hide_numbers, rows_of, sql_in, watch_both
from tests.support.production_part_marks_play import old_and_new
from models import Order, ProductionDrawingNote, User
from tests.domains.test_production_drawing_notes_api import (  # noqa: F401 — fixture 도 가져온다
    SWITCH, URL, FakeStorage, _login, _person, _switch_off_by_default, body, code, note_row, order_with_drawings, pen, pictures, put,
    storage, switch_on)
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
    read = module("drawing_notes_read")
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


def _people() -> dict:
    return {"kim": _person("김재단"), "lee": _person("오재단"), "lead": _person("박반장", write=False, lead=True),
            "sales": _person("최영업", team="SALES")}


def _erase(client, sent):
    return client.delete(URL, json=sent)


def _good_story(order_id: int, keys: list[str], other: int) -> list[tuple]:
    """(누가, 보내는 함수, 보낼 것). 저장 · 다시 저장 · 버전 어긋남 · 지우기와, 권한이 없는 사람의 요청."""
    first, second = keys[:2]
    gone = {"order_id": order_id, "drawing_key": first}
    text = {"type": "text", "x": 1, "y": 2, "text": "깊이 620", "fill": "#000000", "fontSize": 24}
    asks = [(name, call, sent) for name in (None, "lead", "sales")
            for call, sent in ((put, body(order_id, first)), (_erase, {**gone, "seen_version": 0}))]
    return asks + [
        ("kim", _erase, {**gone, "seen_version": 0}), ("kim", _erase, {**gone, "seen_version": 1}),
        ("kim", put, body(order_id, first)), ("kim", put, body(order_id, first)),
        ("kim", put, body(order_id, first, objects=[text])),
        ("kim", put, body(order_id, first, seen=1, objects=[pen(), text])), ("lee", put, body(order_id, first)),
        ("lee", put, body(order_id, first, seen=1, owner=other)), ("lee", _erase, {**gone, "seen_version": 1, "owner": other}),
        ("kim", put, body(order_id, second, owner=other)), ("kim", put, body(order_id, second, seen=1, objects=[])),
        ("kim", _erase, {**gone, "seen_version": 1}), ("kim", _erase, {**gone, "seen_version": 2}),
        ("kim", _erase, {**gone, "seen_version": 2}), ("kim", put, body(order_id, first))]


def _bad_story(order_id: int, keys: list[str]) -> list[tuple]:
    """잘못된 몸통과, 저장할 수 없는 주문 · 도면."""
    good = body(order_id, keys[0])
    wrong = [{name: value} for name, values in (
        ("order_id", (None, "글자", 0, True, 1.5, 999999, str(order_id))), ("drawing_key", (None, " ", 7, "k" * 501, "없는 도면", keys[2])),
        ("seen_version", (None, -1, True, "0")), ("owner", ("글자", 0, 999999)), ("base_w", (0, "글자")), ("base_h", (None,)),
        ("objects", (None, "글자", [1], [{"type": "모름"}]))) for value in values]
    asks = [(call, {**good, **change}) for change in wrong for call in (put, _erase)]
    asks += [(lambda client, raw, name=name: client.put(URL, data={name: raw}, content_type="multipart/form-data"), raw) for name, raw in
             (("payload", "{"), ("payload", "[]"), ("payload", ""), ("없음", "1"), ("payload", (io.BytesIO(b"\xff\xfe"), "payload.json")))]
    asks += [(lambda client, sent, drawn=drawn: put(client, sent, drawn, as_file=True), good) for drawn in
             (b"", b"not a picture", b"0" * (10 * 1024 * 1024 + 1))]
    asks += [(_erase, None), (_erase, [1])]
    return [("kim", call, sent) for call, sent in asks]


def _send(client, people: dict, who, call, sent, log: list) -> list:
    with client.session_transaction() as sess:
        sess.clear()
    if who:
        _login(client, people[who])
    with sql_in(log):
        resp = call(client, sent)
    return [resp.status_code, resp.get_json(silent=True), resp.headers.get("Cache-Control")]


def _both(client, monkeypatch, people: dict, story, spoil=None) -> tuple:
    """옛 코드와 새 코드로 같은 이야기를 한 번씩 하고, 답 · 일한 차례 · 남은 줄 · 남은 파일 · 지운 파일을 모은다."""
    def ask():
        fake, log = FakeStorage(), []
        order_id, keys = order_with_drawings(fake)
        with monkeypatch.context() as patch:
            watch_both(patch, fake, log)
            if spoil:
                spoil(patch, fake, order_id, keys)
            answers = [_send(client, people, *step, log) for step in story(order_id, keys)]
        return hide_numbers([answers, log, rows_of(order_id), sorted(fake.objects), fake.deleted], order_id, keys)

    return tuple(old_and_new(client, monkeypatch, ask))


def test_new_code_saves_and_erases_the_same(client, switch_on, monkeypatch):
    """저장하고 고치고 지우는 동안의 답, 잠그고 올리고 커밋하는 차례, 기록 · 첨부 · 이력 · 감사 · 지우기 예약이 같다."""
    people = _people()
    old, new = _both(client, monkeypatch, people, lambda order_id, keys: _good_story(order_id, keys, people["kim"].id))
    assert new == old
    assert [step[0] for step in old[0]] == [401, 401, 403, 403, 403, 403, 200, 200, 200, 200, 409, 200, 200, 403, 403, 200, 400, 409, 200, 200, 200]
    assert [len(rows) for rows in old[2][:5]] == [3, 5, 6, 6, 2] and len(old[3]) == 7 and old[4] == []
    saved = old[1][old[1].index("compose_note_png"):]
    assert saved.index("upload_file") < saved.index("lock_order_row") < saved.index("INSERT order_attachments") < saved.index("COMMIT")
    assert "ROLLBACK" in old[1][:old[1].index("read_file_bytes")]


def test_new_code_refuses_bad_requests_the_same(client, switch_on, monkeypatch):
    old, new = _both(client, monkeypatch, _people(), _bad_story)
    assert new == old
    assert {step[0] for step in old[0]} == {200, 400, 403, 404, 409, 413}


def _no_upload(patch, fake, _order_id, _keys):
    patch.setattr(fake, "upload_file", lambda *_args: {"success": False})


def _no_original(_patch, fake, _order_id, keys):
    fake.objects.pop(keys[0])


def _broken_original(_patch, fake, _order_id, keys):
    fake.objects[keys[0]] = b"not a picture"


def _drawing_is_swapped(patch, _fake, order_id, keys):
    """그림을 합치는 사이에 도면팀이 첫 도면을 새 도면으로 바꿨다."""
    for code in WRITERS:
        def compose(raw, drawn, real=code.compose_note_png):
            _swap_first_drawing(order_id, keys)
            return real(raw, drawn)
        patch.setattr(code, "compose_note_png", compose)


def test_new_code_keeps_the_earlier_record_the_same(client, switch_on, monkeypatch):
    old, new = _both(client, monkeypatch, _people(), lambda order_id, keys: [
        ("kim", put, body(order_id, keys[0])), ("kim", put, body(order_id, keys[0])),
        ("kim", put, body(order_id, keys[0], seen=1, objects=[pen(width=9)]))], _drawing_is_swapped)
    assert new == old
    assert [step[0] for step in old[0]] == [200, 200, 200] and all(step[1]["data"]["replaced"] for step in old[0])


def _raise_at_retire(error):
    def spoil(patch, _fake, _order_id, _keys):
        def boom(*_args):
            raise error
        for code in WRITERS:
            patch.setattr(code, "_retire_picture", boom)
    return spoil


def _same_person_was_first(patch, _fake, order_id, keys):
    """합치는 사이에 같은 사람이 먼저 저장했는데, 다시 볼 때에는 그 줄이 아직 보이지 않는 경우."""
    db_session.add(ProductionDrawingNote(order_id=order_id, drawing_key=keys[0], version=1, base_w=1478, base_h=1035, objects=[pen()],
                                         owner_user_id=db_session.query(User.id).filter_by(name="김재단").scalar()))
    db_session.commit()
    for code in WRITERS:
        patch.setattr(code, "_note_row", lambda *_args: None)


def _drawing_changes(patch, _fake, order_id, _keys):
    """그림을 합치는 사이에 도면팀이 도면을 바꿨다."""
    for code in WRITERS:
        def compose(raw, drawn, real=code.compose_note_png):
            order = db_session.get(Order, order_id)
            order.structured_data = {**order.structured_data, "drawing_current_files": []}
            db_session.commit()
            return real(raw, drawn)
        patch.setattr(code, "compose_note_png", compose)


@pytest.mark.parametrize(("spoil", "answer", "thrown_away"), [
    (_no_upload, 500, 0), (_no_original, 500, 0), (_broken_original, 500, 0), (_raise_at_retire(SQLAlchemyError("끊김")), 500, 1),
    (_raise_at_retire(RuntimeError("뜻밖의 오류")), 500, 1), (_same_person_was_first, 409, 1), (_drawing_changes, 409, 1)])
def test_new_code_cleans_up_a_failed_save_the_same(client, switch_on, monkeypatch, spoil, answer, thrown_away):
    """저장하다 실패하면 답이 같고, 이미 올린 그림을 둘 다 바로 지우며 기록은 남기지 않는다."""
    old, new = _both(client, monkeypatch, _people(), lambda order_id, keys: [("kim", put, body(order_id, keys[0]))], spoil)
    assert new == old
    assert old[0][0][0] == answer and len(old[4]) == thrown_away
    assert [len(rows) for rows in old[2][1:5]] == [0, 0, 0, 0] and not any("drawing1_production" in key for key in old[3])


def test_new_code_reads_the_same(client, switch_on, monkeypatch):
    """내 기록과 남의 기록 읽기, 볼 수 없는 사람, 잘못 물은 것의 답이 같다. 기능을 끄면 셋 다 404 다."""
    people = _people()

    def story(order_id, keys):
        good = {"order_id": order_id, "drawing_key": keys[0]}
        asked = [good, {**good, "owner": people["kim"].id}, {**good, "owner": "글자"}, {**good, "order_id": 999999}, {"order_id": order_id},
                 {**good, "drawing_key": "없는 도면"}, {**good, "drawing_key": keys[2]}, {**good, "drawing_key": keys[1]}]
        looks = [(name, lambda c, sent: c.get(URL, query_string=sent), sent) for name in (None, "kim", "lee", "lead", "sales") for sent in asked]
        return [("kim", put, body(order_id, keys[0])), *looks]

    old, new = _both(client, monkeypatch, people, story)
    assert new == old and {step[0] for step in old[0]} == {200, 400, 401, 404, 409}
    monkeypatch.setenv(SWITCH, "off")
    old, new = _both(client, monkeypatch, people, lambda order_id, keys: _good_story(order_id, keys, people["kim"].id)[-3:] + story(order_id, keys)[:3])
    assert new == old and {step[0] for step in old[0]} == {404}
