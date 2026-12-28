"""팀별 · 사람별 보이는 메뉴 고르기 — 단위 2: 판정 함수 · 저장 열쇠 · 열쇠 칸(설계서 5 · 6 · 8 · 9절).

판정식 ``((팀 기본값 ∪ 더한 줄) − 뺀 줄) ∩ 권한`` 과 그 가장자리(빈 결과 · 모르는 id · 깨진 저장 값 · 권한 상한 · 요청 기억)를
본다. 서른여섯 사용자 전체를 기준표와 맞대는 시험은 ``test_menu_choice_day_one.py`` 에 있다.
"""
from __future__ import annotations

import ast
import logging
from pathlib import Path
from typing import Any, Optional
from unittest.mock import patch

import pytest
from flask import g
from sqlalchemy import inspect

import foms.services.common.menu_choice as mc
from foms.persistence.main.db import db_session
from models import SystemSetting, User
from tests.support import history_paths
from tests.support.frame_paths import menu_code, menu_read_call, menu_state, set_menu_state

ROOT = Path(__file__).resolve().parents[2]
ALL_ELEVEN = mc.MENU_IDS


def _user(team: Optional[str] = "CS", role: str = "STAFF", *, choice: Any = None, uid: int = 910001,
          partner_org_id: Optional[int] = None) -> User:
    """저장하지 않는 사용자(판정은 팀 · 역할 · 고른 줄 · 협력사 여부만 읽는다)."""
    return User(id=uid, username=f"mc_{uid}", role=role, team=team, is_active=True, menu_choice=choice,
                partner_org_id=partner_org_id)


def _visible(app: Any, user: User, *, sees_as: bool = False) -> Optional[tuple[str, ...]]:
    """요청 하나 안에서 새 판정 함수가 내는 값."""
    with patch.object(menu_code(), "account_sees_as_tab", lambda u, db=None: sees_as):
        with app.test_request_context("/erp/dashboard"):
            g.current_user = user
            return mc.visible_menu_ids(user)


def _store(value: Any, *, version: int = 1) -> None:
    db_session.add(SystemSetting(setting_key=mc.SETTINGS_KEY, setting_value=value, version=version))
    db_session.commit()
    mc.clear_cache()


def _hidden(**teams: list[str]) -> dict[str, Any]:
    return {"v": 1, "teams": {team: {"hidden": ids} for team, ids in teams.items()}}


# ---------------------------------------------------------------------------
# 정본 표
# ---------------------------------------------------------------------------
def test_canonical_ids_labels_and_first_defaults() -> None:
    assert len(ALL_ELEVEN) == 11 and ALL_ELEVEN[-2:] == ("settlement", "partner_statements")
    assert set(mc.MENU_LABELS) == set(ALL_ELEVEN)
    assert set(mc.MENU_PC_LABELS) <= set(ALL_ELEVEN)
    assert mc.first_default_ids("CS") == ALL_ELEVEN
    assert mc.first_default_ids("PRODUCTION") == tuple(
        i for i in ALL_ELEVEN if i not in {"dashboard", "measurement", "history"})
    assert mc.first_default_ids("CONSTRUCTION") == ("shipment", "as", "construction", "completion")
    assert mc.first_default_ids(mc.NO_TEAM) == ALL_ELEVEN


def test_team_key_of_uses_exact_known_team_else_none_bucket() -> None:
    assert mc.team_key_of(_user("CONSTRUCTION")) == "CONSTRUCTION"
    assert mc.team_key_of(_user(" CS ")) == mc.NO_TEAM  # 빈칸을 떼지 않는다 — 템플릿 · inject_menu · 사용자 목록이 날것으로 견준다
    assert mc.team_key_of(_user(None)) == mc.NO_TEAM
    assert mc.team_key_of(_user("옛팀")) == mc.NO_TEAM
    assert mc.team_key_of(_user("cs")) == mc.NO_TEAM  # 대소문자까지 사용자 목록 화면과 같게


