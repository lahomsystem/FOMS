"""생산 도면 펜 기록 — 사람마다 한 장(설계서 2026-12-19 태블릿 펜 최종 도면 · 사람별 생산 기록 §5-1 · §5-2 · §9 2단계).

두 사람 저장(둘 다 남고 그림도 둘) · 남의 줄 PUT/DELETE 403 · 같은 사람 두 태블릿 409 · 내 기록 지우기는 남의 줄을 남김 ·
장마다 목록 늦게 저장한 순 · 처음 보일 기록(내 기록 → 없으면 가장 최근). 쿼리 수는 ``test_production_home_query_count.py``.

되돌리면 실패: 두 번째 사람이 409 를 받음 · 남의 줄을 덮어씀 · 몸의 ``owner`` 로 남의 줄을 지움 · 내 기록 지우기가 남의 그림까지 지움 ·
목록이 먼저 저장한 순 · 내 기록이 있는데 남의 최근 기록이 먼저 보임.
대조군: 같은 사람은 버전을 맞추면 덮어씀 · ``owner`` 가 나 자신이면 된다 · 보는 사람 기록이 없으면 가장 최근 기록.
이름은 모두 지어낸 값이다(김재단 · 오재단 · 박반장).
"""
from __future__ import annotations

from db import db_session
from foms.services.production.drawing_notes_read import fetch_note_heads, index_notes, note_fields
from models import ProductionDrawingNote
from tests.domains.test_production_drawing_notes_api import (  # noqa: F401 — fixture 셋(storage · switch_on · 기본 꺼짐)
    CHANGED,
    URL,
    _login,
    _person,
    _switch_off_by_default,
    body,
    code,
    note_row,
    order_with_drawings,
    pen,
    pictures,
    put,
    storage,
    switch_on,
)
from tests.support.graft_char import fresh_tick

BLUE = "#1c62d6"


def _rows(order_id: int, key: str) -> list[ProductionDrawingNote]:
    db_session.expire_all()
    return (db_session.query(ProductionDrawingNote).filter_by(order_id=order_id, drawing_key=key)
            .order_by(ProductionDrawingNote.id).all())


def test_two_people_save_the_same_drawing_and_both_stay(client, storage, switch_on):
    order_id, keys = order_with_drawings(storage)
    kim, oh = _person("김재단"), _person("오재단")
    _login(client, kim)
    assert put(client, body(order_id, keys[0])).status_code == 200
    _login(client, oh)
    second = put(client, body(order_id, keys[0], seen=0, objects=[pen(stroke=BLUE)]))  # 김재단 버전과 상관없이 처음 쓴다
    assert second.status_code == 200, second.get_data(as_text=True)[:300]
    assert second.get_json()["data"]["note"]["owner_id"] == oh.id and second.get_json()["data"]["note"]["by"] == "오재단"
    rows = _rows(order_id, keys[0])
    assert [(r.owner_user_id, r.owner_name, r.version) for r in rows] == [(kim.id, "김재단", 1), (oh.id, "오재단", 1)]
    assert rows[0].objects == [pen()] and rows[1].objects == [pen(stroke=BLUE)]
    live = [p for p in pictures(order_id) if p.deleted_at is None]
    assert sorted(p.filename for p in live) == ["도면1_생산기록_김재단.png", "도면1_생산기록_오재단.png"]  # 남의 그림은 안 지운다
    again = put(client, body(order_id, keys[0], seen=1))  # 대조군: 같은 사람은 버전을 맞추면 덮어쓴다
    assert again.status_code == 200 and note_row(order_id, keys[0], kim.id).version == 1
    assert note_row(order_id, keys[0], oh.id).version == 2


def test_same_person_on_two_tablets_gets_note_changed(client, storage, switch_on):
    """같은 사람이 두 태블릿에서 — 먼저 저장한 쪽이 이기고, 낡은 화면은 409(§5-1 · §6-5)."""
    order_id, keys = order_with_drawings(storage)
    person = _person("김재단")
    _login(client, person)
    assert put(client, body(order_id, keys[0])).status_code == 200
    stale = put(client, body(order_id, keys[0], seen=0, objects=[pen(stroke=BLUE)]))  # 다른 태블릿 — 연 순간엔 기록이 없었다
    assert stale.status_code == 409 and stale.get_json() == {"success": False, "data": {"code": "NOTE_CHANGED"}, "error": CHANGED}
    assert note_row(order_id, keys[0], person.id).objects == [pen()] and len(pictures(order_id)) == 1
    fresh = put(client, body(order_id, keys[0], seen=1, objects=[pen(stroke=BLUE)]))
    assert fresh.status_code == 200 and fresh.get_json()["data"]["note"]["version"] == 2
    assert put(client, body(order_id, keys[0], seen=1)).get_json()["error"] == CHANGED
    assert put(client, body(order_id, keys[1], seen=3)).status_code == 409  # 없는 기록인데 본 버전이 있음
    stale_delete = client.delete(URL, json={"order_id": order_id, "drawing_key": keys[0], "seen_version": 1})
    assert stale_delete.status_code == 409 and code(stale_delete) == "NOTE_CHANGED"


