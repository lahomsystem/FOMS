"""판정 일꾼(`mockup-judge`)이 시작할 때 볼 것을 넣고, 끝날 때 결과를 `judge.jsonl` 에 적는다.

훅이 부르는 것
- `start_context(payload) -> str` · `SubagentStart` · `SessionStart`(compact): 넣을 글. 판정 일꾼이 아니면 빈 글.
- `finish(payload) -> dict | None` · `SubagentStop`: 결과를 적는다. 읽을 결과가 없을 때 한 번만, 되돌려 보내는 출력을 낸다.

`merge_note` 가 쓰는 것: `failure_lines(sid)`. 판정에서 '안 됐다'로 나와 아직 남아 있는 것이다.

`judge.jsonl` 에는 줄을 덧붙이기만 한다. 줄마다 일꾼 번호가 있어 판정 둘이 나란히 돌아도 서로 덮지 않는다.
  {"k":"start","agent":…}   시작함
  {"k":"again","agent":…}   결과가 없어 되돌려 보냄
  {"k":"end","agent":…,"state":"ok|none","items":[…],"broken":[…],"looked":[…]}   끝남
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

import keep
from keep import clean, ol, short, words

JUDGE = "mockup-judge"
GOOD, BAD, UNSEEN = "됐다", "안 됐다", "못 봤다"
EARLIER = 20              # 마지막으로 운영에 올린 자리보다 앞선 말씀을 몇 개까지 함께 보이나
COMMITS = 60              # 커밋 원장에서 볼 최근 커밋 수
LISTED = ((30, 40, 40), (10, 40, 40), (3, 40, 40), (3, 10, 40), (0, 0, 20))  # 넘칠 때 줄이는 차례: 커밋 · 서버 파일 · 화면 파일
TAIL_BYTES = 4_000_000    # 대화 기록에서 읽을 끝부분
FAILURE_CHARS = 3_000

HEAD = f"""[판정할 것] 이 창에서 사장님이 하신 말씀과, 이 창이 만든 것입니다. 말씀마다 앞의 번호로 매기십시오.
{words.ANSWER_NOTE}"""
HEAD_AFTER = """
- 마지막 '여기까지 운영에 올렸습니다' 줄 뒤의 말씀은 모두 매기십시오. 그 앞은 지난번 운영에 올리기 전에 하신 말씀이니, 아래 커밋이 거기서 나왔을 때만 매기십시오."""
HEAD_SKIPPED = """
- 그보다 앞선 말씀 {count}개는 뺐습니다. 필요하면 {path} 에서 번호로 찾으십시오."""
NO_WORDS = "(장부에 적힌 말씀이 없습니다. 부르는 글을 따르십시오.)"
NO_COMMIT = "이 창이 만든 커밋을 찾지 못했습니다. 무엇을 고쳤는지는 부르는 글과 `git status` 로 보십시오."
STILL_BAD = "지난번 판정에서 '안 됐다'로 남은 것입니다. 이것도 다시 보고 매기십시오. 아직 그대로인 고장은 broken 에 다시 적으십시오."
SEND_BACK = ('보고 맨 끝에 결과 덩어리(judge-json)가 없거나, 읽을 수 없거나, 매긴 것이 하나도 없습니다. '
             '지금까지 본 것만으로 채워 보고를 다시 내십시오. 못 본 것은 "못 봤다"로 적으면 됩니다.')

_BLOCK = re.compile(r'```\s*judge-json\s*(?=\{)|(?=\{\s*"(?:items|broken|looked)"\s*:)')


class Commit(NamedTuple):
    sha: str
    at: datetime
    title: str
    files: list[str]


def judge_file(sid: str) -> Path:
    """그 창의 판정 기록."""
    return keep.session_dir(sid) / "judge.jsonl"


# ---------------------------------------------------------------- 시작할 때

def start_context(payload: Any) -> str:
    """판정 일꾼에게 넣을 글. 부르는 글이 무엇이든 같다. 도는 도중 대화가 압축되면 한 번 더 넣는다."""
    sid, out, count = keep.sid_of(payload), "", 0
    when = _when(payload) if sid else ""
    if not when or not keep.on("judge"):
        return ""
    if when == "start":
        with keep.quiet(sid, "judge_start"):
            keep.append_line(judge_file(sid), {"k": "start", "agent": clean(payload.get("agent_id"))})
    with keep.quiet(sid, "start_context"):
        out, count = _brief(sid)
    keep.log(sid, "inject", who="judge", when=when, words=count, chars=len(out))
    return out


def _when(payload: dict[str, Any]) -> str:
    event = payload.get("hook_event_name")
    if payload.get("agent_type") != JUDGE:
        return ""
    if event == "SubagentStart":
        return "start"
    return "compact" if event == "SessionStart" and payload.get("source") == "compact" and payload.get("agent_id") else ""


def _brief(sid: str) -> tuple[str, int]:
    """(넣을 글, 그 안의 말씀 수). 말씀 → 이 창이 만든 것 → 지난번 '안 됐다' 차례다.

    마지막으로 운영에 올린 뒤의 말씀만으로는 모자랄 때가 많다. 앞서 하신 말씀을 이어서 만드는 동안에는 "계속 해" 같은
    말씀뿐이기 때문이다(실제 판정 175번 가운데 57번). 그래서 그 앞 말씀도 `EARLIER` 개까지 금과 함께 보인다.
    """
    spoken, path = words.load(sid), words.owner_file(sid).as_posix()
    upto, _ = words.last_promoted(spoken)
    before = [w for w in spoken if w.kind in words.SAID and w.n <= upto]
    first = before[-EARLIER:][0].n if before else 0
    shown = [w for w in spoken if (w.upto if w.kind == "promoted" else w.n) >= first]
    said = [w for w in shown if w.kind in words.SAID]
    cuts = [keep.moment(w.t) for w in reversed(spoken) if w.kind == "promoted"]
    head = HEAD + (HEAD_AFTER if cuts else "") + words.pasted_note(said, path)
    head += HEAD_SKIPPED.format(count=len(before) - EARLIER, path=path) if len(before) > EARLIER else ""
    commits: list[Commit] = []
    with keep.quiet(sid, "commits"):
        commits = _commits(sid)
    bad = failure_lines(sid)
    left = "\n\n" + "\n".join([STILL_BAD, *bad]) if bad else ""
    full = len(words.render(shown, 10 ** 9))
    for most in LISTED:
        made = "\n\n" + _made(commits, cuts, *most) + left
        room = words.BUDGET - len(head) - 2 - len(made)
        if full <= room:
            break
    return f"{head}\n\n{words.render(shown, room, path=path) or NO_WORDS}{made}", len(said)


def _commits(sid: str) -> list[Commit]:
    """이 창이 만든 최근 커밋을 새것부터. 같은 커밋을 다시 쌓은 것(쓴 때와 제목이 같다)은 마지막에 만든 하나만 남긴다."""
    import subprocess

    from session_commit_ledger import session_shas

    root = str(ol.main_root())  # 작업 폴더에서 만든 커밋도 메인 폴더의 원장에 함께 적힌다
    shas = session_shas(root, sid)[:-COMMITS - 1:-1]  # 원장에는 적은 차례대로 있다. 끝에서부터 센다
    if not shas:
        return []
    done = subprocess.run(
        ["git", "-c", "core.quotePath=false", "-c", "i18n.logOutputEncoding=UTF-8", "log", "--no-walk", "--ignore-missing",
         "--name-only", "--format=%x1e%h%x1f%cI%x1f%aI%x1f%s", *shas],
        cwd=root, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=5, check=True)
    found: dict[tuple[str, str], Commit] = {}
    for part in done.stdout.split("\x1e")[1:]:  # 깃은 만든 때가 새것부터, 같은 때면 물은 차례대로 낸다
        line, *files = part.split("\n")
        sha, made_at, wrote_at, title = line.split("\x1f", 3)
        if at := keep.moment(made_at):
            found.setdefault((wrote_at, title), Commit(sha, at, title, [name for name in files if name]))
    return list(found.values())


def _made(commits: list[Commit], cuts: list[datetime | None], most_commits: int, most_server: int, most_screen: int) -> str:
    """이 창이 만든 것. 마지막으로 운영에 올린 뒤의 커밋을, 없으면 그 앞 묶음의 커밋을 적는다."""
    from push_followup import SCREEN_PREFIXES, _is_server

    if not commits:
        return NO_COMMIT
    new, cut = commits, None
    for cut in [*cuts, None]:
        if new := [c for c in commits if cut is None or c.at > cut]:
            break
    files = list(dict.fromkeys(name for c in new for name in c.files))
    screen = [name for name in files if name.startswith(SCREEN_PREFIXES)]
    server = [name for name in files if _is_server(name)]
    title = "이 창이 만든 커밋" if not cuts else "마지막으로 운영에 올린 뒤에 만든 커밋"
    if cuts and cut != cuts[0]:
        title = "마지막으로 운영에 올린 뒤에 만든 커밋은 없습니다. 그 앞에 만든 커밋"
    lines = _listed("고친 화면 파일", screen, most_screen) + _listed("고친 서버 파일", server, most_server)
    if rest := len(files) - len(screen) - len(server):
        lines.append(f"그 밖에 고친 파일 {rest}개")
    lines += _listed(title, [f"{c.sha} {c.at:%m-%d %H:%M} {short(c.title, 120)}" for c in new], most_commits)
    if older := [c for c in commits if c not in new]:
        names = " · ".join(f"{c.sha} {short(c.title, 50)}" for c in older[:5]) + (" …" if len(older) > 5 else "")
        lines.append(f"그보다 먼저 만든 커밋 {len(older)}개: {names}")
    return "\n".join(lines)


def _listed(title: str, lines: list[str], most: int) -> list[str]:
    """`제목 N개:` 아래에 `most` 줄까지. 넘친 만큼은 '그 밖에 N개' 로 적는다."""
    if not lines:
        return []
    if not most:
        return [f"{title} {len(lines)}개"]
    more = [f"- 그 밖에 {len(lines) - most}개"] if len(lines) > most else []
    return [f"{title} {len(lines)}개:", *(f"- {line}" for line in lines[:most]), *more]


# ---------------------------------------------------------------- 끝날 때

def finish(payload: Any) -> dict[str, str] | None:
    """판정 결과를 적는다. 읽을 결과가 없으면 한 번 되돌려 보내고, 그래도 없으면 `none` 으로 적는다."""
    sid, back = keep.sid_of(payload), None
    if not sid or payload.get("agent_type") != JUDGE or not keep.on("judge"):
        return None
    with keep.quiet(sid, "finish"):
        path, agent = judge_file(sid), clean(payload.get("agent_id"))
        if result := next(filter(None, map(_result, _reports(payload))), None):
            keep.append_line(path, {"k": "end", "agent": agent, "state": "ok", **result})
            return None
        last = next((row for row in reversed(keep.read_lines(path)) if row.get("agent") == agent), {})
        asked = payload.get("stop_hook_active") is True or last.get("k") == "again"
        keep.append_line(path, {"k": "end", "agent": agent, "state": "none"} if asked else {"k": "again", "agent": agent})
        back = None if asked else {"decision": "block", "reason": SEND_BACK}  # 되물은 것을 못 적었으면 되돌리지 않는다
    return back


def _reports(payload: dict[str, Any]) -> Iterator[str]:
    """보고가 들어 있을 만한 글을 차례로 낸다. 끝 훅의 마지막 답이 먼저이고, 그다음은 대화 기록의 답을 새것부터 본다.

    권한 방식이 auto 인 창에서는 끝 훅에 마지막 답이 비어 오고, 보고는 `SubagentHandback` 부름 안에만 있다.
    """
    yield clean(payload.get("last_assistant_message"))
    for row in _tail(payload.get("agent_transcript_path")):
        message = row.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if row.get("type") == "user" and _is_request(row, blocks):
            break
        for block in reversed(blocks) if row.get("type") == "assistant" else ():
            given = block.get("input") if block.get("name") == "SubagentHandback" else None
            yield clean(given.get("message") if isinstance(given, dict) else block.get("text"))


def _tail(path: Any) -> Iterator[dict[str, Any]]:
    """대화 기록의 끝부분을 맨 뒷줄부터 낸다. 열 수 없으면 아무것도 내지 않는다."""
    try:
        with open(path if isinstance(path, str) else "", "rb") as handle:
            handle.seek(max(0, handle.seek(0, 2) - TAIL_BYTES))
            data = handle.read()
    except (OSError, ValueError):
        return
    for raw in reversed(data.split(b"\n")):
        try:
            row = json.loads(raw) if raw.strip() else None
        except (ValueError, RecursionError):
            continue
        if isinstance(row, dict):
            yield row


def _is_request(row: dict[str, Any], blocks: list[dict[str, Any]]) -> bool:
    """새 부탁이 온 줄인가. 덧말로 되살린 판정에서 앞 부탁의 보고를 새 결과로 읽지 않으려면 여기서 멈춰야 한다."""
    if any(block.get("type") == "tool_result" for block in blocks):
        return False
    origin = row.get("origin")
    return not row.get("isMeta") or (isinstance(origin, dict) and origin.get("kind") == "coordinator")


def _result(report: str) -> dict[str, Any] | None:
    """보고 글의 마지막 결과 덩어리를 장부 칸으로 옮긴다. 읽을 수 없거나 매긴 것이 하나도 없으면 None."""
    for at in reversed([m.end() for m in _BLOCK.finditer(report)]):
        try:
            found, _ = json.JSONDecoder(strict=False).raw_decode(report, at)
        except (ValueError, RecursionError):
            continue
        items = [_item(one) for one in _list(found.get("items")) if isinstance(one, dict)]
        broken = [_broken(one) for one in _list(found.get("broken")) if one]
        if items or broken:
            looked = [short(one, 300) for one in _list(found.get("looked")) if isinstance(one, str)]
            return {"items": items, "broken": broken, "looked": looked[:50]}
    return None


def _item(raw: dict[str, Any]) -> dict[str, Any]:
    number = raw.get("n")
    if isinstance(number, str):
        number = int(digits[0]) if (digits := re.search(r"\d{1,9}", number)) else None
    said = "".join(clean(raw.get("result")).split())
    result = BAD if said.startswith(("안됐", "안됨", "안돼", "안되")) else GOOD if said.startswith(("됐", "됨")) else UNSEEN
    row = {"n": number} if type(number) is int else {}
    return {**row, "result": result, **_cut(raw, said=200, why=500, where=300, shot=300)}


def _broken(raw: Any) -> dict[str, str]:
    row = _cut(raw if isinstance(raw, dict) else {"what": str(raw)}, what=300, where=300, how=500)
    return {"what": "(무엇이 고장인지 적지 않았습니다)", **row}


def _cut(raw: dict[str, Any], **most: int) -> dict[str, str]:
    """이름 붙인 칸만, 저마다 정한 글자 수까지. 빈 칸은 뺀다."""
    return {name: text for name, limit in most.items() if (text := short(raw.get(name), limit))}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


# ---------------------------------------------------------------- 남은 '안 됐다'

def open_failures(sid: str) -> list[dict[str, Any]]:
    """'안 됐다'로 나온 뒤 '됐다'가 아직 안 나온 말씀과, 그대로인 고장(`what` 칸이 있다). 적힌 차례대로."""
    bad: list[dict[str, Any]] = []
    broken: list[tuple[int, dict[str, Any]]] = []  # (적힌 자리, 고장)
    started: dict[str, int] = {}
    for at, row in enumerate(keep.read_lines(judge_file(sid))):
        agent = str(row.get("agent"))
        if row.get("k") == "start":
            started[agent] = at
        if row.get("k") != "end" or row.get("state") != "ok":
            continue
        for item in (one for one in _list(row.get("items")) if isinstance(one, dict)):
            if item.get("result") in (GOOD, BAD):
                bad = [old for old in bad if not _same(old, item)] + ([item] if item["result"] == BAD else [])
        # 고장에는 번호가 없다. 앞서 적힌 고장을 듣고 시작한 판정이 끝나면, 그 판정이 다시 적은 것만 남긴다.
        fresh = [one for one in _list(row.get("broken")) if isinstance(one, dict)]
        broken = [old for old in broken
                  if old[0] > started.get(agent, -1) and not any(_alike(old[1].get("what"), new.get("what")) for new in fresh)]
        broken += [(at, one) for one in fresh]
    return bad + [one for _, one in broken]


def _same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """같은 말씀을 매긴 것인가. 번호가 둘 다 있으면 번호로, 아니면 말씀 글로 가린다."""
    return a["n"] == b["n"] if "n" in a and "n" in b else _alike(a.get("said"), b.get("said"))


def _alike(a: Any, b: Any) -> bool:
    """빈칸을 빼고 같거나, 여덟 자가 넘는 한쪽이 다른 쪽의 앞부분인가. 판정마다 글을 자르는 길이가 다르다."""
    one, two = sorted(("".join(clean(x).split()).rstrip("…") for x in (a, b)), key=len)
    return bool(one) and (one == two or len(one) > 8 and two.startswith(one))


def failure_lines(sid: str) -> list[str]:
    """`open_failures` 를 보고에 옮길 수 있는 줄로. 새것부터이고, 길면 나머지는 개수만 적는다."""
    lines: list[str] = []
    found = open_failures(sid)[::-1]
    for one in found:
        number = f"[{one['n']}] " if type(one.get("n")) is int else ""
        name = f"고장: {short(one['what'], 200)}" if "what" in one else number + (short(one.get("said"), 60) or "(말씀을 적지 않았습니다)")
        why = f" — {short(one['why'], 200)}" if one.get("why") else ""
        where = f" ({short(one['where'], 120)})" if one.get("where") else ""
        how = f" · 되살리는 순서: {short(one['how'], 120)}" if one.get("how") else ""
        line = f"- {name}{why}{where}{how}"
        if sum(map(len, lines)) + len(line) > FAILURE_CHARS:
            return [*lines, f"- 그 밖에 {len(found) - len(lines)}개({judge_file(sid).as_posix()})"]
        lines.append(line)
    return lines