# ---------------------------------------------------------------------------
# 판정식
# ---------------------------------------------------------------------------
def test_formula_team_default_add_remove(app) -> None:
    """기본(CS 열한 줄 − 권한 밖) → 더함은 팀 기본값에 이미 있으면 그대로 · 뺌은 줄어듦 · 둘 다면 뺌이 이김."""
    base = _visible(app, _user("CS", "STAFF"))
    assert "settlement" not in base and "partner_statements" in base  # 권한 상한(CS 직원은 정산 권한 없음)
    removed = _visible(app, _user("CS", "STAFF", choice={"add": [], "remove": ["shipment", "history"]}))
    assert set(removed) == set(base) - {"shipment", "history"}
    both = _visible(app, _user("CS", "STAFF", choice={"add": ["shipment"], "remove": ["shipment"]}))
    assert "shipment" not in both
    assert list(removed) == [i for i in ALL_ELEVEN if i in removed]  # 정본 차례


def test_formula_add_brings_back_a_team_hidden_line(app) -> None:
    plain = _visible(app, _user("PRODUCTION", "STAFF"))
    assert "dashboard" not in plain
    added = _visible(app, _user("PRODUCTION", "STAFF", choice={"add": ["dashboard"], "remove": []}))
    assert set(added) == set(plain) | {"dashboard"}


def test_stored_team_defaults_replace_first_defaults_per_team(app) -> None:
    """저장된 팀만 저장 값을 따르고, 저장이 없는 팀은 처음 기본값."""
    _store(_hidden(CS=["measurement", "history"]))
    cs = _visible(app, _user("CS", "STAFF"))
    assert "measurement" not in cs and "history" not in cs and "dashboard" in cs
    production = _visible(app, _user("PRODUCTION", "STAFF", uid=910002))
    assert "dashboard" not in production  # PRODUCTION 은 저장이 없어 처음 기본값
    assert mc.team_default_ids("CS") == tuple(i for i in ALL_ELEVEN if i not in {"measurement", "history"})


def test_team_with_no_stored_row_uses_first_defaults(app) -> None:
    assert mc.team_defaults_fingerprint() == "0"
    assert mc.team_default_ids("CONSTRUCTION") == mc.first_default_ids("CONSTRUCTION")


def test_unknown_team_falls_in_none_bucket(app) -> None:
    ids = _visible(app, _user("옛팀", "STAFF"))
    assert "dashboard" in ids and "production" in ids


# ---------------------------------------------------------------------------
# 빈 결과 · 모르는 id · 깨진 값
# ---------------------------------------------------------------------------
def test_empty_result_falls_back_to_first_defaults_with_warning(app, caplog) -> None:
    everything = list(ALL_ELEVEN)
    with caplog.at_level(logging.WARNING, logger=mc.log.name):
        ids = _visible(app, _user("CS", "STAFF", choice={"add": [], "remove": everything}))
    assert set(ids) == set(mc.first_default_ids("CS")) & set(mc.allowed_menu_ids(_user("CS", "STAFF")))
    assert any("비어" in rec.getMessage() for rec in caplog.records)


def test_empty_fallback_is_capped_by_permission_for_construction(app) -> None:
    """시공팀이 전부 뺐을 때 돌아가는 곳도 시공팀 처음 기본값 ∩ 권한이다(서버가 막는 줄이 끼지 않는다)."""
    ids = _visible(app, _user("CONSTRUCTION", "STAFF", choice={"add": [], "remove": list(ALL_ELEVEN)}), sees_as=True)
    assert set(ids) == {"shipment", "as", "construction", "completion"}


