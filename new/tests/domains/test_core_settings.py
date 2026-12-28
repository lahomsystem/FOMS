"""설정 문이 옛 설정 여섯 가지와 같은 값 · 판 번호 · 거절을 내는지 확인한다."""

from __future__ import annotations

import copy
import datetime
from collections.abc import Callable
from typing import Any, NamedTuple

import pytest
from sqlalchemy.exc import IntegrityError

import db as old_db
from foms.areas.settlement.service.channel import strip
from foms.core import settings
from foms.services import drawing_wizard_presets as presets
from foms.services import feature_flags, settlement_channel
from foms.services import shipment_reference as shipment
from foms.services.common import business_calendar, menu_choice
from foms.services.cs_agent import memo
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.installer_pay import settings as pay
from foms.services.integrations.naver_commerce import reject_templates as rejects
from foms.services.shipment import orderer_logos as logos
from models import SystemSetting, User

KEY = "core_settings_test"


@pytest.fixture
def db(app):
    return old_db.db_session


def _row(db, key: str = KEY) -> tuple[Any, int, str | None] | None:
    """저장된 줄의 (값, 판 번호, 설명)."""
    row = db.get(SystemSetting, key, populate_existing=True)
    return None if row is None else (copy.deepcopy(row.setting_value), row.version, row.description)


# --- 환경 값 ---------------------------------------------------------------

@pytest.mark.parametrize("given, is_set, text", [(None, False, "기본"), ("", False, "기본"), (" ", True, "기본"), (" 값 ", True, "값")], ids=repr)
def test_blank_only_value_counts_as_given(monkeypatch, given, is_set, text):
    if given is None:
        monkeypatch.delenv("CORE_SETTINGS_TEST", raising=False)
    else:
        monkeypatch.setenv("CORE_SETTINGS_TEST", given)
    assert (settings.env_is_set("CORE_SETTINGS_TEST"), settings.env_text("CORE_SETTINGS_TEST", "기본")) == (is_set, text)


# --- 읽기 ------------------------------------------------------------------

@pytest.mark.parametrize("stored", [{"state": "ok"}, [1, 2], None, "글", 0])
def test_saved_setting_gives_the_value_as_it_is_with_its_version(db, stored):
    row = SystemSetting(setting_key=KEY, setting_value=stored, version=4)
    db.add(row)
    db.commit()

    assert settings.saved_setting(db, KEY) == settings.locked_setting(db, KEY) == settings.SavedSetting(stored, 4)
    assert settings.saved_setting(db, "없는 이름") == settings.locked_setting(db, "없는 이름") == settings.SavedSetting(None, 0)


def test_saved_settings_reads_only_the_rows_that_exist(db):
    settings.write_setting(db, KEY, {"state": "하나"})
    settings.write_setting(db, KEY + ":둘", [2])
    db.commit()
    found = settings.saved_settings(db, [KEY, KEY + ":둘", "없는 이름"])
    assert found == {KEY: settings.SavedSetting({"state": "하나"}, 1), KEY + ":둘": settings.SavedSetting([2], 1)}
    assert settings.saved_settings(db, []) == {}
    found[KEY].value["state"] = "바꿈"
    assert settings.saved_setting(db, KEY).value == {"state": "하나"}


@pytest.mark.parametrize("read", [settings.saved_setting, settings.locked_setting])
def test_changing_what_was_read_does_not_change_the_row(db, read):
    row = SystemSetting(setting_key=KEY, setting_value={"목록": [1]})
    db.add(row)
    db.commit()

    read(db, KEY).value["목록"].append(2)

    assert row.setting_value == {"목록": [1]}


def test_read_setting_is_only_for_dict_settings(db):
    db.add_all([
        SystemSetting(setting_key=KEY, setting_value={"state": "ok"}),
        SystemSetting(setting_key="core_settings_empty", setting_value=None),
        SystemSetting(setting_key="core_settings_list", setting_value=[1]),
    ])
    db.commit()

    assert settings.read_setting(db, KEY) == {"state": "ok"}
    assert settings.read_setting(db, "core_settings_empty") == settings.read_setting(db, "없는 이름") == {}
    with pytest.raises(TypeError, match="'core_settings_list'.*list.*saved_setting"):
        settings.read_setting(db, "core_settings_list")


@pytest.mark.parametrize("stored", [[1, 2], None, "글", {}, {"last_status": "FAILED", "last_run_at": "2026-01-01"}])
def test_settlement_strip_reads_odd_values_like_the_old_one(db, stored):
    db.add(SystemSetting(setting_key=strip._SYNC_STATE_KEY, setting_value=stored))
    db.commit()
    today = datetime.date(2026, 1, 2)

    assert strip.build_sync(db, today) == settlement_channel._build_sync(db, today)


