"""명령 하나를 GitHub 의 검사용 컴퓨터(리눅스)에서 돌린다. 이 PC 가 바빠도 여덟 개까지 함께 돌고, 나머지는 자리가 날 때까지 기다린다.

    python -X utf8 tools/qa/remote_run/run.py <이름> <새 코드 폴더> [--old <옛 코드 폴더>] [--file <폴더 밖 파일>]… \\
        [--env 이름=값]… [--pg] [--out <결과를 모을 폴더>] -- "<명령>"

**저장소는 공개다. 폴더의 지금 모습이 커밋하지 않은 파일까지 공개 저장소의 임시 가지 compare/<이름>-<시각> 에 올라가고,
명령의 출력도 누구나 볼 수 있다.** 지어낸 자료로 하는 일만 맡긴다. 실제 손님 자료나 비밀 값이 폴더에 있으면 쓰지 않는다
(`.gitignore` 에 걸리는 파일은 올라가지 않는다). 창들이 일하는 작업 폴더에는 남이 둔 파일이 섞여 있을 수 있어 받지 않는다.
`git clone --shared <작업 폴더> <임시 폴더>` 로 뜬 사본을 준다.

명령은 새 코드 폴더 안에서 돈다. 옛 코드는 ../old, --file 로 준 파일은 ../<파일 이름>, 받아 올 파일은 ../out/ 에 쓴다.
명령 안에 이 PC 의 경로(C:/…)를 적지 않는다. static/dist 는 거기서 새로 만든다. PostgreSQL 이 있어야 하면 --pg 를 붙인다.
이름은 영문 소문자 · 숫자 · - 만 쓴다. 출력은 <모을 폴더>/<이름>/run.log 로 받고, 임시 가지는 끝나면 지운다.
급한 일은 앞에 GH_FIRST=1 을 붙이면 따로 둔 세 자리를 쓴다.
종료 코드: 그 명령의 것. 준비하다가 멈췄거나 작업 폴더를 받아 명령이 돌지 못했으면 3.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO

try:
    import msvcrt
except ImportError:
    import fcntl

HERE = Path(__file__).resolve().parent
REPO = "lahomsystem/FOMS"
URL = f"https://github.com/{REPO}.git"
#: 이 PC 의 모든 창이 함께 쓰는 자리. 자리 수는 여기서만 정한다.
SHARED = Path(tempfile.gettempdir(), "foms-remote-run")
SLOTS = 8
FIRST_SLOTS = 3
#: 한 폴더에서 여럿을 함께 보내면 Windows 가 같은 git 파일 쓰기를 가끔 막는다. 그때 다시 해 보는 횟수.
TRIES = 5
WAIT_MINUTES = 170
NEVER_RAN = 3
REFUSED = ("작업 폴더는 그대로 보내지 않습니다. 커밋하지 않은 파일까지 공개되기 때문입니다. "
           "`git clone --shared <작업 폴더> <임시 폴더>` 로 사본을 만들어 그 폴더를 주세요.")


@dataclass(frozen=True)
class Job:
    """GitHub 로 보낼 일 하나."""

    name: str
    command: str
    env: tuple[str, ...] = ()
    pg: bool = False
    old: Path | None = None
    files: tuple[Path, ...] = ()

    def script(self) -> str:
        """검사용 컴퓨터가 돌릴 글. 출력을 run.log 에 모으고 끝줄에 종료 코드를 적는다."""
        lines = ["cd new", *(f"export {shlex.quote(pair)}" for pair in self.env), "set +e",
                 f"{{ {self.command}; }} > ../out/run.log 2>&1", "code=$?", 'echo "exit $code" >> ../out/run.log',
                 "tail -40 ../out/run.log | cut -c1-300", "exit $code"]
        return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class Result:
    """돌고 난 것. `lines` 는 명령의 출력, `place` 는 받은 파일이 있는 폴더."""

    code: int
    lines: list[str]
    minutes: float
    url: str
    place: Path


def is_working_folder(folder: Path) -> bool:
    """`git worktree` 로 만든 작업 폴더(`.git` 이 파일이다)이거나 그런 폴더들이 딸린 본체인지. 그 안의 폴더를 주어도 알아본다."""
    top = next((one for one in (folder, *folder.parents) if (one / ".git").exists()), folder)
    return (top / ".git").is_file() or (top / ".git" / "worktrees").is_dir()


class Folder:
    """git 폴더 하나. 임시 장부(index)로만 일해서 폴더의 커밋과 스테이지는 건드리지 않는다."""

    def __init__(self, path: Path, scratch: Path, borrow: str = "") -> None:
        """Args:
            path: 코드 폴더.
            scratch: 임시 장부를 둘 곳.
            borrow: 다른 폴더의 git 물건(objects) 자리. 옛 코드가 딴 저장소 사본일 때 준다.
        """
        self.path = path
        self.env = {**os.environ, "MSYS_NO_PATHCONV": "1", "GIT_INDEX_FILE": str(scratch / f"{path.name}-{os.urandom(4).hex()}.index")}
        if borrow:
            self.env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = borrow

    def git(self, *args: str, data: bytes | None = None) -> str:
        """git 명령 하나. 거듭 실패하면 까닭과 함께 RuntimeError."""
        for n in range(TRIES):
            done = subprocess.run(["git", "-C", str(self.path), *args], env=self.env, input=data, capture_output=True, check=False)
            if not done.returncode:
                return done.stdout.decode("utf-8").strip()
            time.sleep(1 + 2 * n)
        raise RuntimeError(f"git {args[0]} 실패: {done.stderr.decode('utf-8', 'replace')[-600:]}")

    def snapshot(self) -> str:
        """폴더의 지금 모습을 그대로 담은 나무(tree). 작업 폴더면 RuntimeError."""
        if is_working_folder(self.path):
            raise RuntimeError(REFUSED)
        self.git("read-tree", "HEAD")
        self.git("add", "-A")
        return self.git("write-tree")

    def objects(self) -> str:
        """git 물건이 든 자리."""
        return str((self.path / self.git("rev-parse", "--git-path", "objects")).resolve())

    def shared_ancestor(self) -> str:
        """GitHub 의 deploy 와 갈라진 자리. 여기에 이어 붙이면 바뀐 파일만 올라가고, 아직 안 올린 커밋이 딸려 가지 않는다."""
        deploy = self.git("ls-remote", URL, "refs/heads/deploy").split()[0]
        self.git("fetch", "-q", "--no-tags", "--no-write-fetch-head", URL, deploy)
        return self.git("merge-base", "HEAD", deploy)


def snapshot(code: Path) -> str:
    """폴더의 지금 모습을 떠 둔다. 여럿을 나눠 보내는 동안 폴더를 고쳐도 모두 같은 코드를 보게 `run_remote` 에 넘긴다."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        return Folder(code, Path(scratch)).snapshot()


