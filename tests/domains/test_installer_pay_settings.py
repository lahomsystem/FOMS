"""설치 시공비 1-B — 표 셋 · 마이그레이션 왕복 · 설정 저장(설계서 docs/specs/2026-12-09-installer-pay_SPEC.md §5.2.1-5.2.3).

- 마이그레이션 ``instpay_00_installer_pay_tables``: 머리 하나 · SQLite 왕복 · 부분 유일 색인이 겹침을 막는다.
- 설정 ``foms.services.installer_pay.settings``: 처음 값(단가표 비어 있음 · 하부장 = 하프장) · 저장하면 version + 1 ·
  version 이 다르면 409 · 같은 계정을 두 기사님에게 붙이면 거절 · 음수 · 글자 단가 거절.
저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from db import Base, db_session
from foms.services.installer_pay import settings as ips
from foms.services.installer_pay.classify import find_category
from models import InstallerPayDistance, InstallerPayEntry, InstallerPayStatement, SystemSetting, User

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "instpay_00_installer_pay_tables.py"
TABLES = {"installer_pay_entries", "installer_pay_statements", "installer_pay_distances"}
_seq = 0


def _migration():
    spec = importlib.util.spec_from_file_location("instpay_00_unit", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# 마이그레이션
# --------------------------------------------------------------------------- #
def test_migration_is_the_single_head():
    module = _migration()
    assert module.revision == "instpay_00_installer_pay_tables"
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1 and module.revision in {r.revision for r in script.iterate_revisions(heads[0], "base")}
    assert len(module.revision) <= 32  # alembic_version.version_num 은 글자 32자


def test_migration_round_trip_on_sqlite():
    module = _migration()
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        for name in ("users", "orders"):
            Base.metadata.tables[name].create(conn)
        assert not TABLES & set(inspect(conn).get_table_names())
        module.upgrade()
        insp = inspect(conn)
        assert TABLES <= set(insp.get_table_names())
        entry_cols = {c["name"] for c in insp.get_columns("installer_pay_entries")}
        model_cols = {c.name for c in Base.metadata.tables["installer_pay_entries"].columns}
        assert entry_cols == model_cols
        for table in TABLES:
            assert ({c["name"] for c in insp.get_columns(table)}
                    == {c.name for c in Base.metadata.tables[table].columns})
        index_names = {i["name"] for i in insp.get_indexes("installer_pay_entries")}
        assert {"uq_installer_pay_entries_item_override", "uq_installer_pay_entries_day_override",
                "uq_installer_pay_entries_dismiss", "uq_installer_pay_entries_as_visit"} <= index_names
        module.downgrade()
        assert not TABLES & set(inspect(conn).get_table_names())
        module.upgrade()  # 다시 올려도 깨끗하다
        assert TABLES <= set(inspect(conn).get_table_names())


def test_models_match_migration_index_names():
    names = {i.name for i in InstallerPayEntry.__table__.indexes}
    assert {"uq_installer_pay_entries_item_override", "uq_installer_pay_entries_day_override",
            "uq_installer_pay_entries_dismiss", "uq_installer_pay_entries_as_visit"} <= names
    assert {c.name for c in InstallerPayStatement.__table__.constraints} >= {"uq_installer_pay_statements_month_worker"}
    assert {c.name for c in InstallerPayDistance.__table__.constraints} >= {"uq_installer_pay_distances_origin_address"}


def _entry(**kw) -> InstallerPayEntry:
    base = {"kind": "OVERRIDE", "work_date": date(2026, 1, 5), "worker_key": "w1", "created_by_user_id": 1, "amount": 0}
    base.update(kw)
    return InstallerPayEntry(**base)


def test_partial_unique_index_blocks_second_live_override_but_not_voided(app):
    uid = _make_user()
    first = _entry(override_target="FILL", created_by_user_id=uid)
    db_session.add(first)
    db_session.commit()
    db_session.add(_entry(override_target="FILL", created_by_user_id=uid))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    # 앞 행을 무효로 하면 같은 열쇠의 새 행이 들어간다(고쳐 쓰기 = 앞 행 무효 + 새 행).
    db_session.get(InstallerPayEntry, first.id).voided_at = date(2026, 1, 6)
    db_session.add(_entry(override_target="FILL", created_by_user_id=uid))
    db_session.commit()


def test_statement_month_worker_is_unique(app):
    db_session.add(InstallerPayStatement(month="2026-01", worker_key="w1", worker_name="가나다"))
    db_session.commit()
    db_session.add(InstallerPayStatement(month="2026-01", worker_key="w1", worker_name="가나다"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    db_session.add(InstallerPayStatement(month="2026-02", worker_key="w1", worker_name="가나다"))
    db_session.commit()


def test_distance_origin_address_is_unique_and_status_is_the_failure_kind(app):
    db_session.add(InstallerPayDistance(origin_key="o1", address_hash="a" * 64, distance_m=1000))
    db_session.commit()
    db_session.add(InstallerPayDistance(origin_key="o1", address_hash="a" * 64, distance_m=2000))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
    db_session.add(InstallerPayDistance(origin_key="o1", address_hash="b" * 64, distance_m=None, status="ROUTE_FAIL"))
    db_session.commit()
    db_session.add(InstallerPayDistance(origin_key="o1", address_hash="c" * 64, status="BOGUS"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


# --------------------------------------------------------------------------- #
# 설정
# --------------------------------------------------------------------------- #
def _make_user() -> int:
    global _seq
    _seq += 1
    user = User(username=f"instpay_{_seq}", password=generate_password_hash("Abcdef12"), role="STAFF",
                team="ACCOUNTING", name=f"경리{_seq}", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def _payload(**over) -> dict:
    data = {
        "price_versions": [{"effective_date": "2026-01-01", "rates": {"붙박이장": 111, "하프장": 77},
                            "extras": [{"key": "e1", "label": "추가", "unit_price": 5}],
                            "freight": {"free_km": 10, "base": 100, "step_km": 5, "step_pay": 50, "round_up_km": 3},
                            "as_items": [{"key": "a1", "label": "경첩", "amount": 9}]}],
        "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
        "workers": [{"name": "가나다", "aliases": ["가나"], "tax_type": "WITHHOLD_3_3", "user_id": None}],
        "origin": {"address": "어딘가", "lat": 37.5, "lng": 127.0},
    }
    data.update(over)
    return data


def test_defaults_have_no_prices_and_lower_cabinet_is_half(app):
    version, value = ips.load_settings(db_session)
    assert version == 0
    assert value["price_versions"] == [] and value["workers"] == []
    assert find_category("하부장 600", value["category_rules"]) == "하프장"
    assert ips.default_settings()["price_versions"] == []  # 단가 숫자는 코드에 없다
    assert db_session.query(SystemSetting).filter_by(setting_key=ips.SETTINGS_KEY).count() == 0  # 읽기만으로는 줄을 만들지 않는다


def test_save_creates_row_then_bumps_version(app):
    uid = _make_user()
    v1, saved = ips.save_settings(db_session, _payload(), base_version=0, actor_user_id=uid)
    db_session.commit()
    assert v1 == 1 and saved["price_versions"][0]["by_user_id"] == uid and saved["price_versions"][0]["at"]
    version, value = ips.load_settings(db_session)
    assert version == 1 and value["price_versions"][0]["rates"] == {"붙박이장": 111, "하프장": 77}
    assert value["workers"][0]["tax_type"] == "WITHHOLD_3_3"
    assert value["price_versions"][0]["freight"]["step_km"] == 5
    # 같은 묶음을 다시 저장하면 앞의 저장자 · 시각을 지킨다. 기사님만 바꿔도 version 은 오른다.
    other = _make_user()
    again = _payload(workers=[{"name": "가나다", "tax_type": "VAT_10"}])
    again["price_versions"] = list(value["price_versions"])
    v2, saved2 = ips.save_settings(db_session, again, base_version=1, actor_user_id=other)
    db_session.commit()
    assert v2 == 2 and saved2["price_versions"][0]["by_user_id"] == uid
    assert saved2["price_versions"][0]["at"] == value["price_versions"][0]["at"]
    assert db_session.query(SystemSetting).filter_by(setting_key=ips.SETTINGS_KEY).count() == 1


def test_stale_base_version_is_409_and_nothing_is_written(app):
    uid = _make_user()
    ips.save_settings(db_session, _payload(), base_version=0, actor_user_id=uid)
    db_session.commit()
    for stale in (0, 2, None, "abc"):
        with pytest.raises(ips.InstallerPaySettingsError) as exc:
            ips.save_settings(db_session, _payload(origin={"address": "바뀜"}), base_version=stale, actor_user_id=uid)
        assert exc.value.status == 409
    version, value = ips.load_settings(db_session)
    assert version == 1 and value["origin"]["address"] == "어딘가"


def test_same_account_on_two_installers_is_rejected(app):
    uid = _make_user()
    workers = [{"name": "가나다", "tax_type": "NONE", "user_id": uid}, {"name": "라마바", "tax_type": "NONE", "user_id": uid}]
    with pytest.raises(ips.InstallerPaySettingsError) as exc:
        ips.save_settings(db_session, _payload(workers=workers), base_version=0, actor_user_id=uid)
    assert exc.value.status == 400 and "같은 계정" in str(exc.value)
    workers[1]["user_id"] = _make_user()
    ips.save_settings(db_session, _payload(workers=workers), base_version=0, actor_user_id=uid)
    db_session.commit()
    assert [w["user_id"] for w in ips.load_settings(db_session)[1]["workers"]] == [workers[0]["user_id"], workers[1]["user_id"]]


def test_missing_account_and_unset_pay_type(app):
    uid = _make_user()
    with pytest.raises(ips.InstallerPaySettingsError):
        ips.save_settings(db_session, _payload(workers=[{"name": "가나다", "user_id": 987654}]),
                          base_version=0, actor_user_id=uid)
    # 지급 방식을 안 정해도 저장은 된다(명세서에서 '지급 방식 없음'으로 확인 필요가 된다).
    _v, saved = ips.save_settings(db_session, _payload(workers=[{"name": "가나다"}]), base_version=0, actor_user_id=uid)
    assert saved["workers"][0]["tax_type"] is None
    with pytest.raises(ips.InstallerPaySettingsError):
        ips.save_settings(db_session, _payload(workers=[{"name": "가나다", "tax_type": "WRONG"}]),
                          base_version=1, actor_user_id=uid)


@pytest.mark.parametrize("bad", [-1, "열", "", None, True, 1.5, 10 ** 12])
def test_bad_rates_are_rejected(app, bad):
    version = {"effective_date": "2026-01-01", "rates": {"붙박이장": bad}}
    with pytest.raises(ips.InstallerPaySettingsError):
        ips.save_settings(db_session, _payload(price_versions=[version]), base_version=0, actor_user_id=1)


def test_other_shape_errors(app):
    bad_cases = [
        _payload(price_versions=[{"effective_date": "2026-13-40", "rates": {}}]),
        _payload(price_versions=[{"effective_date": "2026-01-01"}, {"effective_date": "2026-01-01"}]),
        _payload(category_rules=[{"contains": "", "category": "붙박이장"}]),
        _payload(category_rules=[{"contains": "붙박이", "category": "a"}, {"contains": "붙 박이", "category": "b"}]),
        _payload(workers=[{"name": "가나다"}, {"name": "가나다"}]),
        _payload(workers=[{"name": "가나다"}, {"name": "라마바", "aliases": ["가나다"]}]),
        _payload(price_versions=[{"effective_date": "2026-01-01", "as_items": [{"key": "a", "label": "x", "amount": -5}]}]),
        _payload(price_versions=[{"effective_date": "2026-01-01", "freight": {"step_km": 0}}]),
        "문자열",
    ]
    for payload in bad_cases:
        with pytest.raises(ips.InstallerPaySettingsError):
            ips.save_settings(db_session, payload, base_version=0, actor_user_id=1)
    assert ips.load_settings(db_session)[0] == 0


def test_versions_are_sorted_by_start_date(app):
    versions = [{"effective_date": "2026-06-01", "rates": {"붙박이장": 2}}, {"effective_date": "2026-01-01", "rates": {"붙박이장": 1}}]
    _v, saved = ips.save_settings(db_session, _payload(price_versions=versions), base_version=0, actor_user_id=1)
    assert [v["effective_date"] for v in saved["price_versions"]] == ["2026-01-01", "2026-06-01"]


def test_missing_keys_in_stored_row_are_filled_only_on_read(app):
    """저장된 줄에 빠진 칸은 읽을 때 처음 값으로 채우되, 저장된 값은 건드리지 않는다."""
    db_session.add(SystemSetting(setting_key=ips.SETTINGS_KEY, setting_value={"workers": []}, version=3))
    db_session.commit()
    version, value = ips.load_settings(db_session)
    assert version == 3 and value["price_versions"] == [] and value["category_rules"]
    assert db_session.get(SystemSetting, ips.SETTINGS_KEY).setting_value == {"workers": []}


def test_migration_file_has_no_price_numbers_text():
    """공개 저장소 규칙 — 마이그레이션에 단가표 자료를 넣지 않는다(표 정의만)."""
    source = MIGRATION.read_text(encoding="utf-8")
    assert "INSERT" not in source.upper() and "bulk_insert" not in source