def test_locked_setting_reads_what_someone_else_just_saved(db):
    settings.write_setting(db, KEY, {"state": "앞"})
    db.commit()
    kept = db.get(SystemSetting, KEY)
    table = SystemSetting.__table__
    db.execute(table.update().where(table.c.setting_key == KEY).values(setting_value={"state": "뒤"}))
    assert kept.setting_value == {"state": "앞"}

    assert settings.locked_setting(db, KEY).value == {"state": "뒤"}


def test_saved_setting_reads_the_database_again_only_when_asked_to(db):
    settings.write_setting(db, KEY, {"state": "앞"})
    db.commit()
    kept = db.get(SystemSetting, KEY)
    table = SystemSetting.__table__
    db.execute(table.update().where(table.c.setting_key == KEY).values(setting_value={"state": "뒤"}, version=2))

    assert settings.saved_setting(db, KEY) == settings.SavedSetting({"state": "앞"}, 1)
    assert settings.saved_setting(db, KEY, fresh=True) == settings.SavedSetting({"state": "뒤"}, 2)
    assert kept.version == 2


# --- 쓰기 ------------------------------------------------------------------

def test_write_setting_keeps_its_own_copy_and_counts_versions(db):
    value = {"목록": [1]}
    settings.write_setting(db, KEY, value)
    row = db.get(SystemSetting, KEY)
    value["목록"].append(2)
    assert (row.setting_value, row.version) == ({"목록": [1]}, 1)

    now = settings.locked_setting(db, KEY).value
    now["목록"].append(3)
    settings.write_setting(db, KEY, now)
    now["목록"].append(4)
    assert row.setting_value == {"목록": [1, 3]}
    assert settings.locked_setting(db, KEY) == settings.SavedSetting({"목록": [1, 3]}, 2)
    db.commit()
    db.expire_all()

    assert _row(db) == ({"목록": [1, 3]}, 2, None)


def test_locking_a_missing_setting_leaves_no_row(db):
    assert settings.locked_setting(db, KEY).version == 0
    db.commit()

    assert _row(db) is None


def test_setting_changes_wait_for_the_caller_to_commit(db):
    db.add(SystemSetting(setting_key="core_settings_other"))
    db.flush()  # SQLite 는 먼저 쓴 것이 있어야 안쪽 저장까지 함께 되돌린다.
    settings.write_setting(db, KEY, {"state": "ok"})
    db.rollback()

    assert _row(db) is None


def test_missing_version_is_refused_but_leaving_it_out_is_not(db):
    with pytest.raises(settings.SettingConflictError) as refused:
        settings.write_setting(db, KEY, [1], expected_version=None)
    assert (refused.value.status_code, refused.value.current_version, _row(db)) == (409, 0, None)

    settings.write_setting(db, KEY, [1])
    settings.write_setting(db, KEY, [2])
    with pytest.raises(settings.SettingConflictError) as refused:
        settings.write_setting(db, KEY, [3], expected_version=None)
    assert (refused.value.current_version, _row(db)) == (2, ([2], 2, None))


def test_description_is_written_only_on_a_new_row(db):
    settings.write_setting(db, KEY, {}, description="처음 글")
    settings.write_setting(db, KEY, {}, description="다른 글")

    assert _row(db) == ({}, 2, "처음 글")


@pytest.mark.parametrize("expected", [{}, {"expected_version": 0}])
def test_a_row_made_after_we_saw_none_is_never_overwritten(db, expected):
    """옛 코드는 이름으로 거는 잠금을 몰라, 우리가 읽고 쓰는 사이에도 줄을 만들 수 있다."""
    assert settings.locked_setting(db, KEY).version == 0
    db.add(SystemSetting(setting_key=KEY, setting_value={"누가": "옛 코드"}))
    db.flush()

    with pytest.raises(settings.SettingConflictError) as refused:
        settings.write_setting(db, KEY, {"누가": "새 코드"}, **expected)

    assert (refused.value.current_version, _row(db)[0]) == (1, {"누가": "옛 코드"})


@pytest.mark.parametrize("again", ["read", "commit"])
def test_seeing_the_row_again_or_a_new_transaction_allows_writing(db, again):
    settings.locked_setting(db, KEY)
    db.add(SystemSetting(setting_key=KEY, setting_value={"누가": "옛 코드"}))
    if again == "commit":
        db.commit()
    else:
        db.flush()
        assert settings.locked_setting(db, KEY).value == {"누가": "옛 코드"}

    settings.write_setting(db, KEY, {"누가": "새 코드"})

    assert _row(db)[:2] == ({"누가": "새 코드"}, 2)


