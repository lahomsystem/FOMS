"""Bash 앞 기록과 뒤 상태를 견줘 `shell` 줄을 적는 본문. `edits_bash.py` 가 500줄을 넘지 않게 나눈 쪽이다.

견주는 잣대는 파일마다 (크기, 고친 시각 ns) 다. 내용 지문(sha256)은 달라진 파일에만 뒤에서 한 번 잰다 —
앞에서 큰 파일까지 지문을 재면 Bash 마다 훅이 느려진다.

- 앞 기록이 저장소 전체를 봤고(`scope`) `git status` 도 제대로 돌았으면(`status_ok`), 앞에 없던 파일이
  뒤에 나왔다는 건 명령 앞에는 깨끗했다는 뜻이다. 고친 시각과 상관없이 `shell` 줄로 적는다.
- 그렇지 않은 앞 기록(화면 폴더만 보던 옛 훅이 남긴 것, `git status` 가 실패한 것)은 앞에 없던 파일이
  원래 dirty 였는지 알 길이 없다. 그때는 고친 시각이 명령 앞(`t0_ns`)보다 이르면 명령이 손대지 않은 것으로
  보고 건너뛴다. 2026-12-13 16:50, 훅을 새 판으로 올린 그 명령의 앞 기록이 옛 판이라 메인의 남의 파일
  셋(`.claude/settings.local.json` 등)이 이 창 `shell` 줄로 잡힌 일이 있었다.
- 명령이 도는 사이 다른 창이 같은 파일을 고치면 가를 수 없다 — 그건 이 창 줄로 남는다(안전 쪽).
- 앞 상태를 git 대신 앞선 결과(`edits_defer` 의 저장소별 캐시, 칸 `since_ns` = 캐시를 잰 때)로 낸 앞 기록은, 앞에 없던
  파일 가운데 고친 시각이 "캐시 잰 때 ~ 이번 명령 앞" 사이인 것만 다른 창 것으로 뺀다. 그 앞(cp -p · mv)이나 뒤면
  고친 시각과 상관없이 적는다 — 깨끗했다가 바뀐 파일을 놓치지 않는다(12-17 사장님 결정).
- 뒤 상태를 뒤 훅이 끝난 다음에 잰 것(떨어진 git, 칸 `post_ns` = 뒤 훅 시각)은 고친 시각이 뒤 훅 뒤인 새 파일을 뺀다 —
  명령은 이미 끝났으니 그 사이 다른 창(또는 이 창의 Edit — 그건 `edit` 줄이 따로 있다)이 고친 것이다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import edits as core
from . import edits_bash

ol = core.ol

#: 앞 기록이 저장소 전체를 봤다는 표시. 이 표시가 없는 앞 기록은 범위가 좁았던 옛 판이다.
SCOPE = "repo"


def baseline(repo: str | None, status: list[str], t0_ns: int) -> dict[str, Any]:
    """앞 기록에 넣을 칸: 저장소 범위 · `git status` 성공 여부 · 명령 앞 시각 · dirty 파일마다 (크기, 고친 시각)."""
    if not repo:
        return {"scope": SCOPE, "status_ok": False, "t0_ns": t0_ns, "files": {}}
    return {"scope": SCOPE, "status_ok": not isinstance(status, edits_bash.StatusFailed), "t0_ns": t0_ns,
            "files": {p: edits_bash._stat(Path(repo) / p) for p in status}}


def _knows_clean(rec: dict[str, Any]) -> bool:
    """앞 기록에 없는 파일은 명령 앞에 깨끗했다고 믿어도 되나."""
    return rec.get("scope") == SCOPE and rec.get("status_ok") is True


def _start_ns(rec: dict[str, Any]) -> int | None:
    t0 = rec.get("t0_ns")
    if isinstance(t0, int):
        return t0
    t = rec.get("t")  # 옛 판 앞 기록은 초 단위 시각만 있다
    return int(t * 1_000_000_000) if isinstance(t, (int, float)) else None


def _untouched(st: list[int] | None, start: int | None) -> bool:
    """고친 시각이 명령 앞보다 이른가. 없어졌거나 시각을 모르면 손댄 것으로 본다."""
    return st is not None and start is not None and st[1] < start


def _foreign(st: list[int] | None, rec: dict[str, Any], start: int | None) -> bool:
    """앞 기록에 없던 파일이 명령 밖에서 바뀐 것인가 — 캐시 잰 때 ~ 명령 앞, 또는 뒤 훅 뒤(머리글 참고)."""
    if st is None:
        return False
    since, end = rec.get("since_ns"), rec.get("post_ns")
    if isinstance(since, int) and start is not None and since <= st[1] < start:
        return True
    return isinstance(end, int) and st[1] > end  # 같은 시계 칸이면 가를 수 없다 — 이 창 줄로 남긴다(안전 쪽, 12-19)


def shell_rows(sid: str, tid: str, rec: dict[str, Any],
               status_cache: dict[tuple, list[str]] | None = None) -> list[dict[str, Any]]:
    """`status_cache` 가 오면 같은 저장소 · 같은 지켜볼 파일의 `git status` 를 훅 한 번에 한 번만 부른다."""
    repo = rec.get("repo")
    if not repo:
        return []
    before = rec.get("files") or {}
    watch = rec.get("watch") or []
    key = (repo, tuple(watch))
    if status_cache is not None and key in status_cache:
        status = status_cache[key]
    else:
        status = edits_bash.git_status(repo, watch)
        if status_cache is not None:
            status_cache[key] = status
    paths = sorted(set(before) | set(status))
    return record(sid, tid, rec, {p: edits_bash._stat(Path(repo) / p) for p in paths})


def record(sid: str, tid: str, rec: dict[str, Any], now: dict[str, list[int] | None],
           at: str | None = None) -> list[dict[str, Any]]:
    """앞 기록(`rec["files"]`)과 뒤 상태(`now`, 경로 → (크기, 고친 시각))를 견줘 `shell` 줄을 적는다.

    `at` 이 오면 줄 시각을 그 때로 적는다(미뤄 적는 줄 — 뒤 훅 시각, `edits_defer`). 그때는 한 묶음으로 적고,
    이 명령의 같은 경로 줄이 이미 있으면 뺀다(`_append_once`)."""
    repo = rec["repo"]
    before = rec.get("files") or {}
    trusted, start = _knows_clean(rec), _start_ns(rec)
    rows: list[dict[str, Any]] = []
    picked: list[str] = []
    rec["files"] = files = dict(before)  # 적은 줄은 바로 기록에 — 맞추다 깨져 다시 맞춰도 겹쳐 적지 않게
    for p in sorted(now):
        if now[p] == before.get(p):
            continue
        if p not in before and ((not trusted and _untouched(now[p], start)) or _foreign(now[p], rec, start)):
            files[p] = now[p]  # 앞 기록이 못 본 파일인데 명령 밖에서 바뀌었다 — 남의 것이다
            continue
        if at:
            picked.append(p)
            continue
        try:
            rows.append(ol.append(core.session_dir(sid) / "edits.jsonl", "shell", core.BY, path=p,
                                  root=Path(repo).as_posix(), sha=core.sha256_file(Path(repo) / p),
                                  tool_use_id=tid))
        except ol.LedgerError:
            break  # 장부가 깨졌으면 감시가 이미 tamper 로 적었다
        files[p] = now[p]
    if picked:
        rows = _append_once(sid, tid, Path(repo), picked, at)
    rec["files"] = {**before, **now}
    return rows


def _append_once(sid: str, tid: str, repo: Path, paths: list[str], at: str | None) -> list[dict[str, Any]]:
    """미뤄 적는 줄을 잠금 하나 안에서 한 묶음으로 적는다. 이 명령(`tool_use_id`)의 같은 경로 `shell` 줄이 이미 있으면
    뺀다 — 쥔 훅이 적고 나서 죽어 되찾은 뒤 다시 합류해도 겹치지 않는다. 묶음은 다 붙거나 하나도 안 붙는다(12-17 검토 D · E)."""
    fields = [{"path": p, "root": repo.as_posix(), "sha": core.sha256_file(repo / p), "tool_use_id": tid, "_at": at}
              for p in paths]

    def plan(existing: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
        done = {r.get("path") for r in existing if r.get("k") == "shell" and r.get("tool_use_id") == tid}
        return [("shell", f) for f in fields if f["path"] not in done]

    try:
        return ol.append_planned(core.session_dir(sid) / "edits.jsonl", core.BY, plan)
    except ol.LedgerError:
        return []  # 장부가 깨졌으면 감시가 이미 tamper 로 적었다
