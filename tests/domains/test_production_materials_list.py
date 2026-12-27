"""생산 자재 — 자재 목록 손질 · 카드 칸 · 마이그레이션(SQLite 레인).

한 장 저장 · 문 · 스위치는 ``test_production_materials.py``(같은 준비물을 가져다 쓴다). PG 왕복은 ``tests/postgres/test_production_materials_pg.py``.
되돌리면 실패: 이름 겹침 허용 · 낡은 확인표로 덮어씀 · 순서 바꾸기가 다른 사람 확인표를 깨뜨림 · 카드 칸 쿼리가 주문 수만큼 늘어남.
"""
from __future__ import annotations

import pytest  # noqa: F401

from db import db_session
from foms.areas.production_base.service.materials import material_progress_by_order as new_progress
from foms.services.production.materials import material_progress_by_order
from models import Order, ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse
from tests.domains.test_production_materials import (  # noqa: F401 — fixture 는 이름으로 불려 온다
    LIST,
    _login,
    _material,
    _order,
    _person,
    _idents,
    _switch_off_by_default,
    code,
    put,
    switch_on,
    uses,
)
from tests.support.query_count import count_queries

# --------------------------------------------------------------------------- #
# 자재 목록 — 만들기 · 고치기 · 순서 · 이름 겹침
# --------------------------------------------------------------------------- #
def test_create_and_name_collision(client, switch_on):
    _login(client, _person("김재단"))
    resp = client.post(LIST, json={"name": " 18T   MDF ", "unit": "장", "category": "BOARD", "models": ["A", "A", "B"]})
    assert resp.status_code == 200, resp.get_data(as_text=True)[:300]
    made = resp.get_json()["data"]["material"]
    assert made["name"] == "18T MDF" and made["models"] == ["A", "B"] and made["active"] is True and made["updated_by_name"] == "김재단"
    dup = client.post(LIST, json={"name": "18t mdf", "unit": "장"})
    assert dup.status_code == 409 and code(dup) == "NAME_DUPLICATE"
    assert client.post(LIST, json={"name": "", "unit": "장"}).status_code == 400
    assert client.post(LIST, json={"name": "가" * 41, "unit": "장"}).status_code == 400
    assert client.post(LIST, json={"name": "새것", "unit": "상자"}).status_code == 400
    assert client.post(LIST, json={"name": "새것", "unit": "장", "category": "XX"}).status_code == 400
    assert db_session.query(ProductionMaterial).count() == 1


def test_patch_needs_matching_updated_at_else_409(client, switch_on):
    mid = _material("15T PB")
    _login(client, _person("김재단"))
    stamp = client.get(LIST).get_json()["data"]["materials"][0]["updated_at"]
    assert stamp
    ok = client.patch(f"{LIST}/{mid}", json={"pinned": False, "updated_at": stamp})
    assert ok.status_code == 200 and ok.get_json()["data"]["material"]["pinned"] is False
    stale = client.patch(f"{LIST}/{mid}", json={"name": "낡은 고침", "updated_at": stamp})  # 같은 확인표를 또 씀
    assert stale.status_code == 409 and code(stale) == "MATERIAL_CHANGED"
    assert db_session.get(ProductionMaterial, mid).name == "15T PB"
    missing = client.patch(f"{LIST}/987654", json={"updated_at": stamp})
    assert missing.status_code == 404


def test_patch_rename_collision_and_reactivation_collision(client, switch_on):
    a, b = _material("18T MDF"), _material("15T PB", order=20)
    old = _material("옛 합판", active=False, order=30)
    _login(client, _person("김재단"))
    rows = {m["id"]: m for m in client.get(LIST).get_json()["data"]["materials"]}
    dup = client.patch(f"{LIST}/{b}", json={"name": "18t mdf", "updated_at": rows[b]["updated_at"]})
    assert dup.status_code == 409 and code(dup) == "NAME_DUPLICATE"
    db_session.add(ProductionMaterial(name="옛합판", category="ETC", unit="장", models=[], pinned=False, active=True, sort_order=40))
    db_session.commit()
    again = client.patch(f"{LIST}/{old}", json={"active": True, "updated_at": rows[old]["updated_at"]})
    assert again.status_code == 409 and code(again) == "NAME_DUPLICATE"  # 다시 켜면 이름이 겹침
    assert a