def test_a_new_row_can_be_written_again_in_the_same_transaction(db):
    settings.locked_setting(db, KEY)
    settings.write_setting(db, KEY, {"차례": 1})

    settings.write_setting(db, KEY, {"차례": 2}, expected_version=1)

    assert _row(db)[:2] == ({"차례": 2}, 2)


def test_another_broken_row_is_not_mistaken_for_a_setting_conflict(db):
    db.add(User(username=None, password="x"))

    with pytest.raises(IntegrityError):
        settings.write_setting(db, KEY, {"차례": 1}, expected_version=0)


# --- 옛 설정 여섯 가지와 견주기 --------------------------------------------

class Case(NamedTuple):
    """옛 설정 하나. `value` 는 지금 저장된 것과 몇 번째 저장인지로 새로 저장할 값을 만든다."""

    key: str
    description: str
    old: Callable[[Any, int, int, int], None]
    value: Callable[[Any, settings.SavedSetting, int, int], Any]
    read: Callable[[Any], Any]
    checks_version: bool = True


def _old_shipment(db, actor, turn, seen):
    shipment.update_shipment_reference_lists(
        db, actor_user_id=actor, payload=_shipment_payload(turn), if_match_version=seen)


def _shipment_payload(turn):
    """둘째 저장부터는 AS 기사 칸을 보내지 않는다. 앞에 저장한 칸이 남아야 한다."""
    return {"construction_time": [f"{turn}시"], **({"as_technicians": ["가짜 기사"]} if turn == 0 else {})}


def _shipment_value(db, now, actor, turn):
    return {**(now.value or {}), **shipment.validate_reference_payload(_shipment_payload(turn))}


def _preset_payload(turn):
    return [{"label": f"이름 {turn}", "text": "문장"}]


def _pay_value(db, now, actor, turn):
    return pay.normalize_settings(db, {"office_phone": f"000-{turn}"}, previous=now.value, actor_user_id=actor)


def _menu_value(db, now, actor, turn):
    menu = menu_choice.MENU_IDS[turn]
    saved = (now.value or {"teams": {}})["teams"]
    return {"v": 1, "teams": {**saved, menu_choice.TEAM_KEYS[turn]: {"hidden": [menu]}}}


def _read_menu(db):
    menu_choice.clear_cache()
    return menu_choice.team_defaults_snapshot()


def _logo_value(db, now, actor, turn):
    items = list(logos.SEED_ENTRIES) if now.version == 0 else now.value["items"]
    return {"items": [item for item in items if item["id"] != logos.SEED_ENTRIES[turn]["id"]]}


CASES = {
    "출고": Case(shipment.SHIPMENT_REFERENCE_SETTING_KEY, "ERP 출고 reference 리스트(SHIPMENT-REFERENCE-01)",
               _old_shipment, _shipment_value, lambda db: load_erp_shipment_settings()),
    "도면 프리셋": Case(
        presets.DRAWING_WIZARD_PRESETS_KEY, "도면 마법사 사용자 프리셋(도면팀 공유 전역)",
        lambda db, actor, turn, seen: presets.update_wizard_presets(
            db, actor_user_id=actor, payload=_preset_payload(turn), if_match_version=seen),
        lambda db, now, actor, turn: _preset_payload(turn),
        lambda db: (presets.load_wizard_presets(), presets.current_presets_version(db))),
    "설치 시공비": Case(
        pay.SETTINGS_KEY, "설치 시공비 설정",
        lambda db, actor, turn, seen: pay.save_settings(
            db, {"office_phone": f"000-{turn}"}, base_version=seen, actor_user_id=actor),
        _pay_value, pay.load_settings),
    "팀 메뉴": Case(
        menu_choice.SETTINGS_KEY, "팀별 기본 메뉴(안 보이는 줄)",
        lambda db, actor, turn, seen: menu_choice.save_team_defaults(
            db, {menu_choice.TEAM_KEYS[turn]: [menu_choice.MENU_IDS[turn]]}, base_version=seen),
        _menu_value, _read_menu),
    "네이버 상용구": Case(
        rejects.REJECT_TEMPLATES_KEY, "네이버 반품 거부 상용구(전역 공유, 관리자만 수정)",
        lambda db, actor, turn, seen: rejects.save_templates(db, items=_preset_payload(turn), if_match_version=seen),
        lambda db, now, actor, turn: _preset_payload(turn),
        lambda db: (rejects.load_templates(db), rejects.templates_version(db))),
    "발주사 로고": Case(
        logos.ORDERER_LOGOS_KEY, "발주사 로고 목록(도면 마법사)",
        lambda db, actor, turn, seen: logos.delete_logo(db, logos.SEED_ENTRIES[turn]["id"]),
        _logo_value, logos.load_entries, checks_version=False),
}
REFUSED = (settings.SettingConflictError, shipment.ShipmentReferenceConflictError, presets.WizardPresetConflictError,
           pay.InstallerPaySettingsError, menu_choice.MenuChoiceError, rejects.RejectTemplateConflict)


