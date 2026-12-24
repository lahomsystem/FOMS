"""생산 자재 입력 — 검토에서 나온 고침 시험(지문에 도면 key · 대소문자 합치기 · 직접 적은 이름 → 목록 자재 · 목록 한 번 읽기).

되돌리면 실패: 도면이 바뀐 뒤 같은 수량으로 다시 저장해도 '도면 바뀜' 배지가 남음(자재 없음 표지도 같음) · 모델 번호 `a` 와 `A` 가 두 줄로 갈림 ·
직접 적은 이름이 목록 이름과 같은데 목록 자재로 안 들어감 · 줄마다 자재 목록을 따로 읽음.
대조군: 도면이 안 바뀌면 다시 저장해도 이벤트가 안 남음 · 꺼 둔 자재와 이름이 같은 줄은 직접 적은 줄로 남음.
"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import event

from db import db_session
from models import Order, ProductionMaterial, ProductionMaterialNone
from tests.domains.test_production_materials import (  # noqa: F401 — fixture · 도우미
    _idents, _login, _material, _order, _person, _switch_off_by_default, events, put, switch_on, uses,
)
from tests.support.css_media_blocks import media_blocks


def _bump_key(order_id: int) -> None:
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    files = [dict(f) for f in sd["drawing_current_files"]]
    files[0]["key"] = files[0]["key"].replace(".png", "-v2.png")
    sd["drawing_current_files"] = files
    order.structured_data = sd
    db_session.commit()


def _badge(resp) -> bool:
    return resp.get_json()["data"]["sheets"][0]["changed"]


def test_resave_after_drawing_change_clears_badge_and_rewrites_key(client, switch_on):
    oid = _order()
    ident, mid = _idents(oid)[0], _material()
    _login(client, _person("김재단"))
    assert put(client, oid, ident, [{"material_id": mid, "qty": 1}]).status_code == 200
    _bump_key(oid)
    resp = put(client, oid, ident, [{"material_id": mid, "qty": 1}])
    assert resp.status_code == 200 and _badge(resp) is False
    assert resp.get_json()["data"]["changed"] is True and uses(oid, ident)[0].drawing_key.endswith("-v2.png")


def test_none_mark_resave_after_drawing_change_clears_badge(client, switch_on):
    oid = _order()
    ident = _idents(oid)[0]
    _login(client, _person("김재단"))
    assert put(client, oid, ident, none=True).status_code == 200
    _bump_key(oid)
    resp = put(client, oid, ident, none=True)
    assert _badge(resp) is False
    db_session.expire_all()
    assert db_session.get(ProductionMaterialNone, (oid, ident)).drawing_key.endswith("-v2.png")


def test_resave_same_drawing_still_writes_nothing(client, switch_on):
    oid = _order()
    ident, mid = _idents(oid)[0], _material()
    _login(client, _person("김재단"))
    put(client, oid, ident, [{"material_id": mid, "qty": 1}])
    count = len(events(oid))
    resp = put(client, oid, ident, [{"material_id": mid, "qty": 1}])
    assert resp.get_json()["data"]["changed"] is False and len(events(oid)) == count


def test_empty_save_on_empty_sheet_writes_nothing(client, switch_on):
    oid = _order()
    ident = _idents(oid)[0]
    _login(client, _person("김재단"))
    assert put(client, oid, ident, []).get_json()["data"]["changed"] is False
    assert events(oid) == []


def test_model_numbers_merge_ignoring_case_and_spaces(client, switch_on):
    oid = _order()
    ident, mid = _idents(oid)[0], _material()
    _login(client, _person("김재단"))
    put(client, oid, ident, [{"material_id": mid, "qty": 1, "model_no": "AB-1"}, {"material_id": mid, "qty": 2, "model_no": " ab-1 "}])
    rows = uses(oid, ident)
    assert len(rows) == 1 and float(rows[0].qty) == 3 and rows[0].model_no == "AB-1"


def test_typed_name_equal_to_list_name_becomes_the_listed_material(client, switch_on):
    oid = _order()
    ident, mid = _idents(oid)[0], _material("18T MDF", unit="장", category="BOARD")
    _login(client, _person("김재단"))
    put(client, oid, ident, [{"name": " 18t  mdf ", "unit": "개", "qty": 2}, {"material_id": mid, "qty": 1}])
    rows = uses(oid, ident)
    assert len(rows) == 1 and rows[0].material_id == mid and rows[0].unit == "장" and rows[0].category == "BOARD"
    assert rows[0].material_name == "18T MDF" and float(rows[0].qty) == 3


def test_typed_name_equal_to_a_switched_off_material_stays_free(client, switch_on):
    oid = _order()
    ident = _idents(oid)[0]
    _material("옛 자재", active=False)
    _login(client, _person("김재단"))
    put(client, oid, ident, [{"name": "옛 자재", "unit": "개", "qty": 2}])
    rows = uses(oid, ident)
    assert len(rows) == 1 and rows[0].material_id is None and rows[0].unit == "개"


def test_catalog_is_read_once_for_many_lines(client, switch_on):
    oid = _order()
    ident = _idents(oid)[0]
    ids = [_material(f"자재{n}", order=n) for n in range(6)]
    _login(client, _person("김재단"))
    seen: list[str] = []

    def spy(conn, cursor, statement, *args):
        if "production_materials " in statement.lower() and statement.lstrip().upper().startswith("SELECT"):
            seen.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", spy)
    try:
        resp = put(client, oid, ident, [{"material_id": m, "qty": 1} for m in ids] + [{"name": "직접", "unit": "개", "qty": 1}])
    finally:
        event.remove(engine, "before_cursor_execute", spy)
    assert resp.status_code == 200 and len(seen) == 1


def test_reorder_and_promote_leave_who_did_it_without_touching_updated_at(client, switch_on):
    from tests.domains.test_production_materials import LIST

    a, b = _material("가자재", order=10), _material("나자재", order=20)
    _login(client, _person("박반장"))
    db_session.expire_all()
    before = db_session.get(ProductionMaterial, a).updated_at
    assert client.post(f"{LIST}/reorder", json={"ids": [b, a]}).status_code == 200
    db_session.expire_all()
    row_a, row_b = db_session.get(ProductionMaterial, a), db_session.get(ProductionMaterial, b)
    assert row_a.updated_by_name == "박반장" and row_b.updated_by_name == "박반장" and row_a.updated_at == before
    oid = _order()
    ident = _idents(oid)[0]
    put(client, oid, ident, [{"name": "새 접착제", "unit": "통", "qty": 1}])
    done = client.post(f"{LIST}/promote", json={"name": "새 접착제", "unit": "통"})
    assert done.status_code == 200 and done.get_json()["data"]["created"] is True
    new_id = done.get_json()["data"]["material"]["id"]
    db_session.expire_all()
    assert db_session.get(ProductionMaterial, new_id).updated_by_name == "박반장"


def test_narrow_screen_modal_keeps_quantity_inside():
    """좁은 화면 자재 창 — 도면 목록이 위로 가고 수량 칸이 이름 옆에 남는다(2026-12-24 휴대폰에서 창 밖으로 잘려 수량을 못 넣음)."""
    css = Path("static/css/contexts/production/materials.css").read_text(encoding="utf-8")

    def value(body: str, selector: str, prop: str) -> str:
        rule = re.search(r"(?m)^\s*" + re.escape(selector) + r" \{([^}]*)\}", body)
        assert rule, selector
        return re.search(r"(?:^|;)\s*" + prop + r":\s*([^;]+)", rule.group(1)).group(1).strip()

    narrow = media_blocks(css, "@media (max-width: 899.98px) {")
    assert value(css, ".fmat .sbody", "grid-template-columns") == "300px 1fr"  # 대조군 — PC · 가로 태블릿은 목록이 왼쪽
    assert value(narrow, ".fmat .sbody", "grid-template-columns") == "minmax(0, 1fr)"
    assert value(narrow, ".fmat .mrow", "grid-template-columns") == "minmax(0, 1fr) auto"
    assert value(narrow, ".fmat .mrow .model", "grid-column") == "1 / -1"
    phone = media_blocks(css, "@media (max-width: 599.98px) {")
    widths = [int(value(phone, sel, "width").removesuffix("px")) for sel in (".fmat .step button", ".fmat .step .n")]
    assert 2 * widths[0] + widths[1] <= 180  # 폭 360px 휴대폰에서 이름 칸이 남는 크기