def test_reorder_moves_ids_to_front_and_keeps_tokens(client, switch_on):
    a, b, c = _material("가", order=10), _material("나", order=20), _material("다", order=30)
    _login(client, _person("김재단"))
    before = {m["id"]: m["updated_at"] for m in client.get(LIST).get_json()["data"]["materials"]}
    resp = client.post(f"{LIST}/reorder", json={"ids": [c, a]})
    assert resp.status_code == 200
    got = resp.get_json()["data"]["materials"]
    assert [m["id"] for m in got] == [c, a, b]
    assert {m["id"]: m["updated_at"] for m in got} == before  # 고치는 사람의 확인표는 그대로
    assert client.post(f"{LIST}/reorder", json={"ids": [c, c]}).status_code == 400
    assert client.post(f"{LIST}/reorder", json={"ids": [987654]}).status_code == 404
    assert client.post(f"{LIST}/reorder", json={"ids": "x"}).status_code == 400


def test_free_names_groups_and_promote_links_old_rows(client, switch_on):
    o1, o2 = _order(1), _order(1)
    _login(client, _person("김재단"))
    for oid in (o1, o2):
        assert put(client, oid, _idents(oid)[0], [{"name": "접착제", "unit": "통", "qty": 1}]).status_code == 200
    assert put(client, o1, _idents(o1)[0], [{"name": "접착제", "unit": "통", "qty": 1}, {"name": "실리콘", "unit": "개", "qty": 3}]).status_code == 200
    names = client.get(f"{LIST}/free-names").get_json()["data"]["names"]
    top = {n["name"]: n for n in names}
    assert top["접착제"]["count"] == 2 and top["접착제"]["orders"] == 2 and top["실리콘"]["count"] == 1
    assert names[0]["name"] == "접착제"
    done = client.post(f"{LIST}/promote", json={"name": "접착제", "unit": "통", "category": "ETC"})
    assert done.status_code == 200, done.get_data(as_text=True)[:300]
    data = done.get_json()["data"]
    assert data["created"] is True and data["linked"] == 2 and data["material"]["name"] == "접착제"
    assert {r.material_id for r in uses(o1) + uses(o2) if r.material_name == "접착제"} == {data["material"]["id"]}
    assert "접착제" not in {n["name"] for n in client.get(f"{LIST}/free-names").get_json()["data"]["names"]}
    gone = client.post(f"{LIST}/promote", json={"name": "없는이름", "unit": "개"})
    assert gone.status_code == 404
    again = client.post(f"{LIST}/promote", json={"name": "실리콘", "unit": "롤"})  # 단위가 다르면 기록이 없다
    assert again.status_code == 404


def test_list_puts_switched_off_materials_at_the_bottom_and_reorder_keeps_them_there(client, switch_on):
    a, b = _material("가", order=10), _material("나", order=20, active=False)
    c, d = _material("다", order=30), _material("라", order=40)
    _login(client, _person("김재단"))
    assert [m["id"] for m in client.get(LIST).get_json()["data"]["materials"]] == [a, c, d, b]  # 끈 "나"는 순서 20이어도 맨 아래
    got = client.post(f"{LIST}/reorder", json={"ids": [d, a, c, b]}).get_json()["data"]["materials"]
    assert [m["id"] for m in got] == [d, a, c, b] and got[-1]["active"] is False
    ids = [m["id"] for m in client.post(f"{LIST}/reorder", json={"ids": [c]}).get_json()["data"]["materials"]]
    assert ids == [c, d, a, b]  # 안 보낸 줄은 옛 차례(켜진 것 먼저)