def test_unknown_ids_in_user_choice_are_dropped(app) -> None:
    choice = mc.read_choice(_user(choice={"add": ["nope", 3, None, "history"], "remove": ["shipment", "??"]}))
    assert choice.add == frozenset({"history"}) and choice.remove == frozenset({"shipment"})
    ids = _visible(app, _user("CS", "STAFF", choice={"add": ["nope"], "remove": ["xx"]}))
    assert set(ids) == set(_visible(app, _user("CS", "STAFF", uid=910003)))


@pytest.mark.parametrize("raw", ["문자", 3, ["add"], {"add": "dashboard", "remove": 7}, {"add": None}, {}, None])
def test_corrupt_user_choice_reads_as_empty(raw: Any) -> None:
    choice = mc.read_choice(_user(choice=raw))
    assert choice == mc.MenuChoice(frozenset(), frozenset())


@pytest.mark.parametrize("raw", [
    "깨짐", 7, {"v": 2, "teams": {}}, {"v": 1, "teams": []}, {"v": 1}, {"teams": {"CS": {"hidden": ["history"]}}},
])
def test_corrupt_stored_defaults_fall_back_to_first_defaults(app, raw: Any, caplog) -> None:
    _store(raw)
    with caplog.at_level(logging.WARNING, logger=mc.log.name):
        assert mc.team_default_ids("PRODUCTION") == mc.first_default_ids("PRODUCTION")
        assert mc.team_default_ids("CS") == mc.first_default_ids("CS")
    assert _visible(app, _user("CS", "STAFF")) is not None


def test_stored_defaults_drop_unknown_teams_ids_and_bad_team_entries() -> None:
    parsed = mc._parse_defaults({"v": 1, "teams": {
        "CS": {"hidden": ["history", "nope", 4]}, "외계팀": {"hidden": ["history"]},
        "SALES": {"hidden": "history"}, "DRAWING": "x", "_NONE": {"hidden": ["as"]},
    }})
    assert parsed == {"CS": frozenset({"history"}), "_NONE": frozenset({"as"})}


# ---------------------------------------------------------------------------
# 권한 상한
# ---------------------------------------------------------------------------
def test_permission_cap_construction_cannot_pick_locked_ids(app) -> None:
    """시공팀이 더해도 서버가 막는 여섯 줄(대시보드 · 실측 · 도면 · 이력 · 정산 · 명세서)은 안 나온다. 생산은 읽기로 열려 고를 수 있다."""
    locked = {"dashboard", "measurement", "drawing_workbench", "history", "settlement", "partner_statements"}
    user = _user("CONSTRUCTION", "ADMIN", choice={"add": list(ALL_ELEVEN), "remove": []})
    ids = _visible(app, user, sees_as=True)
    assert not (set(ids) & locked)
    assert {"production", "shipment", "as", "construction", "completion"} <= set(ids)


def test_permission_cap_as_needs_account_sees_as_tab(app) -> None:
    user = _user("CONSTRUCTION", "STAFF", choice={"add": ["as"], "remove": []})
    assert "as" not in _visible(app, user, sees_as=False)
    assert "as" in _visible(app, user, sees_as=True)
    assert "as" in _visible(app, _user("CS", "STAFF", uid=910004), sees_as=False)  # AS 조건은 시공팀만 건다


def test_permission_cap_settlement_and_statements_follow_policy(app) -> None:
    staff = _visible(app, _user("CS", "STAFF", choice={"add": ["settlement", "partner_statements"], "remove": []}))
    assert "settlement" not in staff and "partner_statements" in staff
    viewer = _visible(app, _user("CS", "VIEWER", uid=910005, choice={"add": ["partner_statements"], "remove": []}))
    assert "settlement" not in viewer and "partner_statements" not in viewer
    admin = _visible(app, _user("CS", "ADMIN", uid=910006))
    assert "settlement" in admin and "partner_statements" in admin


def test_team_defaults_cannot_lift_permission_cap(app) -> None:
    """관리자가 시공팀 기본값에 정산을 보이게 저장해도 시공팀은 못 본다(상한)."""
    _store(_hidden(CONSTRUCTION=[]))
    ids = _visible(app, _user("CONSTRUCTION", "ADMIN"), sees_as=True)
    assert not (set(ids) & {"dashboard", "measurement", "drawing_workbench", "history", "settlement", "partner_statements"})


