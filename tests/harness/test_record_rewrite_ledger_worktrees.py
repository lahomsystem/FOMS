"""rebase 뒤 새 커밋 번호 이어 적기 — 모든 작업 폴더 원장을 본다(설계서 2026-12-08 push-guard-rebase-ledger F2).

되돌리면 실패: 메인 원장에만 적힌 커밋을 다른 폴더에서 rebase 하면 새 번호가 안 적힘 · 들여온(imported) 칸이 이어 적히지
않음 · 주인을 못 찾은 [skip] 이 rebase 한 폴더 안에만 남아 폴더를 지우면 사라짐 · 원장이 없던 폴더에 파일이 새로 생김.
그대로여야 하는 것: 내 것 + 남의 것 squash 는 거부 · 원장에 없는 커밋은 안 적힘.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
sys.path.insert(0, str(HARNESS))

import record_rewrite_ledger as rrl  # noqa: E402
import session_commit_ledger as scl  # noqa: E402

SID, OTHER = "sess-mine", "sess-other"
OLD1, OLD2, NEW = "a" * 40, "b" * 40, "c" * 40
OWNER_RUN = rrl.RewriteContext("rebase", SID)  # 돌린 세션 = 옛 주인


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8",
    )


@pytest.fixture
def folders(tmp_path: Path) -> dict[str, Path]:
    """메인 저장소 + 직접 만든 작업 폴더 둘(`wa` 는 원장 파일 없음, `wb` 는 원장이 있음)."""
    main = tmp_path / "main"
    main.mkdir()
    _git(main, "init", "-q", "-b", "deploy")
    (main / "x").write_text("x", encoding="utf-8")
    _git(main, "add", "x")
    _git(main, "commit", "-q", "-m", "base")
    wa, wb = tmp_path / "wa", tmp_path / "wb"
    _git(main, "worktree", "add", "-q", "--detach", str(wa), "HEAD")
    _git(main, "worktree", "add", "-q", "--detach", str(wb), "HEAD")
    return {"main": main, "wa": wa, "wb": wb}


def _shas(root: Path, sid: str = SID) -> list[str]:
    return scl.session_shas(str(root), sid)


def _imported(root: Path, sid: str = SID) -> list[str]:
    return scl.session_imported_shas(str(root), sid)


def _main_log(folders: dict[str, Path]) -> str:
    path = folders["main"] / rrl.REWRITE_LOG
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_old_sha_only_in_main_ledger_is_carried_when_rebased_in_other_folder(folders) -> None:
    scl.append_commit(str(folders["main"]), SID, OLD1)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}"], OWNER_RUN) == 1
    assert scl.sha_in_list(NEW, _shas(folders["main"]))
    assert not Path(scl.ledger_path(str(folders["wa"]))).exists()  # 원장이 없던 폴더에 파일을 새로 만들지 않는다


def test_every_ledger_that_holds_the_old_sha_gets_the_new_one(folders) -> None:
    scl.append_commit(str(folders["main"]), SID, OLD1)
    scl.append_commit(str(folders["wb"]), SID, OLD1)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}"], OWNER_RUN) == 1
    assert scl.sha_in_list(NEW, _shas(folders["main"]))
    assert scl.sha_in_list(NEW, _shas(folders["wb"]))


def test_unowned_commit_is_skipped_and_logged_in_main_with_folder_path(folders) -> None:
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}"], OWNER_RUN) == 0
    log = _main_log(folders)
    assert "[skip]" in log and NEW[:10] in log and "wa" in log
    assert not Path(scl.ledger_path(str(folders["main"]))).exists()
    assert not Path(scl.ledger_path(str(folders["wa"]))).exists()


def test_skip_note_survives_removing_the_rebased_folder(folders) -> None:
    rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}"], OWNER_RUN)
    assert "[skip]" in _main_log(folders)
    assert not (folders["wa"] / rrl.REWRITE_LOG).exists()  # 그 폴더에는 기록을 남기지 않는다


def test_imported_old_sha_is_carried_into_imported_not_shas(folders) -> None:
    scl.append_imported(str(folders["main"]), SID, OLD1)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}"], OWNER_RUN) == 1
    assert scl.sha_in_list(NEW, _imported(folders["main"]))
    assert not scl.sha_in_list(NEW, _shas(folders["main"]))


def test_squash_of_mine_and_imported_goes_to_imported(folders) -> None:
    scl.append_commit(str(folders["main"]), SID, OLD1)
    scl.append_imported(str(folders["main"]), SID, OLD2)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}", f"{OLD2} {NEW}"], OWNER_RUN) == 1
    assert scl.sha_in_list(NEW, _imported(folders["main"]))
    assert not scl.sha_in_list(NEW, _shas(folders["main"]))


def test_squash_of_mine_and_someone_elses_is_refused(folders) -> None:
    scl.append_commit(str(folders["main"]), SID, OLD1)
    scl.append_commit(str(folders["main"]), OTHER, OLD2)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}", f"{OLD2} {NEW}"], OWNER_RUN) == 0
    assert not scl.sha_in_list(NEW, _shas(folders["main"]) + _shas(folders["main"], OTHER))
    assert "[refuse]" in _main_log(folders)


def test_squash_of_mine_and_unrecorded_is_refused(folders) -> None:
    scl.append_commit(str(folders["main"]), SID, OLD1)
    assert rrl.process_rewrite(str(folders["wa"]), [f"{OLD1} {NEW}", f"{OLD2} {NEW}"], OWNER_RUN) == 0
    assert not scl.sha_in_list(NEW, _shas(folders["main"]))
