"""생산 자재 입력 — 서비스 · API 여덟 길 · 스위치 · 문 · 쿼리 수(SQLite 레인).

설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §3 · §4 · §5 · §9. PG 왕복 · 이름 유일 색인은
``tests/postgres/test_production_materials_pg.py``. 이름은 모두 지어낸 값이다(김재단 · 박반장 · 한검수 · 고객 정하늘).

되돌리면 실패: 스위치 꺼짐에 길이 열림 · 영업 · CS · 조회 전용 · 협력사가 쓰기 · 생산 화면 못 보는 팀이 읽기 · 1.3장이 들어감 · 개에 소수 ·
0 이하 수량 · 같은 자재 줄이 안 합쳐짐 · 목록을 고치면 옛 기록 이름이 바뀜 · 꺼 둔 자재를 새로 넣음 · 이름 겹침 · 낡은 확인표로 덮어씀 ·
빠진 도면 장에 저장됨 · 같은 내용 다시 저장이 이벤트를 남김 · 없음 표지와 줄이 함께 남음 · 카드 칸 쿼리가 주문 수만큼 늘어남.
대조군: 생산팀 · 관리자는 200 · 읽기는 CS 도 됨 · 맞는 확인표는 고쳐짐 · 다른 장은 그대로.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from db import db_session
from foms.areas.production_materials.service import materials_write as new_write
from foms.services.production import materials_write as old_write
from foms.services.production.screen_flags import production_template_flags
from models import (
    Order,
    ProductionMaterial,
    ProductionMaterialNone,
    SecurityLog,
)
from tests.support.graft_char import fresh_tick
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture
from tests.support.production_materials_seed import (
    LIST, SWITCH, _idents, _login, _material, _order, _person, _run_save, _saved, _twin, code, events, materials, put,
    sheet_url, uses,
)

MaterialRefusal, clean_qty = materials.MaterialRefusal, materials.clean_qty

@pytest.fixture(autouse=True)
def _switch_off_by_default(monkeypatch):
    monkeypatch.delenv(SWITCH, raising=False)


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv(SWITCH, "on")


# --------------------------------------------------------------------------- #
# 스위치 · 문
# --------------------------------------------------------------------------- #
def test_switch_default_is_off_and_turns_on(monkeypatch):
    assert SWITCH == "FOMS_PRODUCTION_MATERIALS" and materials.enabled() is False
    monkeypatch.setenv(SWITCH, "on")
    assert materials.enabled() is True


def test_switch_is_read_in_one_place_only():
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    literals = (f'"{SWITCH}"', f"'{SWITCH}'")
    hits = [p for p in sorted((root / "foms").rglob("*.py")) if any(lit in p.read_text(encoding="utf-8") for lit in literals)]
    assert [p.relative_to(root).as_posix() for p in hits] == [
        "foms/areas/production_base/service/materials.py", "foms/services/production/materials.py"]


def test_template_flag_follows_the_switch(app, monkeypatch):
    assert production_template_flags()["flag_production_materials"] is False
    monkeypatch.setenv(SWITCH, "on")
    assert production_template_flags()["flag_production_materials"] is True


def test_switch_off_makes_all_eight_404(client):
    order_id = _order()
    ident = _idents(order_id)[0]
    _login(client, _person("김재단"))
    assert client.get(LIST).status_code == 404
    assert client.post(LIST, json={"name": "새 자재", "unit": "장"}).status_code == 404
    assert client.patch(f"{LIST}/1", json={}).status_code == 404
    assert client.post(f"{LIST}/reorder", json={"ids": []}).status_code == 404
    assert client.get(f"{LIST}/free-names").status_code == 404
    assert client.post(f"{LIST}/promote", json={}).status_code == 404
    assert client.get(f"/api/orders/{order_id}/production/materials").status_code == 404
    assert put(client, order_id, ident, [{"name": "합판", "unit": "장", "qty": 1}]).status_code == 404
    assert uses(order_id) == [] and db_session.query(ProductionMaterial).count() == 0


@pytest.mark.parametrize("who", [
    {"name": "한검수", "team": "CS"}, {"name": "윤영업", "team": "SALES"}, {"name": "조회", "role": "VIEWER", "team": "PRODUCTION"},
    {"name": "협력", "partner": True},
])
def test_other_people_cannot_write(client, switch_on, who):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person(**who))
    assert client.post(LIST, json={"name": "새 자재", "unit": "장"}).status_code == 403
    assert client.patch(f"{LIST}/{mid}", json={"name": "바꿈"}).status_code == 403
    assert client.post(f"{LIST}/reorder", json={"ids": [mid]}).status_code == 403
    assert client.post(f"{LIST}/promote", json={"name": "x", "unit": "장"}).status_code == 403
    resp = put(client, order_id, ident, [{"material_id": mid, "qty": 1}])
    assert resp.status_code == 403 and (who.get("partner") or code(resp) == "FORBIDDEN")  # 협력사는 플랫폼 문이 먼저 막는다
    assert uses(order_id) == [] and db_session.query(ProductionMaterial).count() == 1


def test_production_team_and_admin_can_write_and_cs_can_read(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    for person in (_person("김재단"), _person("관리자", role="ADMIN", team="CS")):
        _login(client, person)
        resp = put(client, order_id, ident, [{"material_id": mid, "qty": 1}])
        assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    _login(client, _person("한검수", team="CS"))
    got = client.get(f"/api/orders/{order_id}/production/materials")
    assert got.status_code == 200 and got.headers["Cache-Control"] == "private, no-store"
    assert client.get(LIST).status_code == 200


def test_viewers_without_production_screen_cannot_read(client, switch_on):
    order_id = _order()
    _login(client, _person("협력", partner=True))
    assert client.get(LIST).status_code == 403
    assert client.get(f"/api/orders/{order_id}/production/materials").status_code == 403
    with client.session_transaction() as sess:
        sess.clear()
    assert client.get(LIST).status_code == 401


def test_policy_guard_lets_production_through_and_blocks_cs(client, switch_on, policy_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person("한검수", team="CS"))
    blocked = put(client, order_id, ident, [{"material_id": mid, "qty": 1}])
    assert blocked.status_code == 403 and blocked.headers.get("X-Auth-Policy") == "denied"
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 200


# --------------------------------------------------------------------------- #
# 수량 검사
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value,unit,ok", [
    (1.5, "장", True), (1, "장", True), (0.5, "장", True), (1.3, "장", False), (0.25, "장", False),
    (3, "개", True), (2.5, "개", False), (2, "롤", True), (1.5, "통", False),
    (2.3, "m", True), (2.35, "m", False),
    (0, "장", False), (-1, "장", False), ("abc", "장", False), (True, "장", False), (None, "장", False), ("NaN", "장", False),
    (100000, "개", False),
])
def test_qty_rules(value, unit, ok):
    if ok:
        assert clean_qty(value, unit) > 0
    else:
        with pytest.raises(MaterialRefusal):
            clean_qty(value, unit)


def test_bad_qty_is_400_and_saves_nothing(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person("김재단"))
    for bad in (1.3, 0, -2, "많이"):
        resp = put(client, order_id, ident, [{"material_id": mid, "qty": bad}])
        assert resp.status_code == 400, bad
    assert uses(order_id) == [] and events(order_id) == []


# --------------------------------------------------------------------------- #
# 한 장 저장 · 합치기 · 스냅샷
# --------------------------------------------------------------------------- #
def test_save_snapshots_name_and_merges_same_material_and_model(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mdf, pb = _material("18T MDF"), _material("15T PB", order=20)
    _login(client, _person("김재단"))
    lines = [{"material_id": mdf, "qty": 2}, {"material_id": pb, "qty": 1.5}, {"material_id": mdf, "qty": 3},
             {"material_id": mdf, "qty": 1, "model_no": "A-1"}]
    resp = put(client, order_id, ident, lines)
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    rows = uses(order_id, ident)
    assert [(r.material_name, r.model_no, float(r.qty), r.unit, r.category) for r in rows] == [
        ("18T MDF", None, 5.0, "장", "BOARD"), ("15T PB", None, 1.5, "장", "BOARD"), ("18T MDF", "A-1", 1.0, "장", "BOARD")]
    assert all(r.factory == 1 and r.updated_by_name == "김재단" and r.drawing_key for r in rows)
    data = resp.get_json()["data"]
    assert data["changed"] is True and data["done"] == 1 and data["total"] == 2
    sheet = data["sheets"][0]
    assert sheet["ident"] == ident and sheet["state"] == "FILLED" and len(sheet["lines"]) == 3
    assert data["sheets"][1]["state"] == "EMPTY"


def test_renaming_material_keeps_old_record_name(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material("18T MDF")
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 2}]).status_code == 200
    row = db_session.get(ProductionMaterial, mid)
    got = client.get(f"{LIST}")
    stamp = next(m for m in got.get_json()["data"]["materials"] if m["id"] == mid)["updated_at"]
    assert client.patch(f"{LIST}/{mid}", json={"name": "18T 엠디에프", "updated_at": stamp}).status_code == 200
    assert uses(order_id)[0].material_name == "18T MDF"  # 옛 기록은 그대로
    # 같은 자재를 이 장에 다시 저장해도 옛 이름 스냅샷을 쓴다
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 4}]).status_code == 200
    assert [(r.material_name, float(r.qty)) for r in uses(order_id)] == [("18T MDF", 4.0)]
    # 새 장에 넣으면 새 이름
    other = _idents(order_id)[1]
    assert put(client, order_id, other, [{"material_id": mid, "qty": 1}]).status_code == 200
    assert uses(order_id, other)[0].material_name == "18T 엠디에프"
    assert row is not None


def test_free_text_line_has_no_material_and_etc_category(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    _login(client, _person("김재단"))
    resp = put(client, order_id, ident, [{"name": "  접착   제  ", "unit": "통", "qty": 2}])
    assert resp.status_code == 200
    row = uses(order_id)[0]
    assert (row.material_id, row.material_name, row.category, row.unit, float(row.qty)) == (None, "접착 제", "ETC", "통", 2.0)
    bad = put(client, order_id, ident, [{"name": "접착제", "unit": "상자", "qty": 2}])
    assert bad.status_code == 400 and code(bad) == "BAD_UNIT"
    assert len(uses(order_id)) == 1  # 되감김


def test_inactive_material_cannot_be_added_but_kept_line_stays(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material("옛 합판")
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 200
    db_session.get(ProductionMaterial, mid).active = False
    db_session.commit()
    # 이 장에 이미 있던 자재를 다시 저장하는 것은 된다(옛 줄 유지)
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 2}]).status_code == 200
    # 다른 장에 새로 넣는 것은 막는다
    resp = put(client, order_id, _idents(order_id)[1], [{"material_id": mid, "qty": 1}])
    assert resp.status_code == 409 and code(resp) == "MATERIAL_OFF"


def test_unknown_material_is_404(client, switch_on):
    order_id = _order()
    _login(client, _person("김재단"))
    resp = put(client, order_id, _idents(order_id)[0], [{"material_id": 987654, "qty": 1}])
    assert resp.status_code == 404 and uses(order_id) == []


def test_unknown_or_dropped_ident_is_409(client, switch_on):
    order_id = _order()
    mid = _material()
    _login(client, _person("김재단"))
    for ident in ("sheet:nope", "file:orders/x/none.png"):
        resp = put(client, order_id, ident, [{"material_id": mid, "qty": 1}])
        assert resp.status_code == 409 and code(resp) == "DRAWING_NOT_CURRENT", ident
    assert uses(order_id) == []


def test_order_not_found_or_deleted_is_404(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person("김재단"))
    assert put(client, 99999999, ident, [{"material_id": mid, "qty": 1}]).status_code == 404
    db_session.get(Order, order_id).status = "DELETED"
    db_session.commit()
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 404
    assert client.get(f"/api/orders/{order_id}/production/materials").status_code == 404


def test_too_many_lines_and_bad_shapes(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    _login(client, _person("김재단"))
    many = [{"name": f"자재{i}", "unit": "개", "qty": 1} for i in range(61)]
    assert code(put(client, order_id, ident, many)) == "TOO_MANY_LINES"
    assert client.put(sheet_url(order_id, ident), json={"lines": "x"}).status_code == 400
    assert client.put(sheet_url(order_id, ident), data="not json", content_type="application/json").status_code == 400
    assert put(client, order_id, ident, ["문자열"]).status_code == 400


def test_file_ident_with_slashes_routes(client, switch_on):
    """주소 글로 바꾼 ``file:<key>`` 열쇠(슬래시 · 콜론 포함)도 한 장으로 닿는다."""
    from urllib.parse import quote
    order = _order(1)
    db_session.expire_all()
    sd = dict(db_session.get(Order, order).structured_data)
    key = sd["drawing_current_files"][0]["key"]
    sd["drawing_current_files"] = [{"key": key, "filename": "a.png"}]
    db_session.get(Order, order).structured_data = sd
    db_session.commit()
    ident = f"file:{key}"
    assert _idents(order) == [ident]
    _login(client, _person("김재단"))
    resp = client.put(sheet_url(order, quote(ident, safe="")), json={"lines": [{"name": "합판", "unit": "장", "qty": 1}], "none": False})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    assert uses(order)[0].drawing_ident == ident


# --------------------------------------------------------------------------- #
# 없음 표지 · 다시 저장 · 이벤트
# --------------------------------------------------------------------------- #
def test_none_marker_replaces_lines_and_lines_replace_marker(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 2}]).status_code == 200
    resp = put(client, order_id, ident, [{"material_id": mid, "qty": 9}], none=True)  # 보낸 줄은 무시
    assert resp.status_code == 200
    assert uses(order_id) == []
    marks = db_session.query(ProductionMaterialNone).filter_by(order_id=order_id).all()
    assert [(m.drawing_ident, m.by_name) for m in marks] == [(ident, "김재단")]
    sheet = resp.get_json()["data"]["sheets"][0]
    assert sheet["state"] == "NONE" and sheet["none"]["by_name"] == "김재단" and sheet["lines"] == []
    assert resp.get_json()["data"]["done"] == 1
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 200
    db_session.expire_all()
    assert db_session.query(ProductionMaterialNone).filter_by(order_id=order_id).count() == 0
    assert len(uses(order_id)) == 1
    assert put(client, order_id, ident, []).status_code == 200  # 비우기
    assert uses(order_id) == []
    state = client.get(f"/api/orders/{order_id}/production/materials").get_json()["data"]
    assert state["sheets"][0]["state"] == "EMPTY" and state["done"] == 0


def test_event_audit_text_and_no_event_when_nothing_changed(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[1]
    mdf, pb, glue = _material("18T MDF"), _material("15T PB", order=20), _material("접착제", unit="통", category="ETC", order=30)
    _login(client, _person("김재단"))
    lines = [{"material_id": mdf, "qty": 5}, {"material_id": pb, "qty": 1.5}, {"material_id": glue, "qty": 2}]
    assert put(client, order_id, ident, lines).status_code == 200
    ev = events(order_id)
    assert len(ev) == 1 and ev[0].payload["text"] == "도면 2 · 18T MDF 5장 외 2" and ev[0].payload["count"] == 3
    assert ev[0].created_by_user_id is not None
    log = db_session.query(SecurityLog).filter_by(action="PRODUCTION_MATERIAL_SAVED", target_id=order_id).one()
    assert "도면 2" in log.message
    assert put(client, order_id, ident, list(reversed(lines))).status_code == 200  # 같은 내용 — 차례만 다름
    assert len(events(order_id)) == 1
    assert put(client, order_id, ident, [], none=True).status_code == 200
    assert events(order_id)[-1].payload["text"] == "도면 2 · 자재 없음" and len(events(order_id)) == 2
    assert put(client, order_id, ident, []).status_code == 200
    assert events(order_id)[-1].payload["text"] == "도면 2 · 비움"


def test_save_never_touches_structured_data(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    db_session.expire_all()
    before = (db_session.get(Order, order_id).structured_data, db_session.get(Order, order_id).mutation_version)
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 200
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    assert (order.structured_data, order.mutation_version) == before


def test_changed_drawing_is_flagged_when_key_differs(client, switch_on):
    order_id = _order()
    ident = _idents(order_id)[0]
    mid = _material()
    _login(client, _person("김재단"))
    assert put(client, order_id, ident, [{"material_id": mid, "qty": 1}]).status_code == 200
    state = client.get(f"/api/orders/{order_id}/production/materials").get_json()["data"]
    assert state["sheets"][0]["changed"] is False
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    files = [dict(f) for f in sd["drawing_current_files"]]
    files[0]["key"] = files[0]["key"].replace(".png", "-v2.png")  # 같은 시트 신원, 새 파일
    sd["drawing_current_files"] = files
    order.structured_data = sd
    db_session.commit()
    state = client.get(f"/api/orders/{order_id}/production/materials").get_json()["data"]
    assert state["sheets"][0]["ident"] == ident and state["sheets"][0]["changed"] is True
    assert state["sheets"][1]["changed"] is False


# --------------------------------------------------------------------------- #
# 옛 save_sheet 와 새 save_sheet 가 같은 답 · 같은 저장을 남기는가
# --------------------------------------------------------------------------- #
def test_old_and_new_save_sheet_answer_and_store_the_same(app, switch_on):
    worker, mate, outsider = _person("김재단"), _person("박재단"), _person("이영업", team="SALES")
    mdf, off = _material(), _material("단종 판", active=False)
    old_id = _order()
    new_id = _twin(old_id)
    first, second = _idents(old_id)
    assert _idents(new_id) == [first, second]
    steps = [
        (worker, first, [{"material_id": mdf, "qty": 2}, {"name": " 새  경첩 ", "unit": "개", "qty": "3", "model_no": "H-1"}], False),
        (worker, first, [{"material_id": mdf, "qty": 2}, {"name": "새 경첩", "unit": "개", "qty": 3, "model_no": "H-1"}], False),
        (worker, first, [{"material_id": mdf, "qty": 1}, {"material_id": mdf, "qty": 1.5}], None),
        (worker, second, None, True),
        (worker, second, None, True),
        (worker, second, [{"material_id": mdf, "qty": 1}], True),
        (worker, second, [{"material_id": mdf, "qty": 4}], False),
        (worker, f" {second} ", [], False),
        (worker, second, None, None),
        (worker, first, [{"material_id": off, "qty": 1}], False),
        (worker, first, [{"material_id": 987654, "qty": 1}], False),
        (worker, first, [{"material_id": mdf, "qty": 0}], False),
        (worker, first, [{"name": "", "unit": "장", "qty": 1}], False),
        (worker, first, ["글"], False),
        (worker, first, [{"name": f"자재 {n}", "unit": "장", "qty": 1} for n in range(200)], False),
        (worker, first, {"material_id": mdf}, False),
        (worker, first, [], "예"),
        (worker, "", [], False),
        (worker, None, [], False),
        (worker, "sheet:없는 장", [], False),
        # 목록 번호가 비었거나 숫자가 아닌 줄, 켜 둔 자재와 이름이 같은 줄, 크고 작은 글자만 다른 줄
        (worker, second, [{"material_id": "", "name": "18t mdf", "unit": "개", "qty": 1}, {"material_id": mdf, "qty": 1}], False),
        *((worker, second, [{"material_id": wrong, "qty": 1}], False) for wrong in (True, "글자", str(mdf), 1.0, [mdf])),
        (worker, second, [{"name": "Hinge", "unit": "개", "qty": 1, "model_no": "a-1"}, {"name": "hinge", "unit": "개", "qty": 2, "model_no": "A-1"},
                          {"name": "HINGE", "unit": "장", "qty": 1}, {"name": "단종 판", "unit": "장", "qty": 1}], False),
        (worker, first, [{"material_id": mdf, "qty": 7, "model_no": " z-9 "}, {"material_id": mdf, "qty": 1, "model_no": "Z-9"}], False),
        # 모델 번호만 바꾼 줄도 새로 저장하고, 다른 사람이 수량을 고쳐도 처음 넣은 사람은 그대로 둔다
        (worker, first, [{"material_id": mdf, "qty": 8, "model_no": "z-8"}, {"name": "못", "unit": "개", "qty": 1}], False),
        (mate, first, [{"material_id": mdf, "qty": 9, "model_no": "z-8"}, {"name": "못", "unit": "개", "qty": 2}], False),
        (mate, first, [{"name": "18T MDF", "unit": "장", "qty": 9, "model_no": "z-7"}], False),
        (outsider, first, [], False),
    ]
    seen = set()
    for number, (person, ident, lines, none) in enumerate(steps):
        old = _run_save(old_write, person, old_id, ident, deepcopy(lines), none)
        new = _run_save(new_write, person, new_id, ident, deepcopy(lines), none)
        assert new == old, number
        assert _saved(new_id) == _saved(old_id), number
        seen.add(old[-1] if old[0] == "저장" else old[1])
    assert {True, False, "MATERIAL_OFF", "NOT_FOUND", "BAD_REQUEST", "TOO_MANY_LINES", "DRAWING_NOT_CURRENT", "FORBIDDEN"} <= seen
    assert _run_save(new_write, worker, 987654, first, [], False) == _run_save(old_write, worker, 987654, first, [], False)
    assert _saved(old_id)["events"] and _saved(old_id)["logs"]


def test_new_save_keeps_when_a_line_was_first_written(app, switch_on):
    """수량만 고친 줄은 처음 넣은 때가 그대로고, 고친 때만 새로 적힌다. 모델 번호가 다르면 새 줄이다."""
    worker, mdf, order_id = _person("김재단"), _material(), _order()
    ident = _idents(order_id)[0]

    def saved(qty: int, model: str) -> tuple:
        fresh_tick()
        answer = _run_save(new_write, worker, order_id, ident, [{"material_id": mdf, "qty": qty, "model_no": model}], False)
        assert answer[0] == "저장"
        row = uses(order_id)[0]
        return row.created_at, row.updated_at

    first, again, other = saved(1, "z-1"), saved(2, "z-1"), saved(2, "z-2")
    assert again[0] == first[0] and again[1] > first[1]
    assert other[0] > first[0]
