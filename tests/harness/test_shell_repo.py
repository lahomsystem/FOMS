"""Bash 명령이 도는 저장소 찾기 `shell_repo()` (설계서 2026-12-11 U7c).

임시 git 저장소 둘(메인 · 작업 폴더, 같은 origin)과 남의 저장소(다른 origin)로 돈다.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import guard_policy  # noqa: E402
import pre_command_head as pch  # noqa: E402
from effective_repo import same_repo  # noqa: E402


def _init(path: Path, origin: str) -> Path:
    path.mkdir(parents=True)
    for args in (("init", "-q"), ("remote", "add", "origin", origin)):
        subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)
    return path


@pytest.fixture()
def repos(tmp_path: Path):
    main = _init(tmp_path / "main", "https://example.com/foms.git")
    work = _init(tmp_path / "work", "https://example.com/foms.git")
    other = _init(tmp_path / "other", "https://example.com/else.git")
    (main / "sub").mkdir()
    return main, work, other


def _fwd(path: Path) -> str:
    return str(path).replace("\\", "/")


def test_cd_then_sed_gives_workdir_root(repos):
    main, work, _ = repos
    got = pch.shell_repo(f"cd {_fwd(work)} && sed -i s/a/b/ x.txt", str(main), str(main))
    assert got is not None and same_repo(got, str(work))


def test_pushd_counts_like_cd(repos):
    main, work, _ = repos
    got = pch.shell_repo(f"pushd {_fwd(work)} && ls", str(main), str(main))
    assert got is not None and same_repo(got, str(work))


def test_git_dash_c_commit_equals_command_repo(repos):
    main, work, _ = repos
    cmd = f"git -C {_fwd(work)} commit -m x"
    expected = pch.command_repo(cmd, ("commit",), str(main), str(main))
    assert expected is not None
    assert pch.shell_repo(cmd, str(main), str(main)) == expected


def test_commit_after_cd_equals_command_repo(repos):
    main, work, _ = repos
    cmd = f"cd {_fwd(work)} && git commit -m x"
    expected = pch.command_repo(cmd, ("commit",), str(main), str(main))
    assert pch.shell_repo(cmd, str(main), str(main)) == expected
    assert same_repo(expected, str(work))


def test_without_cd_uses_payload_cwd_root(repos):
    main, work, _ = repos
    got = pch.shell_repo("sed -i s/a/b/ x.txt", str(work / "."), str(main))
    assert got is not None and same_repo(got, str(work))


def test_without_cd_and_cwd_uses_project_root(repos):
    main, _, _ = repos
    got = pch.shell_repo("ls", None, str(main))
    assert got is not None and same_repo(got, str(main))


def test_subfolder_cwd_gives_repo_root(repos):
    main, _, _ = repos
    got = pch.shell_repo("ls", str(main / "sub"), str(main))
    assert got is not None and same_repo(got, str(main))


def test_other_origin_is_none(repos):
    main, _, other = repos
    assert pch.shell_repo(f"cd {_fwd(other)} && ls", str(main), str(main)) is None
    assert pch.shell_repo("ls", str(other), str(main)) is None


def test_cd_inside_quotes_is_not_counted(repos):
    main, work, _ = repos
    cmd = f'echo "cd {_fwd(work)}" && ls'
    got = pch.shell_repo(cmd, str(main), str(main))
    assert got is not None and same_repo(got, str(main))
    assert guard_policy.first_cd_dir(cmd) is None


def test_first_cd_wins(repos):
    main, work, other = repos
    cmd = f"cd {_fwd(work)} && cd {_fwd(other)} && ls"
    got = pch.shell_repo(cmd, str(main), str(main))
    assert got is not None and same_repo(got, str(work))


def test_unresolvable_cd_is_none(repos):
    main, _, _ = repos
    assert pch.shell_repo("cd - && ls", str(main), str(main)) is None
    assert pch.shell_repo("cd && ls", str(main), str(main)) is None


def test_not_a_folder_is_none(repos):
    main, _, _ = repos
    assert pch.shell_repo("cd nowhere-xyz && ls", str(main), str(main)) is None


def test_first_cd_dir_values():
    assert guard_policy.first_cd_dir("ls && pushd /a/b; cd /c") == "/a/b"
    assert guard_policy.first_cd_dir("ls") is None
    assert guard_policy.first_cd_dir("") is None


def test_existing_functions_unchanged(repos):
    main, work, _ = repos
    assert guard_policy.git_command_dir(f"cd {_fwd(work)} && git commit -m x", "commit") == _fwd(work)
    assert guard_policy.git_command_dir("git -C /z commit -m x", "commit") == "/z"
    assert guard_policy.git_command_dir("sed -i x y", "commit") is None
