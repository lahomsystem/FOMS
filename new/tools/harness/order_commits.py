"""이 창이 만든 커밋을 고친 파일 장부로 옮긴다(설계서 [A3] `sync_commits` · §3.3 · U2d).

커밋을 따로 알아내지 않는다. 훅 `record_commit_ledger.py` 가 창마다 적어 둔
`session_commit_ledger.json` 의 `shas`(이 창이 만든 커밋)에서 아직 안 옮긴 것을 찾아,
커밋마다 `git show --name-status` 를 한 번 불러 `edits.jsonl` 에 종류 `shell-commit` 으로 적는다.
가져오기 · 합치기 · 가지 옮기기로 들어온 커밋은 그 원장의 `shas` 에 오르지 않으므로 옮겨지지 않는다.

부르는 자리는 `post_bash.py`(명령에 git 이 든 Bash) · `task_card.py` 의 status/close/summary 맨 앞 ·
승격 도구 맨 앞 셋뿐이다. 상태 계산에서는 부르지 않는다(상태 계산은 git 을 부르지 않는다).
"""

from __future__ import annotations

import bisect
import json
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import order_ledger as ol
import session_commit_ledger as scl
from sha_builtin import sha1, sha256

BY = "order_commits"
SHOW_TIMEOUT = 20
#: Bash 뒤 훅 한 번이 커밋을 읽는 데 쓰는 시간 상한(초). 남은 커밋은 다음 훅이 이어 옮긴다.
HOOK_BUDGET_SEC = 1.5


def edits_path(session: str) -> Path:
    """창의 고친 파일 장부 자리."""
    return ol.tasks_root() / "_sessions" / session / "edits.jsonl"


def moved_commits(session: str) -> list[str]:
    """이미 장부로 옮긴 커밋(`shell-commit` 줄의 commit 칸)."""
    path = edits_path(session)
    if not path.is_file():
        return []
    return _moved(ol.read(path))


def _moved(rows: list[dict]) -> list[str]:
    return [str(r.get("commit")) for r in rows if r.get("k") in ("shell-commit", "commit-skip")]


def owner_path(session: str) -> Path:
    """창의 사장님 글 장부 자리."""
    return ol.tasks_root() / "_sessions" / session / "owner.jsonl"


#: 장부가 하나도 없을 때 '방금 만든 커밋'으로 쳐 주는 창(초). 커밋 원장의 JUST_COMMITTED_WINDOW_SECONDS 와 같다.
JUST_NOW_SECONDS = 300


def _first_line(session: str, edits: list[dict] | None = None) -> tuple[datetime, str, str] | None:
    """창 장부(사장님 글 · 상태 · 고친 파일) 첫 줄 가운데 가장 이른 것의 (시각, 적힌 글, 고친 파일 줄 종류).

    시각을 못 읽는 첫 줄은 뺀다. 하나도 없으면 None. `edits` 를 주면 고친 파일 장부는 다시 읽지 않는다."""
    folder = owner_path(session).parent
    firsts: list[tuple[datetime, str, str]] = []
    for name in ("owner.jsonl", "state.jsonl", "edits.jsonl"):
        path = folder / name
        if name == "edits.jsonl" and edits is not None:
            rows = edits
        else:
            rows = ol.read(path) if path.is_file() else []
        when = _parse(str(rows[0].get("t") or "")) if rows else None
        if when is not None:
            firsts.append((when, str(rows[0]["t"]), str(rows[0].get("k") if name == "edits.jsonl" else "")))
    return min(firsts, key=lambda x: x[0]) if firsts else None


def session_start(session: str, edits: list[dict] | None = None) -> str:
    """이 창이 훅에 처음 잡힌 시각 — 커밋 옮기기(`sync_commits`)가 옛 커밋을 거르는 잣대.

    창 장부(사장님 글 · 상태 · 고친 파일) 첫 줄 가운데 가장 이른 시각이다. 훅을 처음 켠 창은 사장님 글보다
    고친 파일 장부가 먼저 생길 수 있어(2026-12-12 실제 사고 — 사장님 글 장부가 생기기 전에 옛 커밋 520줄이
    들어옴) 셋을 함께 본다. 장부가 하나도 없으면 지금보다 `JUST_NOW_SECONDS` 앞을 잡힌 시각으로 본다 —
    훅에 처음 잡힌 순간 바로 앞에 만든 커밋(같은 Bash 의 commit)은 이 창의 것으로 옮긴다.
    첫 줄이 커밋 옮기기 줄이어도 그 줄 시각 그대로다(둘째 부름부터는 첫 부름보다 좁다 — 기간 보고는 `report_start`).
    `edits` 를 주면 고친 파일 장부는 다시 읽지 않고 그 줄을 쓴다(`sync_commits` 가 이미 읽은 줄).
    """
    first = _first_line(session, edits)
    return first[1] if first else _just_before(datetime.now().astimezone())


