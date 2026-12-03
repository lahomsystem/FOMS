"""생산 화면 영어 보기 — 계정 칸 · 마이그레이션 · 본인 API · 관리자 칸 · 보안 기록(설계서 docs/specs/2026-12-03-production-english_SPEC.md §4-5 · §4-6).

- 칸 ``users.production_lang``(글 8자, NULL = 한글) · 마이그레이션 ``prodlang_01_account_lang``(SQLite 왕복 · 머리 하나).
- 본인 API ``POST /api/production/lang``: 스위치 꺼짐 404 · 로그인 없음 401 · 생산 화면을 못 보는 계정 403 · ko/en 밖 400 · 늘 자기 계정 행만 ·
  한글은 칸을 비움 · 보안 기록 한 줄(글은 늘 한글) · 같은 값이면 기록 없음. 매니페스트 두 곳(CSRF · ACCOUNT_SELF).
- 관리자 '생산 화면 언어': 스위치가 켜졌을 때만 칸 · 칸이 없는 저장은 지금 값을 지킴 · 감사 글 '생산 화면 언어 한글 → 영어'(한글).
되돌리면 실패: 남의 계정을 바꿈 · 꺼짐에도 저장 · 보안 기록이 영어 · 칸 없는 저장이 언어를 지움. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from db import Base, db_session
from foms.services.production import lang
from models import SecurityLog, User
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _admin_client,
    _edit,
    _login,
    _make_user,
    _reset_rate_limits,
    _user,
)

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "versions" / "prodlang_01_account_lang.py"
URL = "/api/production/lang"
_STRONG_PW = "Abcdef12"


@pytest.fixture(autouse=True)
def _switch_off_by_default(monkeypatch):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")


def _client(app, uid: int):
    client = app.test_client()
    _login(client, uid)
    return client


def _logs(uid: int, action: str) -> list[SecurityLog]:
    db_session.remove()
    return (db_session.query(SecurityLog).filter(SecurityLog.action == action, SecurityLog.target_id == uid)
            .order_by(SecurityLog.id).all())


# --------------------------------------------------------------------------- #
# 칸 · 마이그레이션
# --------------------------------------------------------------------------- #
def test_column_shape_matches_spec():
    col = User.__table__.columns["production_lang"]
    assert col.type.length == 8 and col.nullable is True and col.server_default is None and col.index is not True


def _migration():
    spec = importlib.util.spec_from_file_location("prodlang_01_unit", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_is_the_single_head_on_defect_board():
    module = _migration()
    assert (module.revision, module.down_revision) == ("prodlang_01_account_lang", "proddefect_01_board")
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    heads = script.get_heads()
    assert len(heads) == 1 and "prodlang_01_account_lang" in {r.revision for r in script.iterate_revisions(heads[0], "base")}


def test_migration_round_trip_on_sqlite():
    module = _migration()
    engine = create_engine("sqlite://")
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        Base.metadata.tables["users"].create(conn)
        conn.execute(text("ALTER TABLE users DROP COLUMN production_lang"))
        before = {c["name"] for c in inspect(conn).get_columns("users")}
        module.upgrade()
        cols = {c["name"]: c for c in inspect(conn).get_columns("users")}
        assert set(cols) == before | {"production_lang"} and cols["production_lang"]["nullable"] is True
        module.downgrade()
        assert {c["name"] for c in inspect(conn).get_columns("users")} == before


# --------------------------------------------------------------------------- #
# 본인 API
# --------------------------------------------------------------------------- #
def test_api_is_404_when_switch_is_off(app):
    uid = _make_user(team="PRODUCTION")
    resp = _client(app, uid).post(URL, json={"lang": "en"})
    assert resp.status_code == 404 and _user(uid).production_lang is None


def test_api_saves_only_my_own_row_and_logs_in_korean(app, switch_on):
    me, other = _make_user(team="PRODUCTION"), _make_user(team="PRODUCTION")
    client = _client(app, me)
    resp = client.post(URL, json={"lang": "en", "user_id": other})  # 남의 번호를 보내도 늘 내 행
    assert resp.status_code == 200 and resp.get_json() == {"success": True, "data": {"lang": "en"}, "error": None}
    assert (_user(me).production_lang, _user(other).production_lang) == ("en", None)
    assert client.post(URL, json={"lang": "en"}).status_code == 200  # 같은 값 — 기록 없음
    assert client.post(URL, json={"lang": "ko"}).get_json()["data"] == {"lang": "ko"}
    assert _user(me).production_lang is None  # 한글은 칸을 비운다(NULL = 한글)
    rows = _logs(me, "PRODUCTION_LANG_CHANGED")
    assert [r.message for r in rows] == ["생산 화면 언어 한글 → 영어 (본인)", "생산 화면 언어 영어 → 한글 (본인)"]
    assert rows[0].user_id == me and rows[0].detail["changes"] == [{"field": "production_lang", "from": "ko", "to": "en"}]
    assert _logs(other, "PRODUCTION_LANG_CHANGED") == []


def test_api_refusals(app, switch_on):
    assert app.test_client().post(URL, json={"lang": "en"}).status_code == 401
    outsider = _make_user(team="FOO")  # 생산 화면을 못 보는 계정(보는 팀 목록 밖 팀 글자 — home_access)
    resp = _client(app, outsider).post(URL, json={"lang": "en"})
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "FORBIDDEN"
    uid = _make_user(team="PRODUCTION")
    client = _client(app, uid)
    for bad in ("fr", "", None, "영어"):
        got = client.post(URL, json={"lang": bad})
        assert got.status_code == 400 and got.get_json()["success"] is False, bad
    assert _user(uid).production_lang is None


def test_api_refusal_words_follow_the_account_language(app, switch_on):
    uid = _make_user(team="PRODUCTION")
    client = _client(app, uid)
    assert client.post(URL, json={"lang": "xx"}).get_json()["error"] == "언어는 한글(ko) 또는 영어(en)만 고를 수 있어요."
    assert client.post(URL, json={"lang": "en"}).status_code == 200
    assert client.post(URL, json={"lang": "xx"}).get_json()["error"] == "Pick Korean (ko) or English (en)."


def test_route_is_in_both_manifests_and_audit_label():
    endpoint, rule = "production_lang.api_production_lang", URL
    policy = json.loads((ROOT / "docs/harness/foms_order_mutation_policy_manifest.json").read_text(encoding="utf-8"))
    guard = json.loads((ROOT / "docs/harness/foms_write_guard_manifest.json").read_text(encoding="utf-8"))
    assert policy["routes"][endpoint] == {"mode": "guard", "policy_id": "ACCOUNT_SELF", "rule": rule}
    assert guard["routes"][endpoint] == {"mode": "guard", "rule": rule}
    from foms.services.audit_message_display import ACTION_LABELS
    assert ACTION_LABELS["PRODUCTION_LANG_CHANGED"] == "생산 화면 언어 변경(본인)"


# --------------------------------------------------------------------------- #
# 관리자 '생산 화면 언어'
# --------------------------------------------------------------------------- #
def test_admin_edit_saves_lang_and_audits_in_korean(app, switch_on):
    admin = _admin_client(app)
    uid = _make_user(team="PRODUCTION")
    assert _edit(admin, uid, production_lang="en").status_code == 302
    assert _user(uid).production_lang == "en"
    assert _edit(admin, uid, production_lang="en", name="이름만").status_code == 302  # 대조군: 그대로면 언어 글 없음
    assert _edit(admin, uid, production_lang="ko").status_code == 302
    assert _user(uid).production_lang is None
    msgs = [r.message for r in _logs(uid, "USER_UPDATE")]
    assert msgs == [f"사용자 #{uid} 수정: 생산 화면 언어 한글 → 영어", f"사용자 #{uid} 정보 수정",
                    f"사용자 #{uid} 수정: 생산 화면 언어 영어 → 한글"]
    assert _logs(uid, "USER_UPDATE")[0].detail["changes"] == {"production_lang": {"from": None, "to": "en"}}


def test_admin_form_without_the_field_keeps_lang(app, switch_on, monkeypatch):
    admin = _admin_client(app)
    uid = _make_user(team="CS")  # 팀과 상관없이 쓴다(생산 화면을 보는 다른 팀도)
    assert _edit(admin, uid, production_lang="en").status_code == 302
    monkeypatch.delenv(lang.SWITCH_ENV)
    assert _edit(admin, uid, name="이름만", team="SALES").status_code == 302  # 꺼진 화면(칸 없음) · 팀 바꿈 — 언어는 그대로
    assert _user(uid).production_lang == "en"


def test_admin_add_user_lang(app, switch_on):
    admin = _admin_client(app)
    base = {"password": _STRONG_PW, "name": "새 사람", "role": "STAFF", "team": "PRODUCTION"}
    assert admin.post("/admin/users/add", data={**base, "username": "lang_new_en", "production_lang": "en"}).status_code == 302
    assert admin.post("/admin/users/add", data={**base, "username": "lang_new_plain"}).status_code == 302
    db_session.remove()
    got = {u.username: u.production_lang for u in db_session.query(User).filter(User.username.like("lang_new_%"))}
    assert got == {"lang_new_en": "en", "lang_new_plain": None}


def test_admin_forms_show_the_field_only_when_switch_is_on(app, monkeypatch):
    admin = _admin_client(app)
    uid = _make_user(team="PRODUCTION")
    for html in (admin.get(f"/admin/users/edit/{uid}").get_data(as_text=True), admin.get("/admin/users/add").get_data(as_text=True)):
        assert "production_lang" not in html and "생산 화면 언어" not in html  # 꺼짐 = 새 마크업 0
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    assert _edit(admin, uid, production_lang="en").status_code == 302
    edit = admin.get(f"/admin/users/edit/{uid}").get_data(as_text=True)
    add = admin.get("/admin/users/add").get_data(as_text=True)
    assert '<option value="en" selected>영어(English)</option>' in edit and '<option value="ko" selected>한글</option>' in add
    for name in ("add_user.html", "edit_user.html"):
        src = (ROOT / "templates/auth" / name).read_text(encoding="utf-8")
        block = src[src.index("{% if flag_production_lang %}"):]
        assert "style=" not in block[:block.index("{% endif %}")], name
