"""판정을 부를 때의 작업 폴더 기준을 떨어진 프로세스로 떠 둔다(12-20 훅 빠르게 넷 4번, 설계서 §3-4).

판정 일꾼을 부르는 훅(`brief`)은 부른 시각과 잴 저장소만 `<폴더>/job.json` 에 적고 이 스크립트를 띄운 뒤 기다리지
않고 끝난다(`tree_wait.call_fields`). 이 스크립트는 저장소마다

1. 진짜 index 를 `<폴더>/<번호>.idx` 로 복사하고(고친 시각까지 — racy git 대비, `tree_print.fingerprint` 와 같다)
2. 그 사본에 `git add -A` 를 돌려 작업 폴더 전체를 담은 기준 index 를 만들고
3. 그 index 항목 가운데 고친 시각이 `since_ns`(부른 시각을 조금 앞당긴 값, `tree_wait.LATE_MARGIN_NS`) 이후인
   경로를 `late` 로 뽑는다

결과는 `<폴더>/result.json` 에 임시 파일 → 이름 바꾸기로 쓴다. 판정을 적을 때(`tree_wait.compare`)는 이 기준
index 로 `git status` 를 돌려 그 뒤에 바뀐 경로를 찾고, 거기에 `late` 를 더한다. `late` 는 부른 뒤부터 이
스크립트가 `git add -A` 를 마칠 때까지 바뀐 파일이다 — 기준에 이미 빨려 들어가 status 로는 안 보이므로 따로 센다.

    python tree_bg.py <폴더>

끝 코드는 늘 0 이다. 저장소 하나를 못 뜨면 그 저장소만 `ok: false` 로 적고, 결과 파일조차 못 쓰면 조용히 끝난다
— 결과가 없거나 `ok: false` 인 저장소는 판정 쪽이 '확실치 않음'으로 버린다(통과로 치지 않는다).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

JOB = "job.json"
RESULT = "result.json"
GIT_TIMEOUT = 8  # git 한 번(`tree_print.GIT_TIMEOUT` 과 같다)
BUDGET_SEC = 20.0  # 저장소 모두 합친 상한(`tree_print.BUDGET_SEC` 와 같다)
HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"


class BgError(RuntimeError):
    """기준을 뜨지 못함(git 실패 · 시간 넘김 · 파일 오류)."""


def _git(root: str, args: list[str], env: dict[str, str] | None, deadline: float) -> bytes:
    left = min(float(GIT_TIMEOUT), deadline - time.monotonic())
    if left <= 0:
        raise BgError(f"git {args[0]}: 시간 상한 {BUDGET_SEC}초를 다 써서 부르지 않음")
    try:
        proc = subprocess.run(["git", *args], cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=left)
    except subprocess.TimeoutExpired:
        raise BgError(f"git {args[0]}: {left:.1f}초 시간 넘김") from None
    except (OSError, subprocess.SubprocessError) as exc:
        raise BgError(f"git {args[0]}: {type(exc).__name__}") from None
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace").strip()[-200:]
        raise BgError(f"git {args[0]} 끝 코드 {proc.returncode}: {err}")
    return proc.stdout


def _index_of(root: str, deadline: float) -> Path:
    """저장소의 진짜 index 자리 — `.git` 을 읽어 찾고, 못 찾으면 git 에 묻는다."""
    try:
        if str(HARNESS) not in sys.path:
            sys.path.insert(0, str(HARNESS))
        import git_dirs  # noqa: PLC0415 — 스크립트로 돌 때만 쓰는 길
        found = git_dirs.index_file(root)
    except Exception:  # noqa: BLE001 — 못 읽으면 git 에 묻는다
        found = None
    if found:
        return Path(found)
    rel = _git(root, ["rev-parse", "--git-path", "index"], None, deadline).decode("utf-8", "replace").strip()
    return Path(root) / rel


def late_paths(debug: bytes, since_ns: int) -> list[str]:
    """`git ls-files --debug -z` 출력에서 고친 시각(mtime)이 `since_ns` 이후인 경로들.

    출력 꼴: `경로\\0  ctime: 초:나노\\n  mtime: 초:나노\\n ...  flags: 0\\n경로\\0 ...`.
    """
    out: list[str] = []
    chunks = debug.split(b"\0")
    path = chunks[0]
    for chunk in chunks[1:]:
        cut = chunk.rfind(b"\n")
        block, nxt = chunk[:cut + 1], chunk[cut + 1:]
        for line in block.splitlines():
            line = line.strip()
            if line.startswith(b"mtime:"):
                sec, _, nsec = line[len(b"mtime:"):].strip().partition(b":")
                if int(sec) * 1_000_000_000 + int(nsec or 0) >= since_ns:
                    out.append(path.decode("utf-8", "replace"))
                break
        path = nxt
    return out


def one(job_dir: Path, no: int, root: str, since_ns: int, deadline: float) -> dict[str, Any]:
    """저장소 하나의 기준 index 와 `late`. 실패하면 `ok: false` 와 까닭."""
    idx = job_dir / f"{no}.idx"
    try:
        index = _index_of(root, deadline)
        if index.is_file():
            shutil.copy2(index, idx)  # 고친 시각까지 — index 시각이 새것이면 같은 크기 고침을 놓친다(racy git)
        env = {**os.environ, "GIT_INDEX_FILE": str(idx)}
        _git(root, ["add", "-A"], env, deadline)
        debug = _git(root, ["ls-files", "--debug", "-z"], env, deadline)
        return {"ok": True, "idx": str(idx), "late": late_paths(debug, since_ns)}
    except BgError as exc:
        return {"ok": False, "err": str(exc)}
    except (OSError, ValueError) as exc:
        return {"ok": False, "err": f"기준 index: {type(exc).__name__}: {exc}"[:300]}


def write_result(out: Path, result: dict[str, Any]) -> None:
    """임시 파일에 쓰고 이름 바꾸기로 마무리한다 — 읽는 쪽은 반쯤 쓴 결과를 못 본다."""
    tmp = out.with_name(f"{out.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out)


def run(job_dir: Path | str) -> None:
    """`<폴더>/job.json` 의 저장소들을 한꺼번에 떠서 `<폴더>/result.json` 을 쓴다. 예외를 내지 않는다."""
    job_dir = Path(job_dir)
    try:
        job = json.loads((job_dir / JOB).read_text(encoding="utf-8"))
        since_ns, roots = int(job["since_ns"]), [str(r) for r in job["roots"]]
    except (OSError, ValueError, KeyError, TypeError):
        return  # 결과가 없으면 판정 쪽이 '확실치 않음'으로 버린다
    deadline = time.monotonic() + BUDGET_SEC
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, min(4, len(roots)))) as pool:
        got = list(pool.map(lambda pair: one(job_dir, pair[0], pair[1], since_ns, deadline), enumerate(roots)))
    try:
        write_result(job_dir / RESULT, {"done_ns": time.time_ns(), "roots": dict(zip(roots, got))})
    except OSError:
        pass


if __name__ == "__main__":
    if len(sys.argv) == 2:
        run(sys.argv[1])
    sys.exit(0)