# ---------------------------------------------------------------------------
# 이 함수 밖인 사람 · 팀을 바꾼 뒤
# ---------------------------------------------------------------------------
def test_partner_and_missing_user_are_outside_this_function(app) -> None:
    assert mc.visible_menu_ids(None) is None
    assert _visible(app, _user("CS", "STAFF", partner_org_id=5)) is None
    with app.test_request_context("/"):
        assert mc.visible_menu_ids_for_current_user() is None  # g.current_user 없음


def test_team_change_is_not_handled_here(app) -> None:
    """팀이 바뀌면 같은 사람의 고른 줄을 이 모듈이 지우지 않는다 — 새 팀 기본값에 그 줄을 얹어 판정만 한다(비우기는 수정 화면)."""
    user = _user("PRODUCTION", "STAFF", choice={"add": ["dashboard"], "remove": []})
    assert "dashboard" in _visible(app, user)
    user.team = "CONSTRUCTION"
    ids = _visible(app, user, sees_as=True)
    assert user.menu_choice == {"add": ["dashboard"], "remove": []}  # 그대로 남아 있다
    assert "dashboard" not in ids  # 시공팀은 권한 상한이 막는다


# ---------------------------------------------------------------------------
# 요청 기억
# ---------------------------------------------------------------------------
def test_per_request_memo_counts_once_and_invalidates_on_change(app) -> None:
    user = _user("CS", "STAFF", choice={"add": [], "remove": ["history"]})
    with patch.object(menu_code(), "account_sees_as_tab", lambda u, db=None: False):
        with app.test_request_context("/erp/dashboard"):
            g.current_user = user
            with patch.object(menu_code(), "_compute_visible", wraps=menu_code()._compute_visible) as spy:
                first = mc.visible_menu_ids(user)
                assert mc.visible_menu_ids(user) is first and mc.visible_menu_ids_for_current_user() is first
                assert spy.call_count == 1
                user.menu_choice = {"add": [], "remove": ["history", "shipment"]}  # 같은 요청 안에서 바뀜
                second = mc.visible_menu_ids(user)
                assert spy.call_count == 2 and "shipment" not in second
                user.team = "PRODUCTION"
                mc.visible_menu_ids(user)
                assert spy.call_count == 3
    with app.test_request_context("/erp/dashboard"):  # 새 요청은 기억이 없다
        g.current_user = user
        with patch.object(menu_code(), "_compute_visible", wraps=menu_code()._compute_visible) as spy:
            mc.visible_menu_ids(user)
            assert spy.call_count == 1


def test_memo_is_per_person_and_follows_team_default_version(app) -> None:
    one, two = _user("CS", "STAFF", uid=910011), _user("CS", "STAFF", uid=910012, choice={"add": [], "remove": ["history"]})
    with patch.object(menu_code(), "account_sees_as_tab", lambda u, db=None: False):
        with app.test_request_context("/erp/dashboard"):
            assert "history" in mc.visible_menu_ids(one) and "history" not in mc.visible_menu_ids(two)
            assert "history" in mc.visible_menu_ids(one)  # 다른 사람 판정이 앞사람 기억을 덮지 않는다
            _store(_hidden(CS=["measurement"]))  # 같은 요청 안에서 팀 기본값 version 이 오름
            assert "measurement" not in mc.visible_menu_ids(one)


