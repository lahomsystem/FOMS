"""올린 뒤 화면 확인 안내(`push_followup`) 시험 — 두 올리기 도구를 임시 저장소 + bare origin 으로 돌린다."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from deploy_push_support import commit, dp, git, origin_head, run, world  # noqa: F401 — world 는 pytest 장치

import push_followup as pf  # noqa: E402 — 위에서 tools/harness 를 경로에 넣는다
import push_own_session_commits as own_push  # noqa: E402

HEAD_LINE = "[화면 확인]"
JUDGE = "판정 일꾼(mockup-judge)을 부르십시오"


def _add(repo: Path, *names: str) -> str:
    """파일 여러 개를 커밋 하나로."""
    for name in names:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(f"{name}\n", encoding="utf-8")
        git(repo, "add", name)
    git(repo, "commit", "-q", "-m", "c")
    return git(repo, "rev-parse", "HEAD")


def _screens(count: int) -> list[str]:
    return [f"templates/p{i}.html" for i in range(count)]


# ---------------------------------------------------------------- 글

def test_no_screen_files_no_text() -> None:
    files = [f"foms/a{i}.py" for i in range(9)] + ["static/img/x.png", "docs/templates/a.html"]
    assert pf.message(files) == ""


def test_lists_eight_then_counts_the_rest() -> None:
    text = pf.message(_screens(11))
    assert "화면 파일 11개" in text and "띄워서 눌러 보십시오" in text
    assert text.count("  - templates/") == 8 and "그 밖에 3개" in text
    assert "그 밖에" not in pf.message(_screens(8))
    assert JUDGE not in text  # 서버 파일이 없으면 판정 일꾼 줄도 없다


@pytest.mark.parametrize(("server", "judged"), [
    (["foms/a.py", "models.py"], True),
    (["foms/a.py"], False),  # 합쳐 다섯 개
    (["tests/t.py", "tools/harness/h.py", "docs/d.py", "foms/x.md"], False),  # 서버 파일이 아니다
])
def test_judge_line_needs_server_files_and_six(server: list[str], judged: bool) -> None:
    files = ["static/css/a.css", "static/js/b.js", "templates/c.html", "templates/d.html", *server]
    assert (JUDGE in pf.message(files)) is judged


# ---------------------------------------------------------------- deploy_push

def test_deploy_push_announces_only_my_files_after_rebase(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    _add(world["other"], "templates/other.html")
    git(world["other"], "push", "-q", "origin", "deploy")
    _add(world["me"], "templates/내 화면.html", "foms/a.py")
    assert run(world) == 0
    out = capsys.readouterr().out
    assert "  - templates/내 화면.html" in out and "other.html" not in out  # 남이 먼저 올린 것은 빼고


@pytest.mark.parametrize("name", ["m.txt", None])
def test_deploy_push_silent_without_screen_files_or_commits(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], name: str | None,
) -> None:
    if name:
        commit(world["me"], name, "x\n")
    assert run(world) == 0
    assert HEAD_LINE not in capsys.readouterr().out


def test_deploy_push_silent_on_dry_run(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    _add(world["me"], "templates/a.html")
    before = origin_head(world)
    assert run(world, dry_run=True) == 0
    assert origin_head(world) == before and HEAD_LINE not in capsys.readouterr().out


def test_deploy_push_silent_when_push_fails(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    _add(world["me"], "templates/a.html")
    monkeypatch.setattr(dp, "_push_once", lambda root, dry: dp._git(root, "push", "origin", "없는가지"))
    assert run(world) == 1
    assert HEAD_LINE not in capsys.readouterr().out


def _break(monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    if how == "import":
        monkeypatch.setitem(sys.modules, "push_followup", None)  # 불러오기부터 실패
        return

    def boom(*a: object) -> None:
        raise RuntimeError("깨짐")

    monkeypatch.setattr(pf, "announce", boom)


@pytest.mark.parametrize("how", ["import", "call"])
def test_deploy_push_exit_code_survives_broken_followup(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, how: str,
) -> None:
    sha = _add(world["me"], "templates/a.html")
    _break(monkeypatch, how)
    assert run(world) == 0 and origin_head(world) == sha
    captured = capsys.readouterr()
    assert "안내를 만들지 못했습니다" in captured.err and "ci_watch.py" in captured.out


# ---------------------------------------------------------------- push_own_session_commits

def _own_push(world: dict[str, Path], tmp_path: Path, sha: str) -> int:
    return own_push.push_own_commits(str(world["me"]), [sha], worktree_parent=str(tmp_path / "wts"))


def test_own_push_announces_only_picked_commit(
    world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    _add(world["me"], "templates/foreign.html")
    mine = _add(world["me"], "static/js/mine.js")
    assert _own_push(world, tmp_path, mine) == 0
    out = capsys.readouterr().out
    assert "  - static/js/mine.js" in out and "foreign.html" not in out


@pytest.mark.parametrize("how", ["import", "call"])
def test_own_push_exit_code_survives_broken_followup(
    world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch, how: str,
) -> None:
    mine = _add(world["me"], "static/js/mine.js")
    _break(monkeypatch, how)
    assert _own_push(world, tmp_path, mine) == 0
    assert "안내를 만들지 못했습니다" in capsys.readouterr().err
    assert git(world["origin"], "show", "deploy:static/js/mine.js")


def test_own_push_silent_when_push_fails(
    world: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _add(world["me"], "static/js/mine.js")
    git(world["me"], "remote", "set-url", "--push", "origin", str(tmp_path / "없는저장소"))
    assert _own_push(world, tmp_path, mine) == 1
    assert HEAD_LINE not in capsys.readouterr().out
