"""화면 비교 도구(tools/qa/same_styles.py)를 시험한다: 눌러야 나오는 글이 달라진 것까지 잡아야 한다."""
from __future__ import annotations

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
from playwright.sync_api import sync_playwright

from tools.qa import same_styles
from tools.qa.mockup_extract import make_context

ROOT = Path(__file__).resolve().parents[2]


def _run(folder: Path, *more: str) -> tuple[int, str]:
    folder.mkdir()
    listed = folder / "visits.txt"
    listed.write_text("/qa-probe/page\n/qa-probe/page >> #open\n", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-X", "utf8", same_styles.__file__, "--old", str(ROOT), "--new", str(ROOT), "--data", "compare_probe",
         "--sizes", "pc", "--clock", "2026-12-01T09:00:00+09:00", "--urls", str(listed), *more],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout + done.stderr


def test_only_the_screen_after_the_click_is_different(tmp_path: Path) -> None:
    """같은 코드와 클래스 이름만 바꾼 것은 같고, 누른 뒤의 글만 바꾸면 누른 화면에서만 다르다고 한다."""
    with ThreadPoolExecutor(3) as pool:
        same = pool.submit(_run, tmp_path / "same")
        renamed = pool.submit(_run, tmp_path / "renamed", "--new-env", "QA_PROBE_PLANT=renamed")
        planted = pool.submit(_run, tmp_path / "planted", "--new-env", "QA_PROBE_PLANT=click")
    for alike in (same, renamed):
        code, out = alike.result()
        assert code == 0, out
    code, out = planted.result()
    assert code == 1, out
    different = [line for line in out.splitlines() if line.startswith("다름")]
    assert len(different) == 1 and "#open" in different[0], out


def test_a_part_removed_on_purpose_can_be_left_out(tmp_path: Path) -> None:
    """한쪽 화면에만 있는 글은 다르다고 하고, `--without` 으로 빼면 나머지는 같다고 한다."""
    with ThreadPoolExecutor(2) as pool:
        whole = pool.submit(_run, tmp_path / "whole", "--new-env", "QA_PROBE_PLANT=extra")
        without = pool.submit(_run, tmp_path / "without", "--new-env", "QA_PROBE_PLANT=extra", "--without", "#extra")
    code, out = whole.result()
    assert code == 1, out
    code, out = without.result()
    assert code == 0, out


def test_an_element_that_only_changed_its_class_name_looks_the_same() -> None:
    """`style` 을 클래스로 바꾼 요소는 모양과 글이 같으면 같은 것이다. 모양 · 글 · 태그 · id 가 다르면 다르다."""
    old = [["div#box.container", "너비 640", "", "", "승인"]]
    assert same_styles.looks(old) == same_styles.looks([["div#box.container.operations-approval", *old[0][1:]]])
    for other in (["div#box.container", "너비 700", "", "", "승인"], ["div#box.container", "너비 640", "", "", "거절"],
                  ["span#box.container", "너비 640", "", "", "승인"], ["div#other.container", "너비 640", "", "", "승인"]):
        assert same_styles.looks(old) != same_styles.looks([other]), other


def test_waits_while_too_many_ports_are_still_held(monkeypatch: pytest.MonkeyPatch) -> None:
    """쓰고 난 연결 번호가 많이 쌓여 있으면 풀릴 때까지 쉬었다가 이어 간다."""
    tables = [b"TIME_WAIT\n" * same_styles.BUSY_PORTS, b"TIME_WAIT\n"]
    naps: list[int] = []
    monkeypatch.setattr(same_styles, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(same_styles, "time", SimpleNamespace(sleep=naps.append))
    monkeypatch.setattr(same_styles, "subprocess",
                        SimpleNamespace(run=lambda *_, **__: SimpleNamespace(stdout=tables.pop(0))))
    same_styles.wait_for_ports()
    assert len(naps) == 1 and not tables


def test_a_button_that_cannot_be_pressed_is_reported_not_fatal() -> None:
    """없는 단추와 다른 것에 가려진 단추는 까닭을 돌려주고, 멀쩡한 단추는 눌린다."""
    with sync_playwright() as pw:
        page = make_context(pw, "pc").new_page()
        page.set_default_timeout(1_500)
        page.set_content('<button id="free" onclick="this.textContent = 1">가</button><button id="under">나</button>'
                         '<div id="lid" style="position:fixed;left:0;right:0;top:60px;bottom:0"></div>'
                         '<style>#under{position:absolute;top:100px}</style>')
        assert same_styles.press(page, "#free") == ""
        assert page.inner_text("#free") == "1"
        assert same_styles.press(page, "#gone") == "#gone 없음"
        assert same_styles.press(page, "#under").startswith('#under 가려짐(<div id="lid"')


def test_a_button_on_a_page_wider_than_the_phone_is_pressed() -> None:
    """화면이 옆으로 넘쳐도 가려지지 않은 단추는 눌리고, 가려진 단추는 여전히 까닭을 돌려준다."""
    with sync_playwright() as pw:
        page = make_context(pw, "phone").new_page()
        page.set_default_timeout(1_500)
        page.set_content('<meta name="viewport" content="width=device-width, initial-scale=1"><p id="long">긴 글</p>'
                         '<div style="height:3000px"></div><button id="low" onclick="this.textContent = 1">가</button>'
                         '<svg width="50" height="50"><rect id="bar" width="50" height="50" onclick="this.id = `hit`"/></svg>'
                         '<div style="position:relative"><button id="under">나</button>'
                         '<i id="lid" style="position:absolute;inset:0"></i></div><div style="height:3000px"></div>')
        page.evaluate("document.querySelector('#long').style.width = '1200px'")
        assert same_styles.press(page, "#low") == ""
        assert page.inner_text("#low") == "1"
        assert same_styles.press(page, "#bar") == ""
        assert page.locator("#hit").count() == 1
        assert "가려짐" in same_styles.press(page, "#under")
