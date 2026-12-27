"""옛 화면과 새 화면을 같은 값으로 그려, 화면마다 싣는 모양 · 스크립트 줄을 뺀 나머지가 글자까지 같은지 본다."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from flask import flash, render_template, session

from foms.core.auth import TEAMS
from tests.areas.account.both_sides import add_user
from tests.areas.account.screen_text import old_parts, screen_lines
from tests.support.area_paths import ROOT

#: 화면 이름 → 새 모양 파일 이름.
SHEETS = {"login": "login", "register": "register", "password_reset_request": "password-reset", "profile": "profile"}

CASES: list[tuple[str, dict[str, Any]]] = [
    ("login", {"next_url": ""}),
    ("login", {"next_url": '/profile?a=1&b="2"'}),
    ("register", {"teams": TEAMS, "is_bootstrap": False}),
    ("register", {"teams": TEAMS, "is_bootstrap": True}),
    ("password_reset_request", {}),
    ("profile", {"user": SimpleNamespace(name="홍길동")}),
]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _draw(app: Any, name: str, values: dict[str, Any], signed_in: int | None) -> str:
    with app.test_request_context(f"/{name}"):
        if signed_in:
            session["user_id"] = signed_in
        flash("아이디를 입력해주세요.", "error")
        return re.sub(r'(name="csrf-token" content=)"[^"]*"', r'\1""', render_template(name, **values))


@pytest.mark.parametrize(("page", "values"), CASES, ids=[f"{page}-{number}" for number, (page, _) in enumerate(CASES)])
def test_new_screen_matches_old(app: Any, page: str, values: dict[str, Any]) -> None:
    signed_in = add_user("hong") if page == "profile" else None
    old = _draw(app, f"auth/{page}.html", values, signed_in)
    new = _draw(app, f"account/{page}.html", values, signed_in)
    assert new.count(f"dist/account-{SHEETS[page]}.css") == 1
    assert new.count("dist/account-profile.js") == (1 if page == "profile" else 0)
    assert screen_lines(new) == screen_lines(old)


@pytest.mark.parametrize("page", SHEETS)
def test_new_sheet_has_old_rules(page: str) -> None:
    (old,) = old_parts(page, r"<style>(.*?)</style>")
    new = re.sub(r"/\*.*?\*/", "", _read(f"frontend/account/{SHEETS[page]}.css"), flags=re.S)
    assert _lines(new) == _lines(old)


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def test_new_screens_use_no_old_screen_file() -> None:
    for path in Path(ROOT, "templates/account").glob("*.html"):
        assert "auth/" not in path.read_text(encoding="utf-8").replace("auth/*", ""), path.name
