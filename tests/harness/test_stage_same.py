"""스테이징에서 진짜 자료로 옛 화면과 새 화면을 견주는 도구(`tools/qa/stage_same.py`)의 셈을 본다. 스테이징은 부르지 않는다."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.qa import stage_same
from tools.qa.area_profiles import profile_of
from tools.qa.stage_same import Reply, Stage, TooMany, back_to_old, compare_api, masked, outline, outside_repository, redrawn, walk

QA = Path(__file__).resolve().parents[2] / "tools/qa"


def test_on_staging_a_screen_that_broke_is_not_a_redrawn_one():
    old = Reply(200, "<p>옛", html=True)
    assert redrawn(old, Reply(200, "<p>새", html=True))
    assert not redrawn(old, Reply(500, "<p>오류", html=True)) and not redrawn(old, Reply(200, "{}", html=False))


def test_a_screen_that_only_looks_different_is_not_counted(tmp_path, capsys):
    pages = {"/look": ('<p class="old">가', '<p class="new">가'), "/word": ("<p>가", "<p>나"), "/data": ('<p class="old">', '<p class="new">')}
    now = []
    stage = SimpleNamespace(get=None, cookies={}, ask=lambda path: Reply(200, pages[path][now[-1] == "all"], html=path != "/data"))
    profile = replace(profile_of("completion"), stage_addresses=lambda _get: list(pages))
    assert compare_api(stage, now.append, profile, tmp_path) == 2
    assert "비교 3 · 다름 2 (화면 1) · 모양만 다른 화면 1 · 그사이 자료가 바뀐 주소 0" in capsys.readouterr().out


def test_a_filter_that_is_remembered_does_not_reach_the_next_address(tmp_path, capsys):
    """'내 담당만' 을 한 번 물으면 서버가 쿠키로 기억한다. 그 쿠키가 남으면 다음 번 목록이 줄어 새 코드 탓으로 보인다."""
    def ask(path):
        if path == "/list?mine=1":
            stage.cookies["mine"] = "1"
        return Reply(200, "<p>내 것" if stage.cookies.get("mine") else "<p>내 것<p>남의 것", html=True)

    stage = SimpleNamespace(get=None, cookies={"session": "로그인"}, ask=ask)
    profile = replace(profile_of("completion"), stage_addresses=lambda _get: ["/list", "/list?mine=1", "/list?page=2"])
    assert compare_api(stage, lambda _mode: None, profile, tmp_path) == 0
    assert "그사이 자료가 바뀐 주소 0" in capsys.readouterr().out
    assert stage.cookies == {"session": "로그인"}


def test_staging_output_hides_names_and_numbers():
    assert masked("/api/x?q=%EA%B0%80&focus_order=512&period=older&from=2026-12-01") == "/api/x?q=…&focus_order=…&period=older&from=2026-12-01"
    assert outline("- P|class=a|홍길동 010-1234|모양=block") == "- P|class=a|가 000-0000"
    assert outline("- 주소=/erp/x?q=%ED%99%8D&page=2") == "- 가=/erp/x?q=가&page=0"


def test_staging_answers_stay_out_of_the_repository(tmp_path):
    assert outside_repository(str(tmp_path)) == tmp_path.resolve()
    with pytest.raises(argparse.ArgumentTypeError):
        outside_repository(str(QA / "out"))


def test_blocked_answers_are_never_compared(monkeypatch):
    """막힌 답(429)끼리는 늘 같다. 견주지 않고 멈춰야 한다."""
    left = [429, 429, 200, *[429] * 9]
    monkeypatch.setattr("tools.qa.stage_same.time.sleep", lambda _seconds: None)
    monkeypatch.setattr("tools.qa.before_after.Client.send", lambda *_: (left.pop(0), {}, "<p>"))
    stage = Stage.__new__(Stage)
    assert stage.get("/x") == (200, "<p>")
    with pytest.raises(TooMany):
        stage.get("/x")


def test_the_switch_goes_back_to_old_even_after_being_blocked(monkeypatch):
    rests, turned = [], []

    def turn(mode):
        turned.append(mode)
        if len(turned) < 3:
            raise TooMany

    monkeypatch.setattr("tools.qa.stage_same.time.sleep", rests.append)
    back_to_old(turn)
    assert (turned, rests) == (["old"] * 3, [300, 300])


@pytest.mark.parametrize(("body", "blank"), [(["DIV|class=erp-completion|"], []), ([], ["처음"])])
def test_스테이징_견주기는_본문을_못_찾은_장면을_적는다(body: list[str], blank: list[str]) -> None:
    class Page:
        def goto(self, *_: object, **__: object) -> None: ...

        def wait_for_timeout(self, _: int) -> None: ...

        def wait_for_function(self, _: str) -> None: ...

        def evaluate(self, _: str, screen: object = None) -> list[str] | None:
            return [*body, "초점=BODY", "주소=/x"] if screen else None

    assert walk(Page(), profile_of("completion"), [], []).blank == blank


def test_the_first_page_on_staging_uses_a_number_that_exists_there(monkeypatch):
    """준비물의 번호가 든 첫 화면은 스테이징에 없다. 표가 찾아 준 주소로 스위치를 확인하고 화면도 연다."""
    opened = []
    profile = replace(profile_of("completion"), page="/edit/12", stage_page=lambda get: f"/edit/{get('/list')[1]}")
    monkeypatch.setattr(stage_same, "profile_of", lambda _area: profile)
    monkeypatch.setattr(stage_same, "Stage", lambda: SimpleNamespace(get=lambda _path: (200, "4841")))
    monkeypatch.setattr(stage_same, "AreaSwitch",
                        lambda _boss, _area, page, _mark, viewer: opened.append(page) or SimpleNamespace(turn=lambda *_, **__: None))
    monkeypatch.setattr(stage_same, "compare_api", lambda _stage, _turn, chosen, _folder: opened.append(chosen.page) or 0)
    assert stage_same.run("completion", "api", [], Path()) == 0
    assert opened == ["/edit/4841", "/edit/4841"]