def build_commit(job: Job, code: Path, new_tree: str, scratch: Path) -> tuple[Folder, str]:
    """새 코드 · 옛 코드 · 돌릴 글을 한 나무에 담은 커밋을 만든다. (올릴 폴더, 커밋 번호)"""
    trees, borrow = {"new": new_tree}, ""
    if job.old:
        old = Folder(job.old, scratch)
        trees["old"], borrow = old.snapshot(), old.objects()
    folder = Folder(code, scratch, borrow)
    folder.git("read-tree", "--empty")
    for place, tree in trees.items():
        folder.git("read-tree", f"--prefix={place}/", tree)
    texts = {".github/workflows/compare.yml": (HERE / "compare.yml").read_bytes(), "setup.sh": (HERE / "setup.sh").read_bytes(),
             "run.sh": job.script().encode("utf-8"), **{path.name: path.read_bytes() for path in job.files}}
    if job.pg:
        texts["need_pg"] = b"17\n"
    for path, body in texts.items():
        blob = folder.git("hash-object", "-w", "--stdin", "--no-filters", data=body.replace(b"\r\n", b"\n"))
        folder.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    note = f"견주기 {job.name} (임시 가지, 끝나면 지운다)\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\n"
    commit = folder.git("commit-tree", folder.git("write-tree"), "-p", folder.shared_ancestor(), data=note.encode("utf-8"))
    return folder, commit


def gh(*args: str) -> tuple[int, str]:
    done = subprocess.run(["gh", *args, "-R", REPO], capture_output=True, check=False)
    return done.returncode, done.stdout.decode("utf-8", "replace")


