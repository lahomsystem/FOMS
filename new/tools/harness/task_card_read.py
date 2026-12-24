"""카드 명령 — 읽는 쪽과 닫기(설계서 [A] 명령표 · [E3] 닫기 · [Q] 카드 요약 · [C] 표지, §7 U2c).

적는 쪽 명령(open · order · cover · goal ...)은 `task_card.py`(U2b)가 맡는다. 이 모듈은 아래 여덟 명령을 만들고,
`task_card.py` 는 첫 낱말이 `COMMANDS` 에 있으면 `main([<명령>, ...나머지])` 로 넘긴다.

  owner [--last N] · clause list · ask-tag <항목,...>|--close|--promote · brief-head ·
  judge-brief [--items <번호,...>] [--goals] · summary · status [--json] · close [--force --pick <번호>]

모든 명령은 `--card <이름>` 을 받는다. 없으면 이 창의 `_sessions/<창 번호>/card` 에 적힌 카드를 쓴다.
끝 코드: 0 됨 · 1 남은 항목이 있어 거절 · 2 쓰임 오류나 없는 카드나 창을 모름 · 3 원문 · 승인 대조 실패.
`status` · `close` · `summary` 는 맨 앞에서 `sync_commits` 를 한 번 부른다([A3]). 상태는 늘
`task_card_state.card_state` 로 계산한다(그쪽은 git 을 부르지 않는다).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import order_commits as oc
import order_ledger as ol
import order_ledger_checks as chk
import task_card_read_summary as summ
import task_card_state as tcs
import task_card_state_load as tcsl
import task_card_words as words
from task_card_state_items import build_items
from task_card_state_load import FILES, CardData

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # 이 명령이 든 작업 폴더(커밋 원장이 있는 곳)
COMMANDS = ("owner", "clause", "ask-tag", "brief-head", "judge-brief", "summary", "status", "close")
GATE_DEVICE = "E3"
GATE_RULE = "close-remaining"
OWNER_KINDS = ("prompt", "ask", "answer")
OWNER_CUT = 400


# ---------------------------------------------------------------- 창 · 카드 찾기

def _sync() -> None:
    """맨 앞에서 이 창이 만든 커밋을 고친 파일 장부로 옮기고, 훅이 미뤄 둔 셸 명령 뒤 기록을 합류한다
    (이 창과 이 창 카드에 붙은 창들 — `.claude/hooks/orderkeep/edits_defer.py`). 실패해도 명령은 이어 간다."""
    try:
        oc.sync_commits(PROJECT_ROOT, ol.session_id())
    except Exception as exc:  # 커밋 옮기기가 카드 읽기를 막으면 안 된다
        print(f"경고: 커밋을 장부로 옮기지 못했습니다: {exc}", file=sys.stderr)
    sid = ol.session_id()
    try:
        if sid:
            hooks = str(PROJECT_ROOT / ".claude" / "hooks")
            if hooks not in sys.path:
                sys.path.insert(0, hooks)
            from orderkeep import edits_defer  # type: ignore[import-not-found]
            edits_defer.join_card(sid)
    except Exception as exc:  # 합류가 카드 읽기 · 닫기를 막으면 안 된다
        print(f"경고: 셸 명령 기록을 합류하지 못했습니다: {exc}", file=sys.stderr)


def _card_file(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid / "card"


def _card_name(a: argparse.Namespace) -> str:
    if a.card:
        return str(a.card)
    sid = ol.session_id()
    if not sid:
        raise ol.LedgerError("창을 알 수 없어 카드를 고르지 못했습니다. --card <이름> 을 주세요")
    f = _card_file(sid)
    lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
    name = lines[0].strip() if lines else ""
    if not name or _others_open(name, sid):
        raise ol.LedgerError("이 창에는 열린 카드가 없습니다. --card <이름> 을 주세요")
    return name


def _others_open(name: str, sid: str) -> bool:
    """`card` 파일이 이 창이 안 붙은 열린 카드를 가리키나 — 훅의 `current_card` 처럼 이 창의 카드로 치지 않는다.
    닫힌 카드는 이 창의 지난 카드로 그대로 읽고, 깨졌거나 없는 카드는 읽는 쪽이 "깨짐"으로 보인다."""
    events = ol.tasks_root() / name / "events.jsonl"
    try:
        status, ranges = tcsl.ranges_from_events(ol.read(events)) if events.is_file() else ("missing", {})
    except (ol.LedgerError, OSError):
        return False
    return status == "open" and sid not in ranges


def _load(a: argparse.Namespace) -> tuple[CardData, dict[str, Any]]:
    data = tcs.load_card(_card_name(a), PROJECT_ROOT)
    return data, tcs.card_state(data, PROJECT_ROOT, summ.subagents_dirs(data))


def _numbers(tokens: list[str]) -> list[int]:
    """`3,5` · `3 5` · `#3` 꼴을 번호 목록으로."""
    out: list[int] = []
    for tok in tokens:
        for part in re.split(r"[,\s]+", tok.strip()):
            if not part:
                continue
            m = re.fullmatch(r"#?(\d+)", part)
            if not m:
                raise ol.LedgerError(f"항목 번호가 아닙니다: {part}")
            out.append(int(m[1]))
    return out


def _known(state: dict[str, Any], nos: list[int]) -> list[int]:
    have = {it["no"] for it in state["items"]}
    bad = [n for n in nos if n not in have]
    if bad:
        raise ol.LedgerError("카드에 없는 항목 번호입니다: " + ", ".join(f"#{n}" for n in bad))
    return nos


# ---------------------------------------------------------------- 읽기 명령

def _answer_text(row: dict[str, Any]) -> str:
    """고르신 답 줄의 글 — 물음이 있으면 `물음 → 고른 글`(물음은 40자까지만), 없으면 고른 글만."""
    ask = " ".join(str(row.get("q") or "").split())
    pick = str(row.get("picked") or "")
    if not ask or ask.isdigit():
        return pick
    return f"{summ.cut(ask, 40)}{tcs.ANSWER_ARROW}{pick}"


def _owner_line(row: dict[str, Any], mark: str = "", whole: bool = False) -> str:
    """장부 줄 하나. `whole` 이면 자르지 않고, 일부만 올린 말씀은 남은 글을 보여 준다."""
    head = f"{str(row['_s'])[:8]}:{row['n']}  {row.get('t')}"
    k = row["k"]
    if whole:
        body = f"{'사장님 글' if k == 'prompt' else '써 넣으신 답'}  {words.word_text(row)}"
    elif k == "prompt":
        body = f"사장님 글  {summ.cut(row.get('text'), OWNER_CUT)}"
    elif k == "ask":
        body = f"질문 창  {summ.cut(row.get('tag') or json.dumps(row.get('qs'), ensure_ascii=False), OWNER_CUT)}"
    else:
        body = f"고르신 답  {summ.cut(_answer_text(row), OWNER_CUT)}"
    return f"{head}  {mark}{body}"


def cmd_owner(a: argparse.Namespace) -> int:
    """이 카드에 붙은 창들의 사장님 글 장부를 번호(`<창 번호 앞 8자>:<줄>`)와 함께 보여 준다."""
    if a.last is not None and a.last < 1:
        raise ol.LedgerError("--last 는 1 이상이어야 합니다")
    data = tcs.load_card(_card_name(a), PROJECT_ROOT)
    rows = [r for r in data.owner if r.get("k") in OWNER_KINDS]
    left = words.unsorted_words(data)
    todo = {words.label(r) for r in left}
    if a.unsorted:
        rows = left
    if a.last:
        rows = rows[-a.last:]
    if not rows:
        print("확인 안 한 말씀이 없습니다" if a.unsorted else "사장님 글이 아직 없습니다")
        return 0
    for r in rows:
        print(_owner_line(r, "[확인 안 함] " if words.label(r) in todo else "", a.unsorted))
    if a.unsorted:
        print(f"→ {words.HOW_TO}.")
    return 0


def cmd_clause(a: argparse.Namespace) -> int:
    """`clause list` — 원문 조각의 번호 · 상태 · 글."""
    data, state = _load(a)
    by_no = {it["no"]: it for it in state["items"]}
    shown = [it for it in build_items(data) if it["kind"] == "clause"]
    if not shown:
        print("원문 조각이 아직 없습니다")
        return 0
    for it in shown:
        row = it["row"]
        origin = f" (원문 {row.get('order')} · 조각 {row.get('index')})" if row.get("order") else ""
        print(summ.item_line(by_no[it["no"]]) + origin)
    return 0


def cmd_ask_tag(a: argparse.Namespace) -> int:
    """질문 창 물음 글에 넣을 표지 한 줄. 닫기 · 올리기는 지금 남은 항목 번호를 모두 넣는다."""
    modes = [bool(a.items), a.close, a.promote]
    if modes.count(True) != 1:
        raise ol.LedgerError("항목 번호들, --close, --promote 가운데 하나만 주세요")
    data, state = _load(a)
    action = "닫기" if a.close else "올리기" if a.promote else ""
    if action:
        nos = list(state["remaining"])
        if not nos:
            raise ol.LedgerError("남은 항목이 없어 표지를 만들 수 없습니다")
    else:
        nos = _known(state, _numbers(a.items))
    print(tcs.ask_tag(data.name, nos, action))
    return 0


def cmd_brief_head(a: argparse.Namespace) -> int:
    """일꾼에게 들어갈 카드 머리."""
    print(tcs.brief_head(tcs.load_card(_card_name(a), PROJECT_ROOT)))
    return 0


def cmd_judge_brief(a: argparse.Namespace) -> int:
    """판정 일꾼 지시문 첫 줄 표지 — 번호 · 전부 · 목표."""
    if a.items and a.goals:
        raise ol.LedgerError("--items 와 --goals 는 같이 쓸 수 없습니다")
    data, state = _load(a)
    nos = _known(state, _numbers([a.items])) if a.items else None
    print(tcs.judge_tag(data.name, nos, goals=a.goals))
    return 0


def cmd_summary(a: argparse.Namespace) -> int:
    """보고 글에 붙일 카드 요약([Q])."""
    _sync()
    data, state = _load(a)
    print(summ.build_summary(data, state))
    return 0


def cmd_status(a: argparse.Namespace) -> int:
    """큰 일 사유 · 항목 상태 · 풀어 준 줄. 남은 항목이 있으면 1(가벼운 카드는 늘 0)."""
    _sync()
    _, state = _load(a)
    if a.json:
        print(json.dumps(state, ensure_ascii=False, indent=2))
    else:
        print("\n".join(summ.status_lines(state)))
    return 1 if state["remaining"] else 0


# ---------------------------------------------------------------- 닫기([E3])

def _events_path(data: CardData) -> Path:
    return data.card_dir / "events.jsonl"


def _ends(data: CardData) -> dict[str, Any]:
    """붙은 창마다 장부 셋의 끝 줄 번호. 창이 하나면 평평하게 적는다(task_card_state_load 가 둘 다 읽는다)."""
    per: dict[str, dict[str, int]] = {}
    for sid in data.sessions:
        base = ol.tasks_root() / "_sessions" / sid
        per[sid] = {f: len(ol.read_checked(base / f"{f}.jsonl")[0]) if (base / f"{f}.jsonl").is_file() else 0
                    for f in FILES}
    return next(iter(per.values())) if len(per) == 1 else per


def _write_closed(data: CardData) -> None:
    ol.append(_events_path(data), "closed", "task_card close", ends=_ends(data))
    for sid in data.sessions:  # 이 카드를 가리키던 창의 card 파일을 비운다
        f = _card_file(sid)
        if f.is_file() and f.read_text(encoding="utf-8").strip() == data.name:
            f.write_text("", encoding="utf-8")


def _gate_fields(state: dict[str, Any]) -> dict[str, Any]:
    """gate 줄 칸. `reasons` 는 큰 일 사유 그대로(order_report 가 읽는다), 남은 항목 번호는 `remaining`."""
    return {"reasons": list(state["reasons"]), "remaining": list(state["remaining"])}


def _log_would_once(data: CardData, state: dict[str, Any]) -> None:
    """같은 카드 · 장치 · 규칙의 짝은 `would/<장치>-<규칙>` 표시 파일로 한 번만 적는다(§3.1-4)."""
    mark = data.card_dir / "would" / f"{GATE_DEVICE}-{GATE_RULE}"
    if mark.exists():
        return
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("", encoding="utf-8")
    ol.log_gate(GATE_DEVICE, GATE_RULE, card=data.name, would="deny", **_gate_fields(state))


def _refuse(data: CardData, state: dict[str, Any]) -> int:
    ol.log_gate(GATE_DEVICE, GATE_RULE, card=data.name, did="deny", **_gate_fields(state))
    lines = [f"카드 {data.name} 을 닫을 수 없습니다. 남은 항목이 {len(state['remaining'])}개 있습니다:"]
    lines += summ.remaining_text(state) + summ.released_text(state)
    lines.append("항목을 채우거나, 사장님께 `task_card.py ask-tag --close` 표지로 여쭌 뒤 "
                 "`close --force --pick <번호>` 로 닫으세요")
    print("\n".join(lines))
    return 1


def _warn_open(data: CardData, state: dict[str, Any]) -> None:
    n = len(state["remaining"])
    print(f"경고: 남은 항목 {n}개인 채 닫습니다(지금은 기록만 하는 방식이라 막지 않습니다)", file=sys.stderr)
    for line in summ.remaining_text(state) + summ.released_text(state):
        print(line, file=sys.stderr)


def _check_force(a: argparse.Namespace, data: CardData, state: dict[str, Any]) -> int:
    """`--force` 의 답이 닫기 표지에 남은 번호를 다 담았는지 따진다. 맞으면 force 줄을 적고 0, 아니면 3.
    직접 써서 답하셨으면 그 답은 "확인 안 한 말씀"에서 뺀다."""
    data = words.without(data, a.pick)
    state = tcs.card_state(data, PROJECT_ROOT, summ.subagents_dirs(data))
    ok, why = chk.check_approval(a.pick, data.name, set(state["remaining"]), "닫기")
    late = words.stale_approval(data, state["remaining"], a.pick) if ok else ""
    if late or not ok:
        print(f"이 승인으로는 닫을 수 없습니다: {late or why}", file=sys.stderr)
        return 3
    ol.append(_events_path(data), "force", "task_card close", items=sorted(state["remaining"]), pick=a.pick)
    return 0


def _require_open(data: CardData) -> None:
    if data.status == "closed":
        raise ol.LedgerError(f"이미 닫힌 카드입니다: {data.name}")
    if data.status == "moved":
        raise ol.LedgerError(f"다른 카드로 옮겨 간 카드입니다: {data.name}")
    if data.status == "missing":
        raise ol.LedgerError(f"카드 장부가 통째로 없어져 닫을 수 없습니다: {data.name}")


def cmd_close(a: argparse.Namespace) -> int:
    """카드를 닫는다. 남은 항목이 있으면 enforce 에서 1, log 에서는 경고하고 닫는다. 가벼운 카드는 늘 0."""
    _sync()
    if bool(a.force) != bool(a.pick):
        raise ol.LedgerError("--force 와 --pick <번호> 는 함께 줘야 합니다")
    data, state = _load(a)
    _require_open(data)
    if state["remaining"]:
        if a.force:
            code = _check_force(a, data, state)
        else:
            code = _remaining_gate(data, state)
        if code:
            return code
    _write_closed(data)
    print(f"카드 {data.name} 을 닫았습니다")
    return 0


def _remaining_gate(data: CardData, state: dict[str, Any]) -> int:
    """남은 항목이 있고 `--force` 가 없을 때: enforce 면 거절(1), log 면 경고 + would 한 줄(0), off 면 그냥 0."""
    way = ol.mode(GATE_DEVICE)
    if way == "enforce":
        return _refuse(data, state)
    if way == "log":
        _warn_open(data, state)
        _log_would_once(data, state)
    return 0


# ---------------------------------------------------------------- 명령줄

def _build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--card", help="카드 이름(없으면 이 창의 열린 카드)")
    ap = argparse.ArgumentParser(prog="task_card.py", description="카드 읽기 · 닫기 명령")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("owner", parents=[common])
    s.add_argument("--last", type=int, default=None)
    s.add_argument("--unsorted", action="store_true", help="아직 가르지 않은 말씀만")
    s.set_defaults(func=cmd_owner)
    s = sub.add_parser("clause", parents=[common])
    s.add_argument("sub", choices=["list"])
    s.set_defaults(func=cmd_clause)
    s = sub.add_parser("ask-tag", parents=[common])
    s.add_argument("items", nargs="*")
    s.add_argument("--close", action="store_true")
    s.add_argument("--promote", action="store_true")
    s.set_defaults(func=cmd_ask_tag)
    sub.add_parser("brief-head", parents=[common]).set_defaults(func=cmd_brief_head)
    s = sub.add_parser("judge-brief", parents=[common])
    s.add_argument("--items", default="")
    s.add_argument("--goals", action="store_true")
    s.set_defaults(func=cmd_judge_brief)
    sub.add_parser("summary", parents=[common]).set_defaults(func=cmd_summary)
    s = sub.add_parser("status", parents=[common])
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_status)
    s = sub.add_parser("close", parents=[common])
    s.add_argument("--force", action="store_true")
    s.add_argument("--pick", default="")
    s.set_defaults(func=cmd_close)
    return ap


def main(argv: list[str] | None = None) -> int:
    """들머리. `argv[0]` 이 명령 이름이다(예 `["status", "--json"]`). 끝 코드는 모듈 머리글을 본다."""
    try:
        a = _build_parser().parse_args(sys.argv[1:] if argv is None else list(argv))
    except SystemExit as exc:  # argparse 는 쓰임 오류에 2, --help 에 0 으로 끝낸다
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return a.func(a)
    except ol.LedgerError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