def test_someone_elses_note_cannot_be_saved_or_deleted(client, storage, switch_on):
    order_id, keys = order_with_drawings(storage)
    kim, oh = _person("김재단"), _person("오재단")
    _login(client, kim)
    assert put(client, body(order_id, keys[0])).status_code == 200
    _login(client, oh)
    over = put(client, body(order_id, keys[0], seen=1, owner=kim.id, objects=[pen(stroke=BLUE)]))
    assert over.status_code == 403 and code(over) == "PEN_FORBIDDEN"
    gone = client.delete(URL, json={"order_id": order_id, "drawing_key": keys[0], "seen_version": 1, "owner": kim.id})
    assert gone.status_code == 403 and code(gone) == "PEN_FORBIDDEN"
    row = note_row(order_id, keys[0], kim.id)
    assert (row.version, row.objects) == (1, [pen()]) and note_row(order_id, keys[0], oh.id) is None
    assert len(pictures(order_id)) == 1  # 막힌 저장은 그림을 남기지 않는다
    assert put(client, body(order_id, keys[0], owner=oh.id)).status_code == 200  # 대조군: owner 가 나 자신이면 된다
    assert code(put(client, body(order_id, keys[0], seen=1, owner="x"))) == "BAD_REQUEST"


def test_deleting_my_note_keeps_the_others(client, storage, switch_on):
    order_id, keys = order_with_drawings(storage)
    kim, oh = _person("김재단"), _person("오재단")
    for person in (kim, oh):
        _login(client, person)
        assert put(client, body(order_id, keys[0])).status_code == 200
    done = client.delete(URL, json={"order_id": order_id, "drawing_key": keys[0], "seen_version": 1})
    assert done.status_code == 200
    assert note_row(order_id, keys[0], oh.id) is None and note_row(order_id, keys[0], kim.id).version == 1
    live = [p.filename for p in pictures(order_id) if p.deleted_at is None]
    assert live == ["도면1_생산기록_김재단.png"]
    got = client.get(f"{URL}?order_id={order_id}&drawing_key={keys[0]}&owner={kim.id}").get_json()["data"]["note"]
    assert (got["owner_id"], got["by"], got["objects"]) == (kim.id, "김재단", [pen()])  # 남의 기록은 보기만


def test_each_sheet_lists_notes_latest_first_and_shows_mine_first(client, storage, switch_on):
    order_id, keys = order_with_drawings(storage)
    kim, oh, park = _person("김재단"), _person("오재단"), _person("박반장")
    for person in (kim, oh):
        _login(client, person)
        assert put(client, body(order_id, keys[0])).status_code == 200
    _login(client, kim)
    fresh_tick()  # 앞 저장과 시각이 같으면 누가 가장 늦은지 가릴 수 없다
    assert put(client, body(order_id, keys[0], seen=1)).status_code == 200  # 김재단이 가장 늦게 다시 저장
    index = index_notes(fetch_note_heads(db_session, [order_id]))
    current = set(keys)
    entry = {"key": keys[0], "sheet_id": "sheet-a"}
    for_oh = note_fields(index, order_id, entry, 1, current, oh.id)
    assert [(n["owner_id"], n["by"], n["version"]) for n in for_oh["notes"]] == [(kim.id, "김재단", 2), (oh.id, "오재단", 1)]
    assert all(n["at"] and n["view_url"].startswith("/api/files/view/") for n in for_oh["notes"])
    assert for_oh["note"]["owner_id"] == oh.id and for_oh["note_old"] is False  # 내 기록이 먼저(가장 최근이 아니어도)
    assert note_fields(index, order_id, entry, 1, current, park.id)["note"]["owner_id"] == kim.id  # 내 기록 없음 → 가장 최근
    assert note_fields(index, order_id, entry, 1, current)["note"]["owner_id"] == kim.id
    other = note_fields(index, order_id, {"key": keys[1], "sheet_id": "sheet-b"}, 2, current, oh.id)
    assert other == {"note": None, "notes": [], "note_old": False, "old_notes": []}  # 대조군: 기록 없는 장
    assert note_fields(None, order_id, entry, 1, current, oh.id) == {"note": None, "note_old": False}  # 꺼짐 = 지금 꼴
