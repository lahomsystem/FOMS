"""올리기 명령 · 되돌리기 시험이 함께 쓰는 도구 — 임시 git 저장소 + bare origin 만들기 · git 부르기 · 멈춘 rebase 꾸미기."""
from __future__ import annotations

import subprocess
import sys
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import deploy_push as dp  # noqa: E402

ME = ("-c", "user.email=t@t", "-c", "user.name=t")
SID = "cd428df6-1111-2222"


@dataclass
class Scope:
    kind: str
    label: str = ""


def own(root: str, sid: Any, extra: Any) -> Scope:
    return Scope("own")


def foreign(root: str, sid: Any, extra: Any) -> Scope:
    return Scope("foreign", "남의 커밋 3개가 섞였습니다")


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *ME, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return proc.stdout.strip()


def commit(repo: Path, name: str, text: str, msg: str = "c") -> str:
    (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def clone(origin: Path, dest: Path) -> Path:
    subprocess.run(["git", "clone", "-q", "-b", "deploy", str(origin), str(dest)], check=True)
    # CI 기계에는 git 이름 · 메일이 없다 — deploy_push 안의 rebase 가 "empty ident" 로 멈추지 않게 저장소에 적는다
    git(dest, "config", "user.email", "t@t")
    git(dest, "config", "user.name", "t")
    return dest


@pytest.fixture()
def world(tmp_path: Path) -> dict[str, Path]:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "deploy", str(origin)], check=True)
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "deploy")
    git(seed, "remote", "add", "origin", str(origin))
    commit(seed, "a.txt", "one\n", "seed")
    git(seed, "push", "-q", "origin", "deploy")
    return {"origin": origin, "me": clone(origin, tmp_path / "me"), "other": clone(origin, tmp_path / "other")}


def origin_head(w: dict[str, Path]) -> str:
    return git(w["origin"], "rev-parse", "deploy")


def run(w: dict[str, Path], **kw: Any) -> int:
    kw.setdefault("skip_smoke", True)
    kw.setdefault("classify", own)
    kw.setdefault("turn", lambda root: nullcontext())  # 진짜 큰 시험 줄에 서지 않게
    return dp.deploy_push(str(w["me"]), lock_timeout_s=5, **kw)


def _conflict(w: dict[str, Path]) -> str:
    """a.txt 를 서로 다르게 고쳐 부딪히게 한다. d.txt 는 deploy 에서만 바뀌고 x.txt 는 아무도 안 바꾼다. 내 커밋 번호를 돌려준다."""
    commit(w["other"], "x.txt", "x\n")
    commit(w["other"], "d.txt", "d\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    git(w["me"], "pull", "-q", "origin", "deploy")
    commit(w["other"], "d.txt", "deploy 에서 바뀜\n")
    commit(w["other"], "a.txt", "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    commit(w["me"], "m.txt", "mine\n")
    commit(w["me"], "a.txt", "mine\n")
    return commit(w["me"], "later.txt", "later\n")


def _is_rebase(args: tuple[str, ...]) -> bool:
    """도구가 맞추기를 시작하는 `git rebase … origin/deploy` 인가."""
    return args[0] == "rebase" and args[-1] == "origin/deploy"


def _when_stopped(
    monkeypatch: pytest.MonkeyPatch, edit: Callable[[], Any], before: Callable[[tuple[str, ...]], Any] | None = None,
) -> list[tuple[str, ...]]:
    """rebase 가 멈춘 바로 그 순간에 다른 창이 `edit` 를 한 것처럼 꾸민다. 부른 git 명령을 모아 돌려준다.

    `before` 는 git 명령을 부르기 바로 앞마다 불린다. 되돌리는 도중에 다른 창이 끼어드는 꼴을 만들 때 쓴다.
    `before` 가 결과를 돌려주면 진짜 git 은 부르지 않고 그 결과를 쓴다.
    """
    real, calls = dp._git, []

    def spying(root: str, *args: str) -> Any:
        calls.append(args)
        proc = (before(args) if before else None) or real(root, *args)
        if _is_rebase(args):
            assert proc.returncode != 0
            edit()
        return proc

    monkeypatch.setattr(dp, "_git", spying)
    return calls


def _write(w: dict[str, Path], name: str, text: str = "다른 창이 쓴 글\n") -> None:
    (w["me"] / name).parent.mkdir(parents=True, exist_ok=True)
    (w["me"] / name).write_text(text, encoding="utf-8")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _keep(w: dict[str, Path]) -> Path:
    """이번에 뜬 사본 폴더(하나뿐이어야 한다)."""
    (folder,) = [p for p in (w["me"] / dp.rebase_keep.KEEP_DIR).iterdir() if p.is_dir()]
    return folder


def _do_what_it_says(w: dict[str, Path], err: str) -> list[str]:
    """알림이 시킨 줄을 그대로 따라 한다. 한 명령 이름들을 돌려준다."""
    lines = [row.strip() for row in err.splitlines() if row.startswith("  git ")]
    for line in lines:
        git(w["me"], *line.split()[1:])
    return [" ".join(line.split()[1:3]) for line in lines]


def _assert_restored(w: dict[str, Path], mine: str) -> None:
    assert git(w["me"], "rev-parse", "HEAD") == mine
    assert git(w["me"], "symbolic-ref", "--short", "HEAD") == "deploy"
    assert not (w["me"] / ".git" / "rebase-merge").exists()
    assert _read(w["me"] / "a.txt") == "mine\n"
