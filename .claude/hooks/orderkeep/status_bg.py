"""셸 명령 뒤 훅이 떨어뜨려 띄우는 `git status`(12-17 훅 빠르게 넷째, 설계서 [A3]).

뒤 훅은 장부 감시까지만 하고 이 스크립트를 띄운 뒤 기다리지 않고 끝난다. 이 스크립트는 git status 를 한 번 불러
결과 · 성공 여부 · 잰 시각(git 을 띄우기 바로 앞, ns) · 나온 경로마다 (크기, 고친 시각)을 임시 파일에 쓰고
이름 바꾸기로 `<out>` 을 만든다. 장부는 적지 않는다 — `shell` 줄은 다음 훅이 이 결과를 읽어 적는다(`edits_defer.py`).

    python status_bg.py <저장소> <결과 파일>

끝 코드는 늘 0 이다. 어떤 고장이든 `ok: false` 결과를 남기려 애쓰고, 그마저 안 되면 조용히 끝난다 —
결과가 없으면 합류하는 훅이 예전처럼 git 을 직접 부른다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from status import _STATUS_CMD, GIT_TIMEOUT, parse_status  # 같은 폴더(스크립트로 돌 때 sys.path 맨 앞)


def _stat(path: Path) -> list[int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns]


def measure(repo: str) -> dict:
    """git status 한 번 — 훅 쪽 `status.git_status` 와 같은 명령 · 같은 잠금 없는 환경 · 같은 결과 읽기."""
    t_ns = time.time_ns()
    try:
        done = subprocess.run(list(_STATUS_CMD), cwd=repo, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return {"ok": False, "t_ns": t_ns, "files": {}}
    if done.returncode != 0:
        return {"ok": False, "t_ns": t_ns, "files": {}}
    return {"ok": True, "t_ns": t_ns, "files": {p: _stat(Path(repo) / p) for p in parse_status(done.stdout)}}


def write_result(out: Path, result: dict) -> None:
    """임시 파일에 쓰고 이름 바꾸기로 마무리한다 — 읽는 쪽은 반쯤 쓴 결과를 못 본다."""
    tmp = out.with_name(f"{out.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        return 0
    repo, out = argv[1], Path(argv[2])
    try:
        result = measure(repo)
    except Exception:  # noqa: BLE001 — 무슨 일이 있어도 '실패' 결과를 남겨 합류가 예전 길로 가게
        result = {"ok": False, "t_ns": time.time_ns(), "files": {}}
    try:
        write_result(out, result)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