def test_free_names_tell_who_wrote_last(client, switch_on):
    o1, o2 = _order(1), _order(1)
    _login(client, _person("이진우"))
    assert put(client, o1, _idents(o1)[0], [{"name": "접착제", "unit": "통", "qty": 1}]).status_code == 200
    first = {n["name"]: n for n in client.get(f"{LIST}/free-names").get_json()["data"]["names"]}["접착제"]
    assert first["last_by_name"] == "이진우" and first["last_at"]
    _login(client, _person("박공장"))
    assert put(client, o2, _idents(o2)[0], [{"name": " 접착제 ", "unit": "통", "qty": 2}, {"name": "실리콘", "unit": "개", "qty": 1}]).status_code == 200
    got = {n["name"]: n for n in client.get(f"{LIST}/free-names").get_json()["data"]["names"]}
    assert got["접착제"]["count"] == 2 and got["접착제"]["last_by_name"] == "박공장"  # 같은 이름 묶음에서 가장 나중에 적은 사람
    assert got["실리콘"]["last_by_name"] == "박공장"


def test_promote_name_clash_with_other_unit_is_409(client, switch_on):
    oid = _order(1)
    _login(client, _person("김재단"))
    assert put(client, oid, _idents(oid)[0], [{"name": "접착제", "unit": "통", "qty": 1}]).status_code == 200  # 목록에 만들기 전에 적은 줄
    _material("접착제", unit="장", category="ETC")
    resp = client.post(f"{LIST}/promote", json={"name": "접착제", "unit": "통"})
    assert resp.status_code == 409 and code(resp) == "NAME_DUPLICATE"


def test_promote_links_to_existing_same_name_same_unit(client, switch_on):
    oid = _order(1)
    _login(client, _person("김재단"))
    assert put(client, oid, _idents(oid)[0], [{"name": "접착제", "unit": "통", "qty": 1}]).status_code == 200  # 목록에 만들기 전에 적은 줄
    mid = _material("접착제", unit="통", category="ETC")
    resp = client.post(f"{LIST}/promote", json={"name": "접착제", "unit": "통"})
    assert resp.status_code == 200
    body = resp.get_json()["data"]
    assert body["material"]["id"] == mid and body["created"] is False
    assert db_session.query(ProductionMaterial).count() == 1


# --------------------------------------------------------------------------- #
# 카드 칸 — material_progress_by_order(쿼리 1)
# --------------------------------------------------------------------------- #
def _seed_progress(client) -> tuple[int, int]:
    mdf, pb, glue = _material("18T MDF"), _material("15T PB", order=20), _material("접착제", unit="통", category="ETC", order=30)
    full, empty = _order(3), _order(2)
    ids = _idents(full)
    assert put(client, full, ids[0], [{"material_id": mdf, "qty": 4}, {"material_id": pb, "qty": 1}, {"material_id": glue, "qty": 9}]).status_code == 200
    assert put(client, full, ids[1], [{"material_id": mdf, "qty": 2}, {"material_id": pb, "qty": 3}]).status_code == 200
    assert put(client, full, ids[2], [], none=True).status_code == 200
    return full, empty


def test_card_progress_values(client, switch_on):
    _login(client, _person("김재단"))
    full, empty = _seed_progress(client)
    db_session.expire_all()
    orders = [db_session.get(Order, full), db_session.get(Order, empty)]
    result = material_progress_by_order(db_session, orders)
    assert result[full] == {"done": 3, "total": 3, "summary": "18T MDF 6 · 15T PB 4"}  # 판재만(접착제는 뺌), 많이 쓴 차례
    assert result[empty] == {"done": 0, "total": 2, "summary": ""}


def test_card_progress_does_not_count_dropped_sheet_in_done_but_in_summary(client, switch_on):
    _login(client, _person("김재단"))
    mdf = _material("18T MDF")
    oid = _order(2)
    ids = _idents(oid)
    assert put(client, oid, ids[0], [{"material_id": mdf, "qty": 3}]).status_code == 200
    assert put(client, oid, ids[1], [{"material_id": mdf, "qty": 2}]).status_code == 200
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["drawing_current_files"] = sd["drawing_current_files"][:1]  # 두 번째 도면이 빠짐
    order.structured_data = sd
    db_session.commit()
    db_session.expire_all()
    result = material_progress_by_order(db_session, [db_session.get(Order, oid)])
    assert result[oid] == {"done": 1, "total": 1, "summary": "18T MDF 5"}