def test_memo_does_not_carry_over_when_only_the_role_differs(app) -> None:
    """같은 id 의 다른 사용자 객체(전환 · 시험)가 역할만 다르면 권한이 달라지므로 앞 판정을 물려받지 않는다."""
    staff, admin = _user("CS", "STAFF", uid=910021), _user("CS", "ADMIN", uid=910021)
    only_admin = lambda name, user: user.role == "ADMIN"  # noqa: E731 — 정산 · 명세서 권한이 관리자에게만 있다고 친다
    with patch.object(menu_code(), "account_sees_as_tab", lambda u, db=None: False), patch.object(menu_code(), "user_can", only_admin):
        with app.test_request_context("/erp/dashboard"):
            assert "settlement" not in mc.visible_menu_ids(staff)
            assert "settlement" in mc.visible_menu_ids(admin)  # 역할이 다르니 다시 센다
            assert "settlement" not in mc.visible_menu_ids(staff)


def test_no_request_context_still_computes(app) -> None:
    with patch.object(menu_code(), "account_sees_as_tab", lambda u, db=None: False):
        assert "dashboard" in mc.visible_menu_ids(_user("CS", "STAFF"))


# ---------------------------------------------------------------------------
# 사람별 값 정리
# ---------------------------------------------------------------------------
def test_normalize_choice() -> None:
    assert mc.normalize_choice([], []) is None
    assert mc.normalize_choice(["nope"], ["xx"]) is None
    assert mc.normalize_choice(["history", "dashboard"], ["shipment"]) == {"add": ["dashboard", "history"], "remove": ["shipment"]}
    assert mc.normalize_choice(["shipment"], ["shipment"]) == {"add": [], "remove": ["shipment"]}  # 뺌이 이김
    # 팀 기본값과 같은 것은 차이가 아니다: 이미 보이는 줄을 더함 · 이미 안 보이는 줄을 뺌
    assert mc.normalize_choice(["shipment"], ["dashboard"], team_hidden=["dashboard", "history"]) is None
    assert mc.normalize_choice(["history"], ["shipment"], team_hidden=["history"]) == {"add": ["history"], "remove": ["shipment"]}


# ---------------------------------------------------------------------------
# 팀 기본값 저장 · 기억 · 열쇠
# ---------------------------------------------------------------------------
def test_save_team_defaults_creates_row_then_bumps_version(app) -> None:
    version, value = mc.save_team_defaults(db_session, {"CS": ["history", "measurement"]}, base_version=0)
    db_session.commit()
    assert version == 1 and value == {"v": 1, "teams": {"CS": {"hidden": ["measurement", "history"]}}}
    assert mc.team_defaults_fingerprint() == "1"
    version, value = mc.save_team_defaults(db_session, {"SALES": ["as"]}, base_version=1)
    db_session.commit()
    assert version == 2 and set(value["teams"]) == {"CS", "SALES"}  # 안 보낸 팀의 저장 값은 그대로
    assert mc.team_defaults_fingerprint() == "2"
    assert mc.team_default_ids("SALES") == tuple(i for i in ALL_ELEVEN if i != "as")


def test_save_team_defaults_conflict_is_409(app) -> None:
    mc.save_team_defaults(db_session, {"CS": []}, base_version=0)
    db_session.commit()
    for stale in (0, 2, "x", None, True):
        with pytest.raises(mc.MenuChoiceError) as err:
            mc.save_team_defaults(db_session, {"CS": ["history"]}, base_version=stale)
        assert err.value.status == 409 and "다른 사람이 팀 기본 메뉴를 저장" in str(err.value)
    db_session.rollback()


def test_first_ever_concurrent_save_is_a_409_not_an_integrity_error(app) -> None:
    """줄이 아직 없어 FOR UPDATE 가 아무것도 못 잡은 채 둘이 처음 저장 — 늦은 쪽 INSERT 가 겹쳐도 500 이 아니라 409."""
    _store(_hidden(CS=["history"]))  # 다른 쪽이 먼저 줄을 만들었다
    with patch.object(mc, "_row", lambda db, *, lock=False: None):  # 늦은 쪽 눈에는 줄이 없다
        with pytest.raises(mc.MenuChoiceError) as err:
            mc.save_team_defaults(db_session, {"SALES": ["as"]}, base_version=0)
    assert err.value.status == 409 and mc.CONFLICT_MESSAGE in str(err.value)
    version, snap = mc.team_defaults_snapshot()  # 세션이 되돌려져 쓸 수 있는 상태이고, 먼저 저장된 값이 그대로다
    assert version == 1 and snap["CS"] == ("history",) and snap["SALES"] == ()