def _save_all(db, case: Case, seen_versions, save) -> list[Any]:
    """화면이 읽은 판 번호를 차례로 들고 저장하며, 저장마다 거절됐는지와 그 뒤의 줄을 적는다."""
    db.query(SystemSetting).filter_by(setting_key=case.key).delete()
    db.commit()
    seen_rows = []
    for turn, seen in enumerate(seen_versions):
        refused = None
        try:
            save(turn, seen)
            db.commit()
        except REFUSED as error:
            db.rollback()
            refused = (getattr(error, "status_code", getattr(error, "status", 409)),
                       getattr(error, "current_version", (_row(db, case.key) or (None, 0))[1]))
        now = settings.saved_setting(db, case.key)
        assert (now.value, now.version) == ((_row(db, case.key) or (None, 0))[:2])
        seen_rows.append((refused, _row(db, case.key), case.read(db)))
    return seen_rows


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("seen_versions", [(0,), (1,), (0, 1, 2), (0, 0), (0, 2, 1), (0, 1, 1)])
def test_six_old_settings_are_saved_the_same_way(db, name, seen_versions):
    case = CASES[name]
    actor = User(username="core_settings_actor", password="x", name="시험직원", role="ADMIN")
    db.add(actor)
    db.commit()
    actor_id = actor.id

    def new(turn, seen):
        now = settings.locked_setting(db, case.key)
        value = case.value(db, now, actor_id, turn)
        expected = {"expected_version": seen} if case.checks_version else {}
        settings.write_setting(db, case.key, value, description=case.description, **expected)

    before = _save_all(db, case, seen_versions, lambda turn, seen: case.old(db, actor_id, turn, seen))
    after = _save_all(db, case, seen_versions, new)

    assert after == before
    refusals = [refused is not None for refused, _row_now, _read in after]
    assert any(refusals) is (case.checks_version and seen_versions not in ((0,), (0, 1, 2)))


@pytest.mark.parametrize("name", ["설치 시공비", "팀 메뉴"])
@pytest.mark.parametrize("saved_times", [0, 1])
def test_a_screen_without_a_version_is_refused_like_the_old_ones(db, name, saved_times):
    case = CASES[name]
    versions = (0,) * saved_times + (None,)

    def new(turn, seen):
        settings.write_setting(db, case.key, case.value(db, settings.locked_setting(db, case.key), None, turn),
                               expected_version=seen, description=case.description)

    before = _save_all(db, case, versions, lambda turn, seen: case.old(db, None, turn, seen))

    assert _save_all(db, case, versions, new) == before
    assert before[-1][0] == (409, saved_times)


def test_reject_templates_without_a_version_are_saved_like_leaving_it_out(db):
    case = CASES["네이버 상용구"]

    def new(turn, seen):
        settings.write_setting(db, case.key, case.value(db, None, None, turn), description=case.description)

    before = _save_all(db, case, (None, None), lambda turn, seen: case.old(db, None, turn, seen))

    assert _save_all(db, case, (None, None), new) == before
    assert before[-1][1][1] == 2


# --- 그 밖의 설정 ----------------------------------------------------------

def test_data_file_is_found_from_any_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    assert settings.data_file("holidays_kr_2026.json") == business_calendar.DATA_DIR / "holidays_kr_2026.json"
    assert settings.data_file("products.json").is_file()


@pytest.mark.parametrize(("stored", "read"), [(None, "처음 값"), ("  ", "처음 값"), (" 값 ", "값")])
def test_env_text_trims_and_falls_back(monkeypatch, stored, read):
    monkeypatch.delenv("CORE_BASE_TEST", raising=False)
    if stored is not None:
        monkeypatch.setenv("CORE_BASE_TEST", stored)

    assert settings.env_text("CORE_BASE_TEST", "처음 값") == read
    assert settings.flag is settings.env_bool is feature_flags.env_bool


@pytest.mark.parametrize(
    ("project", "forced", "railway", "production"),
    [
        ("FOMS-PRODUCTION", "", "production", True),
        ("FOMS-DEV", "", "production", False),
        ("FOMS-DEV", "production", "production", False),
        ("FOMS-PRODUCTION", "staging", "production", False),
        ("foms-production", "", "production", False),
        ("", "", "production", False),
        ("", "", "", False),
    ],
)
def test_production_is_judged_like_the_old_way(monkeypatch, project, forced, railway, production):
    monkeypatch.setenv("RAILWAY_PROJECT_NAME", project)
    monkeypatch.setenv("FOMS_ENV", forced)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", railway)

    assert settings.is_production() is memo.is_production() is production
