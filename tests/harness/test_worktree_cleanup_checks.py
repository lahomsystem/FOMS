"""작업 폴더 정리 판정 — 운영에만 있는 커밋 · 번호가 바뀐 커밋 · 최근 사용 · 관리 밖 파일."""
from pathlib import Path

import pytest

from tests.harness.test_session_worktree import NOW, _commit, _git, _make_wt, _run, repo  # noqa: F401


def _push_to(repo: Path, target: str, sha: str) -> None:
    """`sha` 를 원격 `target` 가지로 올린다."""
    _git(repo, "push", "origin", f"{sha}:refs/heads/{target}")


def _land_with_new_id(repo: Path, sha: str) -> None:
    """다른 커밋을 먼저 얹은 뒤 cherry-pick 으로 올린다 — 내용은 같고 번호가 바뀐다."""
    _commit(repo, "other.txt", "other window")
    _git(repo, "cherry-pick", sha)
    _git(repo, "push", "origin", "deploy")


def _leftover(repo: Path, tmp_path: Path, folder: str, branch: str) -> Path:
    """올리기 도구가 남긴 것과 같은 모양의 폴더."""
    wt = tmp_path / "wts" / folder
    _git(repo, "worktree", "add", "-B", branch, str(wt), "origin/deploy")
    return wt


def test_removes_when_commit_landed_with_new_id(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    wt = _make_wt(repo, tmp_path, "c1")
    _land_with_new_id(repo, _commit(wt, "b.txt", "work"))
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert not wt.exists(), r.stdout + r.stderr
    assert "가지는 남김" in r.stdout
    assert _git(repo, "branch", "--list", "session/c1")  # 되살릴 길


def test_keeps_when_only_some_commits_landed(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    wt = _make_wt(repo, tmp_path, "c2")
    _land_with_new_id(repo, _commit(wt, "b.txt", "landed"))
    _commit(wt, "c.txt", "not landed")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and "unmerged" in r.stdout


def test_keeps_when_same_file_landed_with_different_content(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    wt = _make_wt(repo, tmp_path, "c3")
    _commit(wt, "b.txt", "same title")
    (repo / "b.txt").write_text("다른 내용", encoding="utf-8")
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-m", "same title")
    _git(repo, "push", "origin", "deploy")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and "unmerged" in r.stdout


def test_keeps_when_merge_commit_hides_content(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    """`git cherry` 는 합치기 커밋을 건너뛴다 — 거기서 고친 내용이 있으면 남겨야 한다."""
    wt = _make_wt(repo, tmp_path, "c4")
    _land_with_new_id(repo, _commit(wt, "b.txt", "landed"))
    _git(wt, "fetch", "origin", "deploy")
    _git(wt, "merge", "--no-commit", "--no-ff", "origin/deploy")
    (wt / "only_here.txt").write_text("합치며 고친 내용", encoding="utf-8")
    _git(wt, "add", "only_here.txt")
    _git(wt, "commit", "-m", "merge")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and "unmerged" in r.stdout


def test_removes_when_only_production_has_it(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    wt = _make_wt(repo, tmp_path, "c5")
    _push_to(repo, "production", _commit(wt, "b.txt", "promoted"))
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert not wt.exists(), r.stdout + r.stderr


def test_default_keeps_recently_used(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    wt = _make_wt(repo, tmp_path, "c6")
    r = _run(repo, "cleanup", "--remove")
    assert wt.exists() and "최근에 씀" in r.stdout


def test_idle_hours_reads_last_line_not_file_time(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    import worktree_cleanup_checks as wcc

    wt = _make_wt(repo, tmp_path, "c7")
    log = Path(_git(wt, "rev-parse", "--absolute-git-dir")) / "logs" / "HEAD"
    zero = "0" * 40
    log.write_text(f"{zero} {zero} t <t@t> 1000000 +0900\tcommit: old\n", encoding="utf-8")
    assert wcc.idle_hours(wt, now=1000000 + 7200) == pytest.approx(2)
    log.write_text("", encoding="utf-8")
    assert wcc.idle_hours(wt) is None


def test_keeps_ignored_photo_until_told(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    (repo / ".gitignore").write_text("uploads/\n.env\n__pycache__/\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore rules")
    _git(repo, "push", "origin", "deploy")
    (repo / ".env").write_text("A=1", encoding="utf-8")
    wt = _make_wt(repo, tmp_path, "c8")
    (wt / "__pycache__").mkdir()
    (wt / "__pycache__" / "x.pyc").write_text("x", encoding="utf-8")
    r = _run(repo, "cleanup", *NOW)
    assert "[removable]" in r.stdout, r.stdout  # 똑같은 .env 사본 · 캐시는 걸리지 않는다
    (wt / "uploads").mkdir()
    (wt / "uploads" / "사진.jpg").write_text("x", encoding="utf-8")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and "uploads/사진.jpg" in r.stdout
    _run(repo, "cleanup", "--remove", "--discard-ignored", *NOW)
    assert not wt.exists()


def test_keeps_changed_env(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    (repo / ".gitignore").write_text(".env\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore")
    _git(repo, "push", "origin", "deploy")
    (repo / ".env").write_text("A=1", encoding="utf-8")
    wt = _make_wt(repo, tmp_path, "c9")
    (wt / ".env").write_text("A=2", encoding="utf-8")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and ".env" in r.stdout


@pytest.mark.parametrize("folder,branch,gone", [
    ("foms-prod-own-1-2", "promote/own-1-2", True),
    ("foms-deploy-own-1-2", "tmp/own-deploy-1-2", True),
    ("foms-prod-own-1-3", "feature/mine", False),  # 이름만 같고 가지는 사람이 만든 것
    ("foms-promo-hand", "promote/own-9", False),
])
def test_push_leftovers(repo: Path, tmp_path: Path, folder: str, branch: str, gone: bool) -> None:  # noqa: F811
    wt = _leftover(repo, tmp_path, folder, branch)
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() is not gone, r.stdout + r.stderr


def test_leftover_names_match_push_tools() -> None:
    """올리기 도구가 이름을 바꾸면 여기서 깨져 알려 준다."""
    import worktree_cleanup_checks as wcc

    src = "".join((Path(wcc.__file__).parent / f).read_text(encoding="utf-8")
                  for f in ("promote_own_to_production.py", "push_own_session_commits.py"))
    for folder, branch in wcc.PUSH_LEFTOVERS:
        assert f'f"{folder}{{stamp}}"' in src and f'f"{branch}{{stamp}}"' in src

def test_복사해_준_설정_파일은_메인과_같을_때만_걸리지_않는다(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    (repo / ".gitignore").write_text(".claude/settings.local.json\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore settings")
    _git(repo, "push", "origin", "deploy")
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "settings.local.json").write_text('{"a": 1}', encoding="utf-8")
    wt = _make_wt(repo, tmp_path, "c10")
    (wt / ".claude").mkdir(exist_ok=True)
    (wt / ".claude" / "settings.local.json").write_text('{"a": 2}', encoding="utf-8")
    r = _run(repo, "cleanup", "--remove", *NOW)
    assert wt.exists() and "settings.local.json" in r.stdout  # 고쳐 쓴 설정은 지키고 알린다
    (wt / ".claude" / "settings.local.json").write_text('{"a": 1}', encoding="utf-8")
    _run(repo, "cleanup", "--remove", *NOW)
    assert not wt.exists()  # 메인과 똑같은 사본이면 폴더를 치운다