def test_save_team_defaults_rejects_unknown_team_id_and_shape(app) -> None:
    for bad in ({"외계팀": []}, {"CS": ["nope"]}, {"CS": "history"}, {"CS": 5}, ["CS"]):
        with pytest.raises(mc.MenuChoiceError) as err:
            mc.save_team_defaults(db_session, bad, base_version=0)  # type: ignore[arg-type]
        assert err.value.status == 400
    assert db_session.query(SystemSetting).filter_by(setting_key=mc.SETTINGS_KEY).first() is None


def test_defaults_cache_lives_30_seconds_and_row_write_clears_it(app) -> None:
    _store(_hidden(CS=["history"]), version=3)
    assert mc.team_defaults_fingerprint() == "3"
    with patch.object(mc.db_session, menu_read_call(), side_effect=AssertionError("30초 안에는 DB 를 다시 읽지 않는다")):
        assert mc.team_defaults_fingerprint() == "3" and "history" not in mc.team_default_ids("CS")
    row = db_session.query(SystemSetting).filter_by(setting_key=mc.SETTINGS_KEY).one()
    row.setting_value = _hidden(CS=[])
    row.version = 4
    db_session.commit()
    assert mc.team_defaults_fingerprint() == "4" and "history" in mc.team_default_ids("CS")  # 쓰기가 기억을 비움


def test_defaults_cache_expires_after_ttl(app) -> None:
    """다른 프로세스가 쓴 것처럼(이벤트를 안 부르는 일괄 갱신) 바꿔 놓고, 30초가 지나야 새 값을 읽는지 본다."""
    _store(_hidden(CS=["history"]))
    assert "history" not in mc.team_default_ids("CS")
    db_session.query(SystemSetting).filter_by(setting_key=mc.SETTINGS_KEY).update(
        {"setting_value": _hidden(CS=[]), "version": 2})
    db_session.commit()
    # 일괄 갱신은 이벤트를 안 부른다 — 기억은 그대로
    assert "history" not in mc.team_default_ids("CS")
    with patch.object(mc.time, "monotonic", return_value=menu_state()[0] + 1):  # type: ignore[index]
        assert "history" in mc.team_default_ids("CS") and mc.team_defaults_fingerprint() == "2"


def test_read_failure_uses_first_defaults_and_is_not_cached(app) -> None:
    from sqlalchemy.exc import OperationalError

    mc.clear_cache()
    with patch.object(mc.db_session, menu_read_call(), side_effect=OperationalError("x", {}, Exception("끊김"))):
        assert mc.team_default_ids("PRODUCTION") == mc.first_default_ids("PRODUCTION")
    assert menu_state() is None  # 다음에 다시 읽는다


def test_rollback_clears_defaults_cache_only_for_a_session_that_wrote_the_row(app) -> None:
    _store(_hidden(CS=["history"]))
    mc.team_defaults_fingerprint()
    assert menu_state() is not None
    db_session.rollback()  # 팀 기본값 줄을 안 건드린 세션의 되돌림 — 30초 기억은 그대로
    assert menu_state() is not None
    db_session.query(SystemSetting).filter_by(setting_key=mc.SETTINGS_KEY).one().setting_value = _hidden(CS=[])
    set_menu_state(menu_code()._read_state(mc.time.monotonic()))
    db_session.rollback()  # (쓰던 줄이 기억에 다시 들어간 채) 팀 기본값 줄을 건드린 세션이 되돌려졌다 — 기억을 비운다
    assert menu_state() is None
    mc.team_defaults_fingerprint()
    db_session.rollback()  # 표지는 한 번 쓰면 내려간다
    assert menu_state() is not None