def test_card_progress_is_exactly_one_query_whatever_the_order_count(client, switch_on):
    _login(client, _person("김재단"))
    full, empty = _seed_progress(client)
    extra = [_order(2) for _ in range(6)]
    db_session.expire_all()
    small = [db_session.get(Order, full)]
    big = [db_session.get(Order, i) for i in [full, empty, *extra]]
    _res, n_small = count_queries(lambda: material_progress_by_order(db_session, small))
    _res, n_big = count_queries(lambda: material_progress_by_order(db_session, big))
    assert n_small == 1 and n_big == 1
    _res, n_none = count_queries(lambda: material_progress_by_order(db_session, []))
    assert n_none == 0


# --------------------------------------------------------------------------- #
# 마이그레이션 prodmat_00(SQLite 왕복 — PG 는 tests/postgres)
# --------------------------------------------------------------------------- #
def _migration():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "prodmat_00_production_materials.py"
    spec = importlib.util.spec_from_file_location("prodmat_00_unit", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_hangs_on_askind_and_stays_single_head():
    from pathlib import Path

    from alembic.config import Config
    from alembic.script import ScriptDirectory

    module = _migration()
    assert (module.revision, module.down_revision) == ("prodmat_00", "notiffacts_01")
    script = ScriptDirectory.from_config(Config(str(Path(__file__).resolve().parents[2] / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1
    assert "prodmat_00" in {r.revision for r in script.iterate_revisions(heads[0], "base")}


def test_migration_round_trip_on_sqlite():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, inspect, text

    from db import Base

    module = _migration()
    engine = create_engine("sqlite://")
    tables = (ProductionMaterial, ProductionMaterialUse, ProductionMaterialNone)
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        for name in ("users", "orders"):
            Base.metadata.tables[name].create(conn)
        module.upgrade()
        for model in tables:
            assert {c["name"] for c in inspect(conn).get_columns(model.__tablename__)} == {c.name for c in model.__table__.columns}
        seeds = conn.execute(text("SELECT name, category, unit, pinned, active FROM production_materials ORDER BY sort_order")).all()
        assert [tuple(r[:3]) for r in seeds] == [("18T MDF", "BOARD", "장"), ("15T PB", "BOARD", "장"), ("18T PB", "BOARD", "장"),
                                                 ("2.7 MDF", "BOARD", "장"), ("기타", "ETC", "장")]
        assert all(r[3] and r[4] for r in seeds)
        module.downgrade()
        assert not {m.__tablename__ for m in tables} & set(inspect(conn).get_table_names())


def test_hard_delete_retention_covers_the_new_tables():
    from foms.services.orders.delete_retention import _assert_fk_coverage, _referring_fks

    referring = _referring_fks()
    assert ("production_material_uses", "order_id", "CASCADE") in referring
    assert ("production_material_none", "order_id", "CASCADE") in referring
    _assert_fk_coverage()


def test_new_code_fills_the_card_the_same(client, switch_on):
    """새 코드의 자재 칸은 주문을 객체로 넘기든 번호로 넘기든, 날짜를 나눴든 옛 코드와 값도 쿼리 수도 같다."""
    _login(client, _person("김재단"))
    full, empty = _seed_progress(client)
    db_session.expire_all()
    orders = [db_session.get(Order, full), db_session.get(Order, empty)]
    keys = [f["key"] for f in orders[0].structured_data["drawing_current_files"]]
    days = {full: {"2026-12-01": keys[:1], "2026-12-02": keys[1:]}}
    for given, split in ((orders, None), (orders, days), ([full, empty], None), ([orders[1], full], days), ([], None)):
        old, old_count = count_queries(lambda: material_progress_by_order(db_session, given, split))  # noqa: B023 — 그 자리에서 바로 부른다.
        new, new_count = count_queries(lambda: new_progress(db_session, given, split))  # noqa: B023 — 그 자리에서 바로 부른다.
        assert new == old and list(new) == list(old)
        assert new_count == old_count