def wait_for(branch: str) -> str:
    """가지에서 도는 일이 끝나기를 기다려 그 번호를 돌려준다. 물어보다 끊기면 다시 묻는다."""
    until = time.monotonic() + WAIT_MINUTES * 60
    while time.monotonic() < until:
        code, text = gh("run", "list", "--branch", branch, "--limit", "1", "--json", "databaseId,status")
        found = json.loads(text) if code == 0 and text.strip() else []
        if found and found[0]["status"] == "completed":
            return str(found[0]["databaseId"])
        time.sleep(25)
    raise RuntimeError(f"GitHub 에서 도는 일이 {WAIT_MINUTES}분이 지나도 끝나지 않았습니다: {branch}")


def _lock(file: IO[bytes]) -> bool:
    """다른 창이 쓰지 않는 자리면 잡고 True. 이 프로그램이 죽어도 자리는 저절로 풀린다."""
    try:
        if os.name == "nt":
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def take_slot() -> IO[bytes]:
    """빈자리가 날 때까지 기다려 잡는다. 돌려준 파일을 닫으면 자리가 빈다."""
    places = range(SLOTS, SLOTS + FIRST_SLOTS) if os.environ.get("GH_FIRST") == "1" else range(SLOTS)
    folder = SHARED / "slots"
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        for n in places:
            file = open(folder / f"{n}.lock", "a+b")
            if _lock(file):
                return file
            file.close()
        time.sleep(5)


def exit_code(lines: list[str]) -> int:
    """run.log 의 끝줄에 적힌 종료 코드. 없으면 명령이 돌지 못한 것이다."""
    found = re.fullmatch(r"exit (\d+)", lines[-1]) if lines else None
    return int(found[1]) if found else NEVER_RAN


def run_remote(job: Job, code: Path, out: Path, tree: str = "") -> Result:
    """일 하나를 보내고, 끝날 때까지 기다려 `out/<이름>` 에 결과를 받는다.

    Args:
        job: 보낼 일.
        code: 새 코드 폴더.
        out: 결과를 모을 폴더.
        tree: `snapshot(code)` 로 떠 둔 모습. 비우면 지금 모습을 보낸다.
    """
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", job.name):
        raise ValueError(f"이름은 영문 소문자 · 숫자 · - 만 씁니다: {job.name}")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        folder, commit = build_commit(job, code.resolve(), tree or snapshot(code.resolve()), Path(scratch))
        with take_slot():
            began, branch = time.monotonic(), f"compare/{job.name}-{time.strftime('%d%H%M%S')}"
            folder.git("push", "-q", URL, f"{commit}:refs/heads/{branch}")
            try:
                number = wait_for(branch)
            finally:
                folder.git("push", "-q", URL, "--delete", f"refs/heads/{branch}")
    place = out / job.name
    shutil.rmtree(place, ignore_errors=True)
    gh("run", "download", number, "-n", "out", "-D", str(place))
    log = place / "run.log"
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
    return Result(exit_code(lines), lines, (time.monotonic() - began) / 60, f"https://github.com/{REPO}/actions/runs/{number}", place)


def default_out(code: Path) -> Path:
    """결과를 모을 곳. 코드 폴더마다 따로 둔다."""
    return SHARED / code.resolve().name


def main(argv: list[str] | None = None) -> int:
    given = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("code", type=Path, metavar="새 코드 폴더")
    ap.add_argument("--old", type=Path)
    ap.add_argument("--file", type=Path, action="append", default=[])
    ap.add_argument("--env", action="append", default=[], metavar="이름=값")
    ap.add_argument("--pg", action="store_true")
    ap.add_argument("--out", type=Path)
    cut = given.index("--") if "--" in given else len(given)
    args, words = ap.parse_args(given[:cut]), given[cut + 1:]
    if not words:
        ap.error('돌릴 명령을 -- 뒤에 적습니다: -- "<명령>"')
    command = words[0] if len(words) == 1 else shlex.join(words)
    job = Job(args.name, command, tuple(args.env), args.pg, args.old and args.old.resolve(), tuple(args.file))
    try:
        result = run_remote(job, args.code, args.out or default_out(args.code))
    except RuntimeError as err:
        print(err)
        return NEVER_RAN
    print("\n".join(line[:220] for line in result.lines[-30:]) or "(출력 없음: 준비하다가 멈췄다. 아래 주소에서 까닭을 볼 수 있다)")
    print(f"[GitHub] {result.minutes:.0f}분 · {result.url} · {result.place}")
    return result.code


if __name__ == "__main__":
    raise SystemExit(main())
