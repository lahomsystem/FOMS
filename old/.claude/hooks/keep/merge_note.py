"""운영 병합이 정말 됐는지 확인해 말씀 장부에 적고, 허락하신 말씀을 보고에 적게 한다. 막지는 않는다(12-23 결정).

훅이 부르는 것
- `note(payload) -> str` · `PostToolUse`(Bash): 병합이 확인된 때만 넣을 글을 낸다. 다른 때는 빈 글이다.
  명령에 `gh` 와 `merge` 가 있거나 결과에 `MERGED` 가 있을 때만 부르면 된다. 그 밖의 명령에는 할 일이 없다.

병합 명령이 끝나면 깃허브에 한 번 묻는다. 운영 가지로 가는 PR 이 합쳐졌다고 할 때만 적는다. `deploy` 로 가는 PR 도 있어서
`MERGED` 만 보고는 운영에 올라갔는지 알 수 없다. 깃허브가 답하지 않으면 명령의 결과에 찍힌 `MERGED` 를 믿는다.

뒤에서 돌린 명령은 훅이 시작할 때 오므로 그 자리에서는 알 수 없다. 이런 병합과 확인하지 못한 병합은 `keep.log` 에
`{"e":"merge","state":"wait","pr":…,"upto":…,"bg":…}` 로 적어 두고, 하루 안에 이 창에서 병합 명령을 또 하거나
`MERGED` 가 보이면 그때 다시 묻는다. 운영이 아닌 곳으로 간 병합은 `state` 를 `other` 로 적고 더 묻지 않는다.

장부의 `promoted` 줄은 "여기까지 운영에 올렸다"는 금이다. 허락을 썼다고 치는 셈은 어디에도 없다.
스크립트 파일 안에서 한 병합은 보이지 않는다.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from typing import Any

import keep
from keep import clean, judge_run, ol, words
from order_ledger_policy import simple_commands
from shell_shape import command_name

BY = "keep.merge_note"
NEAR, NEAR_CHARS = 12, 3_000   # 글에 함께 보일 최근 말씀의 개수와 글자 수
CHECK_SEC, ALL_SEC = 5, 6      # 깃허브에 묻는 시간의 상한: 한 번에 · 모두 합쳐
WAIT = timedelta(days=1)
LIVE, OTHER = "production", "OTHER"   # 운영 가지 · 운영이 아닌 곳으로 가는 PR

TOLD = ("운영에 올라갔습니다{which}. 보고에 허락하신 말씀의 번호와 원문을 적으십시오. "
        "없으면 '허락 말씀 없이 올렸습니다'라고 적으십시오.")
NEARBY = "올리기 전에 하신 가장 최근 말씀들입니다. 앞의 숫자가 번호입니다."
FURTHER = " 그보다 앞선 말씀은 {path} 에 있습니다."
NO_WORDS = "이 창의 장부에는 적힌 말씀이 없습니다."
STILL_BAD = "판정에서 '안 됐다'로 나와 아직 남은 것입니다. 고치거나, 그대로 두는 까닭을 보고에 적으십시오."

_MERGED = re.compile(r"(?<![\w=])MERGED(?![\w=])")   # `echo MERGED=$sha` 는 병합이 안 됐어도 찍히므로 뺀다
_NUMBER = re.compile(r"(?:#|https?://\S+/pull/)?(\d+)/?")


def note(payload: Any) -> str:
    """병합이 확인됐으면 장부에 `promoted` 를 적고 넣을 글을 낸다. 같은 PR 은 한 번만 적고 한 번만 알린다."""
    sid, out = keep.sid_of(payload), ""
    if not sid:
        return ""
    with keep.quiet(sid, "merge_note"):
        command, result = clean(_dict(payload.get("tool_input")).get("command")), _dict(payload.get("tool_response"))
        shown = "\n".join(clean(result.get(name)) for name in ("stdout", "stderr"))
        pulls, seen = merge_targets(command), bool(_MERGED.search(shown))
        if not (pulls or seen) or not keep.on("merge"):
            return ""
        spoken = words.load(sid)
        upto = max((w.n for w in spoken if w.kind in words.SAID), default=0)
        noted = {w.text for w in spoken if w.kind == "promoted" and w.text}
        later = bool(result.get("backgroundTaskId"))   # 뒤에서 돌리라고 한 명령에도, 오래 걸려 뒤로 넘어간 명령에도 온다
        new = [{"pr": pr, "upto": upto, "bg": later} for pr in pulls if pr not in noted]
        waiting = [one for one in _waiting(sid) if one["pr"] not in {*pulls, *noted}]
        done, stop = [], time.monotonic() + ALL_SEC
        for one in [*new, *waiting]:
            fresh = one in new
            state = "" if fresh and later and not seen else _state(one["pr"], stop)   # 이제 막 시작한 것은 묻지 않는다
            if state == "MERGED" or (fresh and not state and seen and len(pulls) == 1):
                done.append(one)
            elif fresh or state == OTHER:
                keep.log(sid, "merge", state="other" if state == OTHER else "wait", **one)
        if done:
            out = _told(sid, _record(sid, done, clean(payload.get("tool_use_id"))))
    return out


def merge_targets(command: str) -> list[str]:
    """명령이 병합하는 PR 번호들. 번호를 읽을 수 없는 병합은 빈 글로 낸다. 병합 명령이 없으면 빈 목록."""
    found: list[str] = []
    if "gh" not in command or "merge" not in command:
        return found
    for tokens, _, _ in simple_commands(command):
        rest = _without_repo(tokens[1:]) if command_name(tokens) == "gh" else []
        if rest[:2] == ["pr", "merge"]:
            found.append(next((number[1] for word in rest[2:] if (number := _NUMBER.fullmatch(word))), ""))
    return list(dict.fromkeys(found))


def _without_repo(tokens: list[str]) -> list[str]:
    """`-R 저장소` 를 뺀 낱말들. 하위 명령 앞뒤 어디에나 올 수 있다."""
    left, kept = iter(tokens), []
    for word in left:
        if word in ("-R", "--repo"):
            next(left, "")   # 뒤따르는 저장소 이름
        elif not word.startswith(("-R", "--repo=")):
            kept.append(word)
    return kept


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _waiting(sid: str) -> list[dict[str, Any]]:
    """이 창이 하루 안에 시켰지만 됐는지 확인하지 못한 병합들. 같은 PR 은 마지막 것만, 새것부터."""
    since, found = datetime.now(ol.KST) - WAIT, {}
    for row in keep.read_lines(keep.log_file()):
        at, pr, upto = keep.moment(row.get("t")), row.get("pr"), row.get("upto")
        if (row.get("e"), row.get("s")) == ("merge", sid) and at and at > since and isinstance(pr, str) and type(upto) is int:
            found.pop(pr, None)
            if row.get("state") == "wait":
                found[pr] = {"pr": pr, "upto": upto, "bg": row.get("bg") is True}
    return list(reversed(found.values()))


def _state(pr: str, stop: float) -> str:
    left = min(CHECK_SEC, stop - time.monotonic())
    return state_on_github(pr, left) if pr and left > 0 else ""


def state_on_github(pr: str, seconds: float) -> str:
    """깃허브가 말하는 그 PR 의 상태(`OPEN` · `MERGED` · `CLOSED`). 운영으로 가는 PR 이 아니면 `OTHER` 다.

    때맞춰 답이 없거나 물을 수 없으면 빈 글이다.
    """
    import json
    import subprocess

    try:
        done = subprocess.run(["gh", "pr", "view", pr, "--json", "state,baseRefName"], cwd=ol.main_root(), stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=seconds)
        said = json.loads(done.stdout) if done.returncode == 0 else {}
        return str(said["state"]) if said["baseRefName"] == LIVE else OTHER
    except (OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError):
        return ""


def _record(sid: str, done: list[dict[str, Any]], tool_use_id: str) -> list[dict[str, Any]]:
    """장부에 `promoted` 를 적고 새로 적은 줄들을 낸다. 두 훅이 함께 와도 같은 PR 은 하나만 적힌다."""
    def key(row: dict[str, Any]) -> str:
        return row.get("pr") or f"번호 모름 {row.get('tool_use_id')}"

    def plan(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
        noted = {key(row) for row in rows if row.get("k") == "promoted"}
        new = [{**one, "tool_use_id": tool_use_id} for one in done]
        return [("promoted", one) for one in new if key(one) not in noted]

    return words.append(sid, BY, plan)


def _told(sid: str, added: list[dict[str, Any]]) -> str:
    """병합이 됐을 때 넣을 글: 할 일 → 최근 말씀 → 남은 '안 됐다'. 새로 적은 것이 없으면 빈 글."""
    if not added:
        return ""
    names = " · ".join(f"#{row['pr']}" for row in added if row["pr"])
    parts = [TOLD.format(which=f"({names})" if names else "")]
    spoken, path = words.load(sid), words.owner_file(sid).as_posix()
    said = [w for w in spoken if w.kind in words.SAID and w.n <= max(row["upto"] for row in added)]
    if near := said[-NEAR:]:
        shown = spoken[spoken.index(near[0]):spoken.index(near[-1]) + 1]
        head = NEARBY + (FURTHER.format(path=path) if len(said) > NEAR else "")
        parts.append(f"{head}\n{words.render(shown, NEAR_CHARS, path=path)}")
    else:
        parts.append(NO_WORDS)
    if bad := judge_run.failure_lines(sid):
        parts.append("\n".join([STILL_BAD, *bad]))
    return "\n\n".join(parts)
