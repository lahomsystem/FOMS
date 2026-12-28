"""승격 시험용 임시 git 저장소 — production=base, deploy=dep→feat."""

from __future__ import annotations

import subprocess
from pathlib import Path


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )


def head_sha(cwd: Path) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=cwd, text=True
    ).strip()


def setup_promote_repo(tmp_path: Path) -> tuple[Path, Path, str, str]:
    """production=base, deploy=dep→feat on shared.txt. Returns local, bare, dep, feat."""
    bare = tmp_path / "remote.git"
    local = tmp_path / "local"
    git(tmp_path, "init", "--bare", str(bare))
    git(tmp_path, "clone", str(bare), str(local))
    git(local, "checkout", "-b", "production")
    (local / "shared.txt").write_text("base\n", encoding="utf-8")
    git(local, "add", "shared.txt")
    git(local, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "base")
    git(local, "push", "-u", "origin", "production")

    git(local, "checkout", "-b", "deploy")
    (local / "shared.txt").write_text("dep\n", encoding="utf-8")
    git(local, "add", "shared.txt")
    git(local, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "dep")
    dep = head_sha(local)

    (local / "shared.txt").write_text("feat\n", encoding="utf-8")
    git(local, "add", "shared.txt")
    git(local, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "feat")
    feat = head_sha(local)
    git(local, "push", "-u", "origin", "deploy")
    return local, bare, dep, feat
