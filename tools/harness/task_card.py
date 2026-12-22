"""작업 카드에 적는 명령의 들머리(설계서 [A] 명령 표 · 원문 대조 규칙, §7 U2b).

`python tools/harness/task_card.py <명령>` — 카드는 이 창의 카드다. 이 창은 환경 변수
`CLAUDE_CODE_SESSION_ID` 로 안다(없으면 끝 코드 2).

여기서 맡는 명령: open · attach · order · not-order · replace · clause split · clause merge. 시안 칸 · 목표 · 항목 · 승인 명령은
`task_card_items.py`, 바탕 도구는 `task_card_base.py`. owner · clause list · ask-tag · brief-head ·
judge-brief · summary · status · close 는 `task_card_read.py` 가 맡고, 여기서는 그 파일의 `main(argv)` 로
넘기기만 한다(함수 안에서 늦게 불러 그 파일이 아직 없어도 이 파일은 돈다).

끝 코드: 0 됨 · 1 남은 항목이 있어 거절(읽는 쪽) · 2 쓰임 오류 · 없는 카드나 창 · 3 원문 · 승인 대조 실패.
`ORDER.md` 는 장부의 사장님 글에서 통째로 다시 만든다(만드는 곳은 `task_card_words.py` 한 곳).
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Any

import order_ledger as ol
import order_ledger_checks as chk
import task_card_base as b
import task_card_items as ci
import task_card_state as tcs
import task_card_state_load as tcsl
import task_card_words as words
from task_card_words import rebuild_order_md

READ_COMMANDS = ("owner", "ask-tag", "brief-head", "judge-brief", "summary", "status", "close")
ORDER_KINDS = ("prompt", "answer")


def cmd_open(a: argparse.Namespace) -> int:
    """저절로 열린 카드에 알아볼 이름을 붙인다(새 이름 카드를 만들고 앞 카드에 `moved`)."""
    sid = b._need_session()
    if not b.NAME_RE.fullmatch(a.name):
        raise b.CmdError("이름은 영문 소문자 · 숫자 · 줄표만 쓸 수 있습니다")
    cur = b._current(sid)
    if cur and cur.name == a.name:
        print(f"이미 이 창의 카드입니다: {a.name}")
        return 0
    if (ol.tasks_root() / a.name).exists():
        raise b.CmdError(f"이미 있는 카드 이름입니다: {a.name}. 이어 가려면 attach 를 쓰세요")
    if cur and not b._is_empty(cur):
        raise b.CmdError(f"앞 카드({cur.name})에 원문이나 항목이 있어 이름을 바꿀 수 없습니다. "
                       "그 카드를 그대로 쓰세요")
    starts = b._starts_of(cur, sid) if cur else b.window_starts(sid)
    b._ev(a.name, "open", "open", base_commit=b._head_commit())
    b._ev(a.name, "attached", "open", session=sid, starts=starts)
    if cur:
        b._ev(cur.name, "moved", "open", to=a.name)
    b._write_card_file(sid, a.name)
    print(f"카드를 열었습니다: {a.name}")
    return 0


def cmd_attach(a: argparse.Namespace) -> int:
    """있는 카드에 이 창을 붙인다. 이 창의 빈 카드는 `moved` 로 비운다."""
    sid = b._need_session()
    try:
        target = b._load(a.name)
    except ol.LedgerError as exc:
        raise b.CmdError(str(exc)) from exc
    if target.status != "open":
        raise b.CmdError(f"붙을 수 없는 카드입니다({target.status}): {a.name}")
    cur = b._current(sid)
    if cur and cur.name == target.name:
        print(f"이미 이 창의 카드입니다: {a.name}")
        return 0
    if cur and not b._is_empty(cur):
        raise b.CmdError(f"이 창의 카드({cur.name})에 원문이나 항목이 있습니다. 먼저 닫으세요")
    if sid not in target.sessions:
        starts = b._starts_of(cur, sid) if cur else b.window_starts(sid)
        b._ev(target.name, "attached", "attach", session=sid, starts=starts)
    if cur:
        b._ev(cur.name, "moved", "attach", to=target.name)
    b._write_card_file(sid, target.name)
    print(f"카드에 붙었습니다: {target.name}")
    return 0


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def extract_part(text: str, part: str) -> str | None:
    """`part` 와 통째로 같은 이어진 문장들을 원문 그대로(띄어쓰기 · 대소문자 포함) 돌려준다. 없으면 None."""
    want = _norm(part)
    sents = chk.split_sentences(text)
    spans: list[tuple[int, int]] = []
    cursor = 0
    for s in sents:
        i = text.find(s, cursor)
        spans.append((i, i + len(s)))
        cursor = i + len(s)
    for i in range(len(sents)):
        acc = ""
        for j in range(i, len(sents)):
            acc += _norm(sents[j])
            if want and acc == want:
                return text[spans[i][0]:spans[j][1]]
            if len(acc) >= len(want):
                break
    return None


def effective_text(row: dict[str, Any]) -> str:
    """원문 줄이 말하는 글 — 골라낸 부분이 있으면 그것, 없으면 글 전체."""
    if tcs.is_answer_text(str(row.get("text") or "")):
        return str(row.get("text") or "")  # 질문 창 답은 물음과 한 쌍이라 잘라 쓰지 않는다
    return str(row.get("part") or row.get("text") or "")


def _picked_text(data: tcsl.CardData, pick: str) -> str:
    """장부에서 고른 글. 못 고르면 끝 코드 3."""
    try:
        row = chk.resolve_pick(pick)
    except ol.LedgerError as exc:
        raise b.CmdError(str(exc), 3) from exc
    prefix = pick.strip().split(":", 1)[0]
    if not any(s.startswith(prefix) for s in data.sessions):
        raise b.CmdError("이 카드에 붙은 창의 글이 아닙니다", 3)
    if row.get("k") not in ORDER_KINDS:
        raise b.CmdError("사장님 글이나 질문 창의 답만 원문으로 올릴 수 있습니다", 3)
    text = source_text(row)
    own = str((row.get("text") if row.get("k") == "prompt" else row.get("picked")) or "")
    if not own.strip() or ol.is_machine_text(own):
        raise b.CmdError("빈 글이나 기계가 보낸 글은 원문으로 올릴 수 없습니다", 3)
    return text


def source_text(row: dict[str, Any]) -> str:
    """장부 줄이 원문으로 올라갈 때의 글. 직접 쓰신 글은 그대로, 질문 창 답은 `[질문 창 답] 물음 → 고른 글`.

    원문 줄의 글이 장부와 글자까지 같은지 대는 기준도 이 함수다(`order_matches_ledger`).
    """
    if row.get("k") == "prompt":
        return str(row.get("text") or "")
    return tcs.answer_order_text(row.get("q"), row.get("picked"))


def order_matches_ledger(order_row: dict[str, Any]) -> bool:
    """카드의 원문 줄이 장부(`pick` 이 가리키는 줄)에서 만든 글과 글자까지 같은가. 장부를 못 찾으면 거짓."""
    try:
        return str(order_row.get("text") or "") == source_text(chk.resolve_pick(str(order_row.get("pick"))))
    except ol.LedgerError:
        return False


def cmd_order(a: argparse.Namespace) -> int:
    """장부의 글을 원문으로 올리고 문장 단위 조각을 만든다."""
    sid = b._need_session()
    data = b._need_card(sid)
    text = _picked_text(data, _full_pick(a.pick, sid))
    part = None
    if a.part is not None and tcs.is_answer_text(text):
        raise b.CmdError("질문 창 답은 일부만 올릴 수 없습니다. `--part` 없이 통째로 올리세요", 3)
    if a.part is not None:
        part = extract_part(text, a.part)
        if part is None:
            raise b.CmdError("`--part` 가 그 글 안의 문장과 통째로 같지 않습니다", 3)
    a.pick = _full_pick(a.pick, sid)
    if any(r.get("k") == "order" and r.get("pick") == a.pick and r.get("part") == part
           for r in data.events):
        print("이미 올린 원문입니다")
        return 0
    row = b._ev(data.name, "order", "order", pick=a.pick, text=text, part=part)
    # 질문 창 답은 물음과 고른 글이 한 쌍이라 한 조각으로 둔다(문장으로 끊으면 고른 글이 물음과 떨어진다).
    whole = tcs.is_answer_text(text) and part is None
    sentences = [text] if whole else chk.clause_sentences(part or text)
    for i, s in enumerate(sentences, 1):
        b._ev(data.name, "clause", "order", order=row["n"], index=i, text=s)
    rebuild_order_md(data.name)
    print(f"원문 {row['n']}번을 올렸습니다(조각 {len(sentences)}개)")
    return 0


def _full_pick(pick: str, sid: str) -> str:
    """줄 번호만 주면 이 창의 글로 읽는다(`3` → `<창 번호 앞 8자>:3`)."""
    pick = pick.strip()
    return f"{sid[:8]}:{pick}" if pick.isdigit() else pick


def cmd_not_order(a: argparse.Namespace) -> int:
    """말씀이 지시가 아니라고 가른다(물음 · 진행 확인 · 맞장구 같은 글). 까닭을 함께 적는다."""
    sid = b._need_session()
    data = b._need_card(sid)
    if not a.why.strip():
        raise b.CmdError("`--why` 에 지시가 아닌 까닭을 적으세요")
    picks = list(dict.fromkeys(_full_pick(p, sid) for p in a.pick))
    left = {words.label(r) for r in words.unsorted_words(data)}  # 일부만 올린 말씀은 남은 글을 여기서 가를 수 있다
    for pick in picks:  # 하나라도 못 고르면 아무것도 적지 않는다
        _picked_text(data, pick)
        head, _, line = pick.partition(":")
        if f"{head[:8]}:{line}" not in left and any(r.get("k") == "order" and r.get("pick") == pick for r in data.events):
            raise b.CmdError(f"이미 원문으로 올린 글입니다: {pick}")
    done = {r.get("pick") for r in data.events if r.get("k") == "not-order"}
    for pick in picks:
        if pick not in done:
            b._ev(data.name, "not-order", "not-order", pick=pick, why=a.why.strip())
    rebuild_order_md(data.name)
    print(f"지시가 아닌 말씀으로 적었습니다: {' · '.join(picks)}")
    return 0


def cmd_replace(a: argparse.Namespace) -> int:
    """나중 말씀을 원문으로 올리고, 그 말씀이 바꾼 옛 조각을 '바뀜' 으로 적는다."""
    sid = b._need_session()
    data = b._need_card(sid)
    a.pick = _full_pick(a.pick, sid)
    _picked_text(data, a.pick)
    nos = [int(x) for x in re.findall(r"\d+", a.items)] if re.fullmatch(r"[#\d,\s]+", a.items) else []
    if not nos:
        raise b.CmdError("바뀐 조각 번호를 `3` 이나 `3,5` 처럼 적으세요")
    new = chk.resolve_pick(a.pick)
    orders = {r.get("n"): r for r in data.events if r.get("k") == "order"}
    gone = {int(r.get("item") or 0): r.get("pick") for r in data.events if r.get("k") == "replace"}
    for no in nos:
        if gone.get(no, a.pick) != a.pick:
            now = [f"#{it['no']}" for it in b._items_of(data).values() if it["kind"] == "clause"
                   and (orders.get(it["row"].get("order")) or {}).get("pick") == gone[no]]
            raise b.CmdError(f"조각 #{no} 은 이미 바뀐 지시입니다. 그 뒤의 지시 {' · '.join(now)} 가운데 바꾸신 조각을 고르세요")
        src = str((orders.get(b._clause_item(data, no)["row"].get("order")) or {}).get("pick") or "")
        try:
            old = chk.resolve_pick(src)
        except ol.LedgerError as exc:
            raise b.CmdError(f"조각 #{no} 의 원문을 장부에서 못 찾았습니다: {exc}", 3) from exc
        same_window = src.split(":")[0][:8] == a.pick.split(":")[0][:8]
        later = new["n"] > old["n"] if same_window else str(new.get("t")) > str(old.get("t"))
        if not later:
            raise b.CmdError(f"조각 #{no} 보다 나중에 하신 말씀만 그 지시를 바꿀 수 있습니다", 3)
    code = cmd_order(a)
    if code:
        return code
    done = words.changed_numbers(data)
    part = extract_part(_picked_text(data, a.pick), a.part) if a.part is not None else None
    for no in dict.fromkeys(nos):
        if no not in done:
            b._ev(data.name, "replace", "replace", item=no, pick=a.pick, part=part)
    rebuild_order_md(data.name)
    print("바꾸신 지시로 적었습니다: " + " · ".join(f"#{n}" for n in nos))
    return 0


def cmd_clause(a: argparse.Namespace) -> int:
    """조각을 나누거나 합친다. 새 조각이 더해질 뿐 원래 조각은 남는다(빼는 길은 없다)."""
    data = b._need_card(b._need_session())
    first = b._clause_item(data, a.n)["row"]
    nxt = max((int(r.get("index") or 0) for r in data.events
               if r.get("k") == "clause" and r.get("order") == first.get("order")), default=0) + 1
    if a.sub == "split":
        text = str(first.get("text") or "")
        pos = text.find(a.at) if a.at else -1
        if pos <= 0 or not text[pos:].strip() or not text[:pos].strip():
            raise b.CmdError("`--at` 글이 조각 안에 있어야 하고, 앞뒤 모두 비지 않아야 합니다")
        for k, piece in enumerate((text[:pos].strip(), text[pos:].strip())):
            b._ev(data.name, "clause", "clause", order=first.get("order"), index=nxt + k, text=piece)
        print(f"조각 #{a.n} 을 둘로 나눈 조각을 더했습니다")
        return 0
    second = b._clause_item(data, a.m)["row"]
    if a.n == a.m:
        raise b.CmdError("서로 다른 조각 둘을 고르세요")
    (low_no, low), (high_no, high) = sorted([(a.n, first), (a.m, second)], key=lambda x: x[0])
    b._ev(data.name, "clause", "clause", order=low.get("order"), index=nxt,
        text=f"{low.get('text')} {high.get('text')}")
    print(f"조각 #{low_no} · #{high_no} 을 합친 조각을 더했습니다")
    return 0


def _add_card_parsers(sub: Any) -> None:
    sub.add_parser("open").add_argument("name")
    sub.add_parser("attach").add_argument("name")
    o = sub.add_parser("order")
    o.add_argument("--pick", required=True, help="장부 번호 `<창 앞 8자>:<줄>`. 이 창의 글이면 줄 번호만 적어도 된다")
    o.add_argument("--part", help="그 글의 일부만 올릴 때 그 문장 그대로")
    n = sub.add_parser("not-order", help="지시가 아닌 말씀으로 가른다")
    n.add_argument("--pick", required=True, nargs="+", help="장부 번호. 여러 개를 띄어 적어도 된다")
    n.add_argument("--why", required=True, help="지시가 아닌 까닭")
    r = sub.add_parser("replace", help="나중 말씀이 앞 지시를 바꾸셨다고 가른다")
    r.add_argument("items", help="바뀐 원문 조각 번호. 여럿이면 쉼표로")
    r.add_argument("--pick", required=True, help="바꾸신 말씀의 장부 번호")
    r.add_argument("--part", help="그 말씀의 일부만 올릴 때 그 문장 그대로")
    c = sub.add_parser("clause")
    cs = c.add_subparsers(dest="sub", required=True)
    cs.add_parser("list")
    sp = cs.add_parser("split")
    sp.add_argument("n", type=int)
    sp.add_argument("--at", required=True)
    mg = cs.add_parser("merge")
    mg.add_argument("n", type=int)
    mg.add_argument("m", type=int)


def _add_mockup_parsers(sub: Any) -> None:
    c = sub.add_parser("cover")
    c.add_argument("target", help="시안 칸 `<시안 파일>:<시작 줄>-<끝 줄>`")
    c.add_argument("--state", required=True, help="견줄 때 화면의 상태(예: 기본, 창 열림)")
    c.add_argument("--viewport", required=True, choices=ci.VIEWPORTS)
    c.add_argument("--data", default="", help="화면에 넣을 준비물 자료")
    c.add_argument("--anchor", required=True, help="시안에서 이 칸을 다시 찾을 글: `#id` · `.class` · 그 줄에 있는 글자")
    for opt in ("--url", "--scope", "--real-state"):  # 실제 화면 주소 · 견줄 영역 · 실제 화면의 상태(없으면 비교 때 지난 보고서 값)
        c.add_argument(opt, default="")
    c.add_argument("--login", default="", choices=("", *ci.LOGIN_LABELS))  # 이름표만 — 계정 · 비밀번호는 안 적는다
    u = sub.add_parser("uncover")
    u.add_argument("item", type=int)
    u.add_argument("--pick", required=True)
    sub.add_parser("no-mockup").add_argument("reason")
    s = sub.add_parser("small")
    s.add_argument("file")
    s.add_argument("reason")


def _add_item_parsers(sub: Any) -> None:
    g = sub.add_parser("goal")
    g.add_argument("criterion")
    g.add_argument("--cmd", required=True)
    g.add_argument("--for", dest="for_", required=True)
    g.add_argument("--watch", nargs="+")
    k = sub.add_parser("add-check")
    k.add_argument("item")
    k.add_argument("--kind", required=True, choices=ci.KINDS)
    r = sub.add_parser("research").add_subparsers(dest="sub", required=True).add_parser("add")
    r.add_argument("path")
    r.add_argument("note")
    w = sub.add_parser("wording").add_subparsers(dest="sub", required=True).add_parser("add")
    w.add_argument("text")
    w.add_argument("meaning")
    w.add_argument("--basis", required=True)
    al = sub.add_parser("already")
    al.add_argument("claim")
    al.add_argument("--evidence", required=True)
    al.add_argument("--for", dest="for_", required=True)
    for name in ("allow", "short"):
        p = sub.add_parser(name)
        p.add_argument("item", type=int)
        p.add_argument("--pick", required=True)


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="task_card.py")
    sub = ap.add_subparsers(dest="command", required=True)
    _add_card_parsers(sub)
    _add_mockup_parsers(sub)
    _add_item_parsers(sub)
    return ap


def _forward(argv: list[str]) -> int:
    """읽기 · 닫기 명령은 `task_card_read.main(argv)` 로 넘긴다(명령 이름부터 그대로)."""
    try:
        import task_card_read
    except ModuleNotFoundError as exc:
        if exc.name != "task_card_read":
            raise
        print("오류: task_card_read.py 가 아직 없어 읽기 · 닫기 명령을 쓸 수 없습니다", file=sys.stderr)
        return 2
    return int(task_card_read.main(argv))


def is_forwarded(argv: list[str]) -> bool:
    """`task_card_read.py` 가 맡는 명령인가(`clause list` 포함)."""
    return bool(argv) and (argv[0] in READ_COMMANDS or argv[:2] == ["clause", "list"])


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if is_forwarded(argv):
        return _forward(argv)
    a = _build_parser().parse_args(argv)
    try:
        return HANDLERS[a.command](a)
    except b.CmdError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return exc.code
    except ol.LedgerError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2


HANDLERS = {"open": cmd_open, "attach": cmd_attach, "order": cmd_order, "not-order": cmd_not_order,
            "replace": cmd_replace, "clause": cmd_clause,
            "cover": ci.cmd_cover, "uncover": ci.cmd_uncover, "no-mockup": ci.cmd_no_mockup,
            "small": ci.cmd_small, "goal": ci.cmd_goal, "add-check": ci.cmd_add_check,
            "research": ci.cmd_research, "wording": ci.cmd_wording, "already": ci.cmd_already,
            "allow": ci.cmd_allow, "short": ci.cmd_short}


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
