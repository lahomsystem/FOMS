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
from tools.qa.motion import compare_motion, read_motion
from tools.qa.states import STATES, in_state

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
        assert out.count(" · ".join(["움직임 2개 같음", *(f"{name} 같음" for name in STATES)])) == 2, out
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


def test_a_look_that_shows_only_in_another_state_is_seen(tmp_path: Path) -> None:
    """움직임 · 인쇄 · 크기 바꿈 · 어두운 화면에서만 걸리는 모양이 빠지면, 평소 모양이 같아도 저마다 다르다고 한다."""
    code, out = _run(tmp_path / "states", "--new-env", "QA_PROBE_PLANT=motion,print,size,dark")
    assert code == 1, out
    scenes = [line for line in out.splitlines() if line.startswith("다름")]
    assert len(scenes) == 2 and all("가운데 0 다름" in line for line in scenes), out
    assert all(f"{name} 1 다름" in line for line in scenes for name in ("움직임", *STATES)), out
    for found in ("움직임 p#motion | transition-property: color -> all; transition-duration: 0.2s -> 0s", "인쇄 p#print | ", "rgb(1, 2, 3) -> rgb(0, 0, 0)",
                  "크기 바꿈 p#size | ", "font-size: 13px -> 16px", "어두운 화면 p#dark | ", "rgb(4, 5, 6) -> rgb(0, 0, 0)"):
        assert found in out, out


def test_a_menu_measured_again_a_moment_later_is_read_after_that() -> None:
    """글자 크기가 바뀌고 0.12초 뒤에 메뉴 높이를 다시 재는 화면은, 바꿨을 때도 되돌렸을 때도 다 잰 뒤에 읽는다."""
    with sync_playwright() as pw:
        page = make_context(pw, "pc").new_page()
        page.set_content('''<nav style="font-size: calc(10px * var(--foms-fs, 1)); height: 10em"></nav><script>
            const nav = document.querySelector("nav");
            const measure = () => { document.title = nav.offsetHeight; };
            let timer = 0;
            new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(measure, 120); }).observe(nav);
            measure();
        </script>''')
        titles = [page.title()]
        with in_state(page, "크기 바꿈"):
            titles.append(page.title())
        titles.append(page.title())
    assert titles == ["100", "130", "100"]


def test_only_a_resized_screen_forgives_less_than_a_pixel() -> None:
    """크기를 바꾼 화면은 0.02픽셀 차이를 같다고 하고 2픽셀은 다르다고 한다. 평소 화면은 0.02픽셀도 다르다고 한다."""
    seen = {}
    with sync_playwright() as pw:
        page = make_context(pw, "pc").new_page()
        for width in ("194.61px", "194.59px", "196.61px"):
            page.set_content(f"<button style='width: {width}; box-sizing: border-box'>가</button>")
            seen[width] = [page.evaluate(same_styles.ELEMENTS, rough) for rough in (True, False)]
    first, close, far = seen.values()
    assert first[0] == close[0] and first[0] != far[0]
    assert first[1] != close[1]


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


def test_a_movement_left_out_is_seen_though_the_screen_stands_still() -> None:
    """움직임을 꺼 둔 화면에서도 빠진 transition 과 이름이 바뀐 animation 을 잡고, 같은 두 화면은 같다고 한다."""
    quiet = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important } }"
    whole = "#a { transition: color 0.2s } #b::before { content: 'x'; animation: spin 1s } @keyframes spin { to { opacity: 0 } }"
    styles = (whole, whole, whole.replace("transition: color 0.2s", ""), whole.replace("animation: spin", "animation: turn"))
    seen = []
    with sync_playwright() as pw:
        page = make_context(pw, "pc").new_page()
        page.emulate_media(reduced_motion="reduce")
        for style in styles:
            page.set_content(f"<style>{quiet}{style}</style><p id='a'>가</p><p id='b'>나</p>")
            page.add_style_tag(content=same_styles.STILL)
            seen.append(read_motion(page, same_styles.STILL))
            still = page.evaluate("[matchMedia('(prefers-reduced-motion: reduce)').matches, getComputedStyle(document.querySelector('#a')).transitionDuration]")
            assert still == [True, "0s"]
    old, *news = seen
    same, no_transition, renamed = (compare_motion(old, new, ["p#a", "p#b"], 5) for new in news)
    assert same == ("움직임 2개 같음", [])
    assert no_transition[0] == renamed[0] == "움직임 1 다름"
    assert "p#a | " in no_transition[1][0] and "transition-duration: 0.2s -> 0s" in no_transition[1][0]
    assert renamed[1] == ["움직임 p#b | ::before animation-name: spin -> turn"]