def report_start(session: str) -> datetime | None:
    """기간 보고(`order_report`)가 옛 커밋을 셀 때 쓰는 창이 잡힌 시각.

    `session_start` 와 같되, 가장 이른 첫 줄이 커밋 옮기기 줄(`shell-commit` · `commit-skip`)이면 장부가 없던 창을
    커밋 옮기기가 처음 잡은 것이다 — 그 첫 부름이 쓴 잣대(그 줄 시각보다 `JUST_NOW_SECONDS` 앞)를 돌려준다. 그래야
    첫 부름이 '방금 만든 커밋'으로 옮긴 커밋을 보고가 옛 커밋으로 세지 않는다. 첫 줄이 하나도 없으면 None."""
    first = _first_line(session)
    if first is None:
        return None
    when, text, kind = first
    return datetime.fromisoformat(_just_before(when)) if kind in SYNC_KINDS else datetime.fromisoformat(text)


#: 커밋 옮기기가 적는 줄 종류. 창의 가장 이른 첫 줄이 이것이면 장부가 없던 창을 커밋 옮기기가 처음 잡은 것이다.
SYNC_KINDS = ("shell-commit", "commit-skip")


def _just_before(when: datetime) -> str:
    """장부가 없던 창을 처음 잡은 순간(`when`)의 잣대 — 그보다 `JUST_NOW_SECONDS` 앞."""
    return (when - timedelta(seconds=JUST_NOW_SECONDS)).isoformat(timespec="seconds")


