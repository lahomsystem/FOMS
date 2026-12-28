"""시험 고르기 — GitHub 에서 먼저 통과시킬 푸시인지, 그동안 PC 가 맡을 시험은 무엇인지.

설계서 docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2. GitHub 가 못 하는 시험 찾기 자체는 test_pc_only_tests.py 가 본다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "tools/harness") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools/harness"))

import github_first as first  # noqa: E402
import smoke_select as sel  # noqa: E402

TREE = {
    "models.py": "X = 1\n",
    "tests/conftest.py": "from tests import _helper\n",
    "tests/_helper.py": "Y = 1\n",
    "tests/domains/test_plain.py": "def test_a(): pass\n",
    "tests/domains/test_browser.py": "from playwright.sync_api import sync_playwright\n",
    "tests/harness/test_ps.py": "import pytest\n@pytest.mark.skipif(sys.platform != 'win32', reason='x')\ndef test_w(): pass\n",
    "migrations/versions/x.py": "revision = 'x'\n",
    "foms/web/page.py": "Z = 1\n",
}


@pytest.fixture()
def tree(tmp_path: Path) -> Path:
    for rel, text in TREE.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def test_모든_화면에_닿는_파일이면_까닭과_PC_가_맡을_시험을_낸다(tree: Path) -> None:
    res = sel.select(["models.py", "foms/web/page.py"], tree, {})
    assert "models.py" in res["github_first"]
    assert res["pc_share"] == ["tests/domains/test_browser.py"]  # 하네스 시험은 이번 푸시가 고르지 않았다
    assert "tests/domains/test_plain.py" in res["tests"]  # 몫만 달라고 하지 않으면 고르기는 그대로다


def test_시험을_돌리는_바탕을_고쳤으면_윈도우_시험도_PC_가_맡는다(tree: Path) -> None:
    assert sel.select(["pytest.ini"], tree, {})["pc_share"] == ["tests/domains/test_browser.py", "tests/harness/test_ps.py"]


@pytest.mark.parametrize("path", ["foms/web/page.py", "migrations/versions/x.py", "tests/_helper.py", "docs/a.md"])
def test_다른_파일만_고친_푸시는_GitHub_로_먼저_가지_않는다(tree: Path, path: str) -> None:
    res = sel.select([path], tree, {}, pc_share_only=True)
    assert (res["github_first"], res["pc_share"]) == ("", [])
    assert res["tests"] == sel.select([path], tree, {})["tests"]  # 몫만 달라고 해도 줄이지 않는다


def test_몫만_달라고_하면_GitHub_가_못_하는_시험만_남긴다(tree: Path) -> None:
    res = sel.select(["models.py"], tree, {}, pc_share_only=True)
    assert res["tests"] == res["pc_share"] == ["tests/domains/test_browser.py"]
    assert res["why"] == {"GitHub 가 못 하는 시험": 1} and "models.py" in res["notes"][0]


def test_환경_변수로_몫만_고르고_이름이_부르는_쪽과_같다(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    assert sel.PC_SHARE_ENV == first.PC_SHARE_ENV
    monkeypatch.setenv(first.PC_SHARE_ENV, "1")
    assert sel.main(["--json", "--paths", "models.py"]) == 0
    res = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert res["tests"] == res["pc_share"] and 0 < res["after_rules"] < 100