def test_commit_of_a_written_session_clears_defaults_cache_again(app) -> None:
    _store(_hidden(CS=["history"]))
    db_session.query(SystemSetting).filter_by(setting_key=mc.SETTINGS_KEY).one().setting_value = _hidden(CS=[])
    set_menu_state(menu_code()._read_state(mc.time.monotonic()))  # 커밋 전에 다른 요청이 옛 값을 다시 들고 있는 모습
    db_session.commit()
    assert menu_state() is None


def test_snapshot_lists_all_eight_teams(app) -> None:
    version, snap = mc.team_defaults_snapshot()
    assert version == 0 and tuple(snap) == (*mc.TEAM_KEYS, mc.NO_TEAM)
    assert snap["CONSTRUCTION"] == ("dashboard", "measurement", "drawing_workbench", "production", "history",
                                    "settlement", "partner_statements")
    assert snap["CS"] == ()
    _store(_hidden(CS=["history"]), version=5)
    version, snap = mc.team_defaults_snapshot()
    assert version == 5 and snap["CS"] == ("history",) and snap["PRODUCTION"] == ("dashboard", "measurement", "history")


# ---------------------------------------------------------------------------
# 끼워 넣은 곳
# ---------------------------------------------------------------------------
def test_jinja_global_is_registered(app) -> None:
    func = app.jinja_env.globals["foms_visible_menu_ids"]
    assert func is mc.visible_menu_ids_for_current_user


def test_users_menu_choice_column_is_nullable_json() -> None:
    column = User.__table__.c.menu_choice
    assert column.nullable is True and column.server_default is None
    assert "menu_choice" in {c.key for c in inspect(User).column_attrs}


def test_user_menu_choice_round_trips_and_null_means_team_default(app) -> None:
    user = User(username="mc_round", password="x", role="STAFF", team="CS", is_active=True)
    db_session.add(user)
    db_session.commit()
    assert user.menu_choice is None
    user.menu_choice = {"add": ["history"], "remove": ["shipment"]}
    db_session.commit()
    db_session.expire_all()
    assert db_session.query(User).filter_by(username="mc_round").one().menu_choice == {"add": ["history"], "remove": ["shipment"]}


def test_migration_adds_nullable_column_on_top_of_single_head() -> None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    revision = script.get_revision("menuchoice_01")
    assert revision.down_revision == "prodpen_02_per_person"
    assert len(script.get_heads()) == 1   # 뒤에 새 마이그레이션이 올라와도(예 instpay_03) 머리는 하나여야 한다
    text = (ROOT / "migrations" / "versions" / "menuchoice_01_user_menu_choice.py").read_text(encoding="utf-8")
    assert "op.add_column(TABLE, sa.Column(COLUMN, JSON_TYPE, nullable=True))" in text and "server_default=" not in text
    assert 'TABLE = "users"' in text.replace("'", '"') and 'COLUMN = "menu_choice"' in text.replace("'", '"')
    assert "op.drop_column(TABLE, COLUMN)" in text


def test_history_fragment_key_carries_team_defaults_fingerprint() -> None:
    source = (ROOT / history_paths.ROUTE_SOURCE).read_text(encoding="utf-8")
    assert "team_defaults_fingerprint" in source and ":menu:" in source


def test_menu_choice_module_obeys_code_rules() -> None:
    """함수마다 설명문 · 50줄 이하 · 맨 except 없음(이 모듈이 짧은 검사 규약을 지킨다)."""
    tree = ast.parse((ROOT / "foms" / "services" / "common" / "menu_choice.py").read_text(encoding="utf-8"))
    long_ones = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.end_lineno - n.lineno + 1 > 50]
    bare = [n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]
    assert long_ones == [] and bare == []
