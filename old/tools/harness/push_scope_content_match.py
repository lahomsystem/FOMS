"""deploy push 안전망 — 이 세션 몫으로 안 잡힌 커밋을 "내용"으로 한 번 더 본다(설계서 2026-12-08 F3).

rebase 훅이 안 돌았거나 죽어서 새 커밋 번호(SHA)가 원장에 안 이어진 경우를 받는다. 남은 커밋마다 이 세션 원장의 옛 커밋 가운데
"짝"을 찾는다. 아래를 **전부** 채워야 짝이다.

1. 부모가 하나다(병합 커밋은 안 된다).
2. 글쓴 시각(`%at`)과 글쓴이 메일이 같다(rebase · cherry-pick 은 이 둘을 바꾸지 않는다).
3. `git patch-id --verbatim` 값이 같고 비어 있지 않다(`--stable` 은 공백을 무시해 파이썬 들여쓰기를 못 가리므로 쓰지 않는다).
4. 짝이 될 원장 커밋이 아직 원격 `origin/deploy` 에 없다.
5. 원장 커밋 하나는 커밋 하나만 보증한다.
6. 짝이 될 원장 커밋의 "내용"(같은 글쓴 시각 · 메일 · patch-id)이 이미 원격 `origin/deploy` 에 들어가 있지 않다. rebase 로 옛 번호는
   원격에 없고 새 번호만 올라가 있으므로, 남이 그 새 번호를 되돌렸다 다시 옮긴 사본을 옛 번호가 보증하는 길을 막는다.

남은 커밋 **전부**가 짝을 찾았을 때만 이 세션 몫으로 친다(하나라도 못 찾으면 원장은 건드리지 않고 지금처럼 묻는다). 한도(남은 커밋
20개 · 원장 커밋 최근 200개 · 통틀어 10초)를 넘기거나 git 이 실패하면 짝이 없는 것으로 치고 묻는다(닫힌 쪽으로 실패).
짝을 찾으면 새 SHA 를 옛 SHA 가 적혀 있던 원장의 **들여온(imported) 칸**에 이어 적고(옛 칸이 shas 여도 마찬가지 — 승격 도구는 shas 만
보므로 판정을 바꾸지 않는다), 메인 체크아웃의 기록 파일에 한 줄 남긴다.
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime

import session_commit_ledger as scl
from record_rewrite_ledger import REWRITE_LOG

MAX_FOREIGN = 20
MAX_LEDGER_COMMITS = 200
MAX_DEPLOY_SCAN = 3000  # 조건 6 에서 origin/deploy 를 거슬러 볼 커밋 수. 넘으면 묻는다
TOTAL_SECONDS = 10.0
_FIELD_SEP = "\x1f"


class _GiveUp(Exception):
    """한도를 넘었거나 git 이 실패했다 — 짝이 없는 것으로 치고 묻는다."""


@dataclass
class _Candidate:
    """이 세션 원장의 옛 커밋 하나. sources 는 그 SHA 가 적혀 있던 (원장 폴더, 칸) 들."""

    sha: str
    sources: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class _Meta:
    """짝 조건 1 · 2 에 쓰는 커밋 정보."""

    parents: int
    at: str
    email: str


class _Git:
    """통틀어 10초 안에서 git 을 부르는 도우미. 실패 · 시간 초과는 `_GiveUp`."""

    def __init__(self, root: str, seconds: float | None = None) -> None:
        self.root = root
        self.deadline = time.monotonic() + (TOTAL_SECONDS if seconds is None else seconds)

    def run(self, args: list[str], data: bytes | None = None, ok_codes: tuple[int, ...] = (0,)) -> tuple[int, bytes]:
        """git 한 번 실행. (종료 코드, 표준 출력 바이트). ok_codes 밖의 종료 코드 · 시간 초과 · 실행 실패는 `_GiveUp`."""
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise _GiveUp("시간 초과")
        try:
            proc = subprocess.run(["git", *args], cwd=self.root, input=data, capture_output=True, timeout=left)
        except (OSError, subprocess.SubprocessError) as exc:
            raise _GiveUp(type(exc).__name__) from exc
        if proc.returncode not in ok_codes:
            raise _GiveUp(f"git {args[0]} 종료 코드 {proc.returncode}")
        return proc.returncode, proc.stdout or b""

    def text(self, args: list[str], data: bytes | None = None) -> str:
        """git 한 번 실행해 표준 출력을 글로 돌려준다."""
        return self.run(args, data)[1].decode("utf-8", errors="replace")


def _collect_entries(roots: list[str], sid: str) -> list[tuple[str, str, str]]:
    """이 세션 원장 커밋 `(적힌 SHA, 원장 폴더, 칸)` 목록 — 두 칸(shas · imported)을 모든 원장에서 모은다."""
    out: list[tuple[str, str, str]] = []
    for root in roots:
        out += [(sha, root, "shas") for sha in scl.session_shas(root, sid)]
        out += [(sha, root, "imported") for sha in scl.session_imported_shas(root, sid)]
    return out


def _recent_names(entries: list[tuple[str, str, str]]) -> list[str]:
    """원장에 적힌 SHA 이름을 중복 없이 최근 MAX_LEDGER_COMMITS 개만. 원장 폴더 순서(지금 폴더 먼저)로, 폴더 안에서는 최근 것부터."""
    roots = list(dict.fromkeys(root for _sha, root, _field in entries))
    newest_first = [sha for root in roots for sha, r, _f in reversed(entries) if r == root]
    return list(dict.fromkeys(newest_first))[:MAX_LEDGER_COMMITS]


def _resolve_candidates(git: _Git, entries: list[tuple[str, str, str]], skip: set[str]) -> dict[str, _Candidate]:
    """원장에 적힌 SHA(줄임 가능)를 실제 커밋 번호로 풀고, 이번 푸시 범위(skip)에 든 것은 뺀다. 최근 MAX_LEDGER_COMMITS 개까지."""
    names = _recent_names(entries)
    if not names:
        return {}
    out = git.text(["cat-file", "--batch-check=%(objectname) %(objecttype)"], ("\n".join(names) + "\n").encode())
    lines = out.splitlines()
    if len(lines) != len(names):
        raise _GiveUp("cat-file 출력 줄 수 불일치")
    full_of: dict[str, str] = {}
    for name, line in zip(names, lines):
        parts = line.split()
        if len(parts) == 2 and parts[1] == "commit" and parts[0] not in skip:
            full_of[name] = parts[0]
    found: dict[str, _Candidate] = {}
    for sha, root, fld in entries:
        full = full_of.get(sha)
        if full:
            found.setdefault(full, _Candidate(full)).sources.append((root, fld))
    return found


def _read_meta(git: _Git, shas: list[str]) -> dict[str, _Meta]:
    """커밋마다 (부모 수, 글쓴 시각, 글쓴이 메일)."""
    if not shas:
        return {}
    out = git.text(["log", "--no-walk=unsorted", "--format=%H%x1f%P%x1f%at%x1f%ae", *shas])
    meta: dict[str, _Meta] = {}
    for line in out.splitlines():
        parts = line.split(_FIELD_SEP)
        if len(parts) == 4:
            meta[parts[0]] = _Meta(len(parts[1].split()), parts[2], parts[3])
    return meta


def _keyed_candidates(
    foreign: list[str], meta: dict[str, _Meta], cands: dict[str, _Candidate]
) -> dict[str, list[str]] | None:
    """남은 커밋마다 조건 1 · 2(부모 하나, 글쓴 시각 · 메일 같음)를 채운 원장 커밋. 한 커밋이라도 없으면 None."""
    result: dict[str, list[str]] = {}
    for new in foreign:
        mine = meta.get(new)
        if mine is None:
            raise _GiveUp("남은 커밋 정보를 못 읽음")
        if mine.parents != 1:
            return None
        same = [
            sha for sha in cands
            if sha in meta and meta[sha].parents == 1 and (meta[sha].at, meta[sha].email) == (mine.at, mine.email)
        ]
        if not same:
            return None
        result[new] = same
    return result


def _patch_ids(git: _Git, shas: list[str], context: int | None = None) -> dict[str, str]:
    """`git patch-id --verbatim` 값. 변경이 없는(빈) 커밋은 값이 없어 결과에 안 든다.

    ``context`` 가 있으면 주변 줄 수(`-U<n>`)를 그 값으로 한다(0 이면 주변 줄 없이 잰다). None 이면 git 기본값.
    """
    args = ["diff-tree", "--stdin", "-p", "--no-ext-diff", "--no-color"]
    if context is not None:
        args.append(f"-U{context}")
    diff = git.run(args, (chr(10).join(shas) + chr(10)).encode())[1]
    out = git.text(["patch-id", "--verbatim"], diff)
    ids: dict[str, str] = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            ids[parts[1]] = parts[0]
    return ids


def patch_ids_or_empty(project_root: str, shas: list[str], *, context: int | None, seconds: float) -> dict[str, str]:
    """`_patch_ids` 를 ``seconds`` 초 안에서 부른다. git 이 실패하거나 시간이 넘으면 빈 dict(부르는 쪽이 "다르다"로 친다)."""
    if not shas:
        return {}
    try:
        return _patch_ids(_Git(project_root, seconds), shas, context)
    except _GiveUp:
        return {}


def _deploy_copies(git: _Git, olds: list[str], meta: dict[str, _Meta], ids: dict[str, str]) -> set[str]:
    """조건 6: 내용이 이미 `origin/deploy` 에 들어가 있는 원장 커밋. 글쓴 시각 · 메일이 같은 원격 커밋만 골라 patch-id 를 견준다.

    원격 쪽은 가장 이른 글쓴 시각 이후의 커밋(최대 MAX_DEPLOY_SCAN 개)만 본다. 넘으면 `_GiveUp`(= 묻는다).
    """
    keys = {(meta[old].at, meta[old].email) for old in olds if old in meta}
    if not keys:
        return set()
    since = min(int(at) for at, _email in keys)
    out = git.text([
        "log", "origin/deploy", f"--since={since}", f"--max-count={MAX_DEPLOY_SCAN + 1}", "--no-merges",
        "--format=%H%x1f%P%x1f%at%x1f%ae",
    ])
    rows = [line.split(_FIELD_SEP) for line in out.splitlines()]
    if len(rows) > MAX_DEPLOY_SCAN:
        raise _GiveUp("origin/deploy 훑을 커밋이 한도 초과")
    key_of = {r[0]: (r[2], r[3]) for r in rows if len(r) == 4 and len(r[1].split()) == 1 and (r[2], r[3]) in keys}
    if not key_of:
        return set()
    by_key: dict[tuple[str, str], set[str]] = {}
    for sha, pid in _patch_ids(git, list(key_of)).items():
        by_key.setdefault(key_of[sha], set()).add(pid)
    return {
        old for old in olds
        if old in meta and ids.get(old) in by_key.get((meta[old].at, meta[old].email), set())
    }


def _pair_up(
    git: _Git, foreign: list[str], keyed: dict[str, list[str]], ids: dict[str, str], taken: set[str] = frozenset()
) -> dict[str, str] | None:
    """남은 커밋 → 짝 원장 커밋. 조건 3 · 4 · 5 · 6(taken = 내용이 이미 원격에 있는 원장 커밋). 한 커밋이라도 짝이 없으면 None."""
    pairs: dict[str, str] = {}
    in_deploy: dict[str, bool] = {}
    for new in foreign:
        pid = ids.get(new, "")
        pick = ""
        for old in keyed[new]:
            if not pid or ids.get(old) != pid or old in pairs.values() or old in taken:
                continue
            if old not in in_deploy:  # 종료 코드 0 = 이미 원격 deploy 에 있음, 1 = 아직 없음
                in_deploy[old] = git.run(["merge-base", "--is-ancestor", old, "origin/deploy"], ok_codes=(0, 1))[0] == 0
            if not in_deploy[old]:
                pick = old
                break
        if not pick:
            return None
        pairs[new] = pick
    return pairs


def _write_main_log(main_root: str, lines: list[str]) -> None:
    """메인 체크아웃의 기록 파일에 덧붙인다. 기록 실패는 인정 결과를 바꾸지 않는다(원장에는 이미 적었다)."""
    try:
        path = os.path.join(main_root, REWRITE_LOG)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError:
        pass


def _apply_pairs(
    project_root: str, sid: str, pairs: dict[str, str], cands: dict[str, _Candidate]
) -> None:
    """새 SHA 를 옛 SHA 가 적혀 있던 원장의 들여온(imported) 칸에 이어 적고, 메인 기록 파일에 한 줄씩 남긴다.

    옛 칸이 shas 여도 imported 에 적는다 — 내용으로 인정한 것은 "만든 커밋"으로 올라서지 않는다(승격 도구는 shas 만 본다).
    """
    stamp = datetime.now().isoformat(timespec="seconds")
    lines: list[str] = []
    for new, old in pairs.items():
        for root in dict.fromkeys(root for root, _fld in cands[old].sources):
            scl.append_imported(root, sid, new)
        lines.append(f"[match] 내용이 같아 인정: {new[:10]} ← {old[:10]} [폴더 {project_root}, {stamp}]")
    main_root = (scl.worktree_roots(project_root) or [project_root])[0]
    _write_main_log(main_root, lines)


def _match_all(
    project_root: str, sid: str, roots: list[str], push_shas: tuple[str, ...], foreign: tuple[str, ...]
) -> bool:
    """남은 커밋 전부가 이 세션 원장 커밋과 짝이면 원장에 이어 적고 True. 아니면 원장을 건드리지 않고 False."""
    entries = _collect_entries(roots, sid)
    if not entries:
        return False
    git = _Git(project_root)
    cands = _resolve_candidates(git, entries, {sha.lower() for sha in push_shas})
    if not cands:
        return False
    new_shas = [sha.lower() for sha in foreign]
    meta = _read_meta(git, [*new_shas, *cands])
    keyed = _keyed_candidates(new_shas, meta, cands)
    if keyed is None:  # 시각 · 메일 · 부모가 안 맞으면 patch-id 는 부르지 않는다
        return False
    need = list(dict.fromkeys([*new_shas, *(old for olds in keyed.values() for old in olds)]))
    ids = _patch_ids(git, need)
    olds = list(dict.fromkeys(old for olds in keyed.values() for old in olds if ids.get(old)))
    pairs = _pair_up(git, new_shas, keyed, ids, _deploy_copies(git, olds, meta, ids))
    if pairs is None:
        return False
    _apply_pairs(project_root, sid, pairs, cands)
    return True


def content_match_all(
    project_root: str,
    session_id: str | None,
    extra_roots: tuple[str, ...],
    push_shas: tuple[str, ...],
    foreign_shas: tuple[str, ...],
) -> bool:
    """남은(이 세션 몫이 아닌) 커밋 전부가 이 세션 원장 커밋의 내용 사본이면 원장에 이어 적고 True.

    파라미터:
        project_root: 푸시 판정을 하는 저장소(작업 폴더) 루트.
        session_id: 현재 세션 id. 없으면 False.
        extra_roots: 원장을 더 찾아볼 폴더(훅 루트 등). 메인 체크아웃은 늘 같이 본다.
        push_shas: `origin/deploy..HEAD` 전체(이 범위 안의 원장 커밋은 자기 자신만 보증하므로 짝 후보에서 뺀다).
        foreign_shas: 그중 이 세션 몫으로 안 잡힌 커밋.
    반환:
        전부 짝을 찾았으면 True. 한도 초과 · git 실패 · 시간 초과 · 하나라도 짝 없음이면 False(원장은 그대로).
    """
    sid = scl.normalize_session_id(session_id)
    if sid == "unknown" or not foreign_shas or len(foreign_shas) > MAX_FOREIGN:
        return False
    roots = scl.ledger_roots(project_root, extra_roots)
    try:
        return _match_all(project_root, sid, roots, push_shas, foreign_shas)
    except (_GiveUp, ValueError):
        return False