def _parse(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _before(commit_time: str, start: str | None) -> bool:
    """커밋 시각이 창이 잡힌 시각보다 앞인가. 둘 중 하나라도 못 읽으면 앞이 아니라고 본다(옮긴다)."""
    if not start or not commit_time:
        return False
    try:
        return datetime.fromisoformat(commit_time) < datetime.fromisoformat(start)
    except ValueError:
        return False


def parse_raw(text: str) -> tuple[str, str, list[tuple[str, str, str | None]]]:
    """`git show --raw -z --no-abbrev --format=%H%x09%cI` 글을 (커밋 전체 sha, 커밋 시각, [(상태 글자, 경로, blob)]) 로 푼다.

    이름이 바뀐 줄(`R100 옛 새`) · 복사한 줄(`C`)은 새 경로를 쓰고, 상태는 첫 글자만 취한다(`--name-status` 와 같다).
    병합 커밋의 겹친 줄(`::`)은 마지막 blob 이 그 커밋 안의 내용이다. 지운 파일(`D`) · 하위 저장소(모드 160000)는
    blob 이 None 이다 — 옛 `git show <커밋>:<경로>` 도 이 둘은 내용을 못 읽었다.
    """
    tokens = text.split("\0")
    head = tokens[0].strip().split("\t")
    full, when = head[0].strip(), (head[1].strip() if len(head) > 1 else "")
    files: list[tuple[str, str, str | None]] = []
    i = 1
    while i < len(tokens):
        meta = tokens[i].lstrip("\n")
        i += 1
        if not meta.startswith(":"):
            continue
        parents = len(meta) - len(meta.lstrip(":"))
        fields = meta[parents:].split(" ")
        n = parents + 1
        if len(fields) < 2 * n + 1:
            continue
        mode, blob, status = fields[n - 1], fields[2 * n - 1], fields[2 * n]
        count = 2 if parents == 1 and status[:1] in ("R", "C") else 1
        paths = tokens[i:i + count]
        i += count
        if len(paths) < count:
            break
        gone = status[:1] == "D" or mode == "160000" or not blob.strip("0")
        files.append((status[:1], paths[-1], None if gone else blob))
    return full, when, files


def git_show(root: str | Path, sha: str) -> tuple[str, list[tuple[str, str]], str, list[str | None]] | None:
    """커밋 하나의 (전체 sha, 바뀐 파일 [(상태 글자, 경로)], 커밋 시각, 파일마다 새 내용 blob). git 은 한 번만 부른다.

    git 이 실패하면 None(다음에 다시 시도한다).
    """
    cmd = ["git", "-c", "core.quotepath=false", "show", "--raw", "-z", "--no-abbrev",
           "--format=%H%x09%cI", sha]
    try:
        r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=SHOW_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    full, when, rows = parse_raw(r.stdout)
    return full, [(s, rel) for s, rel, _ in rows], when, [b for _, _, b in rows]


def blob_digests(root: str | Path, blobs: list[str]) -> dict[str, str]:
    """blob 들의 내용 sha256 을 git 한 번(`cat-file --batch`)으로 잰다. 못 읽은 blob 은 결과에 없다(지문 None).

    커밋 안 파일 내용으로 잰다 — 그 뒤에 작업 트리의 파일이 바뀌어도 줄의 지문은 변하지 않는다.
    옛 `git show <커밋>:<경로>` 와 같은 바이트다(textconv · 줄 끝 바꾸기를 하지 않는다).
    """
    names = list(dict.fromkeys(blobs))
    if not names:
        return {}
    try:
        r = subprocess.run(["git", "cat-file", "--batch"], cwd=str(root), capture_output=True,
                           input=("\n".join(names) + "\n").encode("ascii", "replace"), timeout=SHOW_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if r.returncode != 0:
        return {}
    out: dict[str, str] = {}
    data, pos = r.stdout, 0
    while pos < len(data):
        end = data.find(b"\n", pos)
        if end < 0:
            break
        head = data[pos:end].decode("ascii", "replace").split(" ")
        pos = end + 1
        if len(head) != 3 or not head[2].isdigit():
            continue  # `<이름> missing` 등 — 그 blob 은 지문 None
        size = int(head[2])
        if head[1] == "blob":
            out[head[0]] = sha256(data[pos:pos + size]).hexdigest()
        pos += size + 1
    return out


#: 작업 폴더 파일로 지문을 잴 때 이보다 큰 파일은 읽지 않는다(git 에 맡긴다).
TREE_DIGEST_MAX_BYTES = 8 * 1024 * 1024


def tree_digest(root: str | Path, rel: str, blob: str) -> str | None:
    """작업 폴더의 `rel` 이 커밋 안 blob 과 같은 바이트면 그 sha256. 같다고 증명 못 하면 None(git 에 맡긴다).

    커밋 바로 뒤에는 작업 폴더 파일이 커밋 안 내용과 같다. 다만 `core.autocrlf` 면 작업 폴더는 CRLF, 커밋 안은 LF 다.
    그래서 파일 바이트 그대로와 CRLF→LF 로 바꾼 것 두 가지를 git blob 번호(`sha1("blob <길이>\\0" + 내용)`)로
    재어 커밋의 blob 번호와 같을 때만 그 바이트의 sha256 을 낸다 — 번호가 같으면 바이트가 같으므로 `blob_digests`
    (`git cat-file`)와 같은 답이다. 커밋 뒤 훅에서 git 하나(70ms 안팎)를 덜려고 둔다(2026-12-17).
    """
    if len(blob) != 40:  # SHA-256 저장소 등 — 번호 꼴이 다르면 git 에 맡긴다
        return None
    path = Path(root) / rel
    try:
        if path.is_symlink() or path.stat().st_size > TREE_DIGEST_MAX_BYTES:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    for data in (raw, raw.replace(b"\r\n", b"\n")) if b"\r\n" in raw else (raw,):
        if sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob.lower():
            return sha256(data).hexdigest()
    return None


def ledger_roots(project_root: str | Path) -> list[str]:
    """커밋 원장을 읽을 뿌리(`scl.ledger_roots` 와 같은 결과).

    `.git` 이 폴더인 뿌리는 그 자신이 주 작업 폴더라 `git worktree list` 첫 칸도 자신이다 — 그때는 git 을 부르지 않는다
    (Bash 뒤 훅이 부르는 뿌리는 늘 메인 체크아웃이다. 작업 폴더가 많으면 이 git 하나가 0.1~0.2초였다, 12-14).
    """
    root = str(project_root)
    if (Path(root) / ".git").is_dir():
        return [root]
    return scl.ledger_roots(root)


class _ShaSet:
    """`scl.sha_in_list` 와 같은 답(같거나, 7자 이상인 짧은 쪽이 긴 쪽의 앞머리)을 목록을 다 훑지 않고 낸다.

    옮긴 커밋이 수백 개면 커밋마다 목록 전체를 견주는 데만 0.07초가 들었다(12-14).
    """

    def __init__(self, shas: list[str]) -> None:
        self._set: set[str] = set()
        self._sorted: list[str] = []
        for sha in shas:
            self.add(sha)

    def add(self, sha: str) -> None:
        key = str(sha).lower()
        if key not in self._set:
            self._set.add(key)
            bisect.insort(self._sorted, key)

    def __contains__(self, sha: str) -> bool:
        key = str(sha).lower()
        if key in self._set:
            return True
        if any(key[:n] in self._set for n in range(7, len(key))):  # 아는 쪽이 짧다
            return True
        if len(key) < 7:
            return False
        i = bisect.bisect_right(self._sorted, key)  # 아는 쪽이 길다 — key 로 시작하는 것은 key 바로 뒤에 모인다
        return i < len(self._sorted) and self._sorted[i].startswith(key)


def _made_dir(src: str, sha: str, made: dict[str, str]) -> str:
    """커밋한 폴더 — 원장에 `made_in` 이 있고 그 폴더가 지금도 있으면 그것, 아니면 원장을 읽은 저장소(`src`)."""
    key = sha.lower()
    where = made.get(key) or next((v for k, v in made.items() if scl.sha_in_list(key, [k])), "")
    return where if where and Path(where).is_dir() else src


def _moved_unchecked(path: Path) -> _ShaSet:
    """옮긴 커밋(`shell-commit` · `commit-skip` 줄의 commit 칸)을 사슬 검사 없이 줄 글자에서 바로 줍는다.

    장부가 커져도(2MB) 사슬을 따라 지문을 다시 재지 않고, 해당 줄만 읽는다. 못 읽은 줄은 건너뛴다 — 모자라게 주우면
    새 커밋이 있다고 보게 되어 지금 길(`ol.read`)로 가므로 틀려도 안전한 쪽으로만 틀린다."""
    try:
        data = path.read_bytes()
    except OSError:
        return _ShaSet([])
    rows: list[dict] = []
    for line in data.split(b"\n"):
        if b"shell-commit" in line or b"commit-skip" in line:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return _ShaSet(_moved(rows))


def _nothing_new(path: Path, roots: list[str], session: str) -> bool:
    """이 창의 커밋 원장에 오른 커밋이 모두 이미 옮겨졌는가 — 그러면 `sync_commits` 가 할 일이 없다.

    Bash 뒤 훅은 git 명령마다 부르는데 대부분 새 커밋이 없다. 그때는 장부 사슬 검사(`ol.read`, 2MB 에 83ms)를 건너뛴다
    (12-20 훅 빠르게). 새 커밋이 하나라도 있으면 False 를 내어 지금 길을 그대로 탄다."""
    shas = [sha for root in roots for sha in scl.session_shas(root, session)]
    if not shas:
        return True
    moved = _moved_unchecked(path)
    return all(sha in moved for sha in shas)


def sync_commits(project_root: str | Path, session: str | None,
                 budget_sec: float | None = None) -> list[dict]:
    """이 창이 만든 커밋 가운데 아직 안 옮긴 것을 장부로 옮기고, 새로 적은 줄을 돌려준다.

    파라미터:
        project_root: 커밋 원장이 있는 저장소(작업 폴더) 뿌리. 메인 체크아웃 등 원장을 두는 다른 뿌리도
            `scl.ledger_roots` 로 함께 읽는다(같은 커밋은 한 번만 옮긴다).
        session: 창 번호. 없으면 아무것도 하지 않는다.
        budget_sec: 커밋을 읽는 데 쓸 시간 상한(초). None 이면 끝까지 옮긴다(카드 닫기 · 운영 올리기처럼
            다 옮겨야 하는 자리). Bash 뒤 훅은 `HOOK_BUDGET_SEC` 를 준다. 상한을 넘으면 그 뒤 커밋은 읽지 않고,
            장부에 줄이 없으니 다음 부름이 이어 옮긴다. 첫 커밋 하나는 상한과 상관없이 옮긴다(늘 앞으로 간다).
    반환:
        새로 적은 `shell-commit` 줄 목록(없으면 빈 목록). 같은 커밋은 두 번 적지 않는다.
        줄의 `root` 는 커밋한 폴더(원장 `made_in`, 모르면 원장을 읽은 저장소), `sha` 는 그 커밋 안 파일 내용의 지문이다.

    git 은 커밋마다 `git show` 한 번, 그리고 내용 지문을 재는 `git cat-file --batch` 를 저장소마다 한 번 부른다
    (파일 수와 상관없다). 작업 폴더 파일이 커밋 안 내용과 같다고 blob 번호로 증명되는 파일은 `cat-file` 대신
    그 파일로 잰다(`tree_digest`) — 모두 그렇게 재면 `cat-file` 은 띄우지 않는다. 장부는 맨 앞에서 한 번 읽고, 줄은 잠금 하나 안에서 한꺼번에 덧붙인다
    (`ol.append_planned` — 그 사이 다른 훅이 같은 커밋을 옮겼으면 그 커밋은 빼고 적는다).

    이 창이 훅에 잡히기 전(`session_start`)에 만든 커밋은 옮기지 않는다. 훅을 처음 켠 창의
    지난 일이 오늘 카드에 한꺼번에 들어와 큰 일로 잘못 서는 것을 막는다. 건너뛴 커밋은 `commit-skip`
    한 줄로 남겨 다음에 다시 따지지 않는다.
    """
    if not session:
        return []
    path = edits_path(session)
    roots = ledger_roots(project_root)  # 한 번만 부른다 — 두 번 부르면 결과가 달라 KeyError 가 날 수 있다
    if _nothing_new(path, roots, session):
        return []
    edits = ol.read(path) if path.is_file() else []
    done = _ShaSet(_moved(edits))
    start = session_start(session, edits)
    began, tried = time.monotonic(), 0
    planned: list[tuple[str, dict]] = []
    wanted: dict[str, list[str]] = {}  # 저장소 → git 으로 지문을 잴 blob
    local: dict[tuple[str, str], str] = {}  # (저장소, blob) → 작업 폴더 파일로 잰 지문(`tree_digest`)
    pending = ((root, sha) for root in roots for sha in scl.session_shas(root, session))
    made = {root: scl.made_in(root, session) for root in roots}
    for src, sha in pending:
        if sha in done:
            continue
        if budget_sec is not None and tried and time.monotonic() - began >= budget_sec:
            break
        tried += 1
        shown = git_show(src, sha)
        if shown is None:
            continue
        root = _made_dir(src, sha, made.get(src, {}))
        full, files, when, blobs = shown
        full = full or sha
        if _before(when, start):
            planned.append(("commit-skip", {"commit": full, "why": "before-session"}))
        else:
            for (status, rel), blob in zip(files, blobs):
                planned.append(("shell-commit", {
                    "path": rel, "root": str(root), "sha": blob, "commit": full,
                    "existed": status != "A", "tool_use_id": None}))
                if blob and (str(root), blob) not in local:
                    digest = tree_digest(root, rel, blob)
                    if digest is None:
                        wanted.setdefault(str(root), []).append(blob)
                    else:
                        local[(str(root), blob)] = digest
        done.add(full)
    if not planned:
        return []
    digests = {root: blob_digests(root, blobs) for root, blobs in wanted.items()}
    for kind, fields in planned:
        if kind == "shell-commit" and fields["sha"]:
            key = (fields["root"], fields["sha"])
            fields["sha"] = local[key] if key in local else digests[fields["root"]].get(fields["sha"])

    def plan(rows: list[dict]) -> list[tuple[str, dict]]:
        already = _moved(rows)
        return [(k, f) for k, f in planned if not scl.sha_in_list(f["commit"], already)]

    return [r for r in ol.append_planned(path, BY, plan) if r["k"] == "shell-commit"]
