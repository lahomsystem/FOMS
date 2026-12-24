"""고칠 파일을 다른 창이 고치는 중인지 본다.

    python -X utf8 who_touches.py <파일 ...>        # 저장소 맨 위에서

다른 작업 폴더의 미커밋 변경, 최근 7일 안에 만들었고 아직 deploy 에 없는 커밋, 최근 3일 deploy 커밋을 보여 준다.
종료 코드: 0 겹치는 창 없음 · 1 있음.
"""
from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def git(cwd: str, *args: str) -> str:
    """git 명령의 출력을 돌려준다."""
    done = subprocess.run(["git", "-c", "core.quotepath=false", "-C", cwd, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    return done.stdout.strip("\n")


def look(tree: str, paths: list[str], landed: set[str]) -> list[str]:
    """작업 폴더 하나에서 겹치는 줄을 모은다. 제목이 이미 deploy 에 있는 커밋(운영 승격용 사본)은 뺀다."""
    dirty = git(tree, "status", "--short", "--", *paths).splitlines()
    ahead = git(tree, "log", "--since=7 days ago", "--format=%h %cd %s", "--date=format:%m-%d", "origin/deploy..HEAD",
                "--", *paths).splitlines()
    return dirty + [line for line in ahead if line.split(" ", 2)[2] not in landed]


def main() -> int:
    paths = sys.argv[1:]
    here = os.path.normcase(os.path.abspath("."))
    trees = [line[9:] for line in git(".", "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
    others = [t for t in trees if os.path.isdir(t) and not os.path.basename(t).startswith("foms-prod-own-")
              and os.path.normcase(os.path.abspath(t)) != here]
    landed = set(git(".", "log", "--since=60 days ago", "--format=%s", "origin/deploy", "--", *paths).splitlines())
    with ThreadPoolExecutor(8) as pool:
        found = {t: lines for t, lines in zip(others, pool.map(lambda t: look(t, paths, landed), others)) if lines}
    print(f"다른 작업 폴더 {len(others)}개 확인 · 겹치는 곳 {len(found)}")
    for tree, lines in found.items():
        print("-", tree)
        for line in lines[:8]:
            print("    ", line[:140])
    recent = git(".", "log", "--since=3 days ago", "--format=  %h %cd %s", "--date=format:%m-%d %H:%M", "origin/deploy",
                 "--", *paths)
    print("최근 3일 deploy 커밋:\n" + (recent[:1500] or "  없음"))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
