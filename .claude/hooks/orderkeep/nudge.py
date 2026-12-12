"""알림 줄 훅(설계서 [F] · [G] · [Q], U11) — 사장님 글이 올 때 모델에게 넣는 알림 줄.

도는 때: UserPromptSubmit, [A1](`prompt.py`) 바로 뒤. 줄은 모두 `additionalContext` 로 넣고 모아서
1,000자 안이다(줄이 넘치면 뒤 줄을 빼고, 한 번만 알리는 줄은 넣지 못했으면 표시도 안 한다).
1 · 3 · 9 는 모든 창에서, 나머지는 큰 일 카드가 붙은 창에서만 넣는다.

1. 차이표 — "왜"와 시안 낱말이 든 글에 "사과로 시작하지 말고 차이표로 답하라".
2. 큰 일로 잡힘(한 번) · 4. 새 창 권고([G], 두 번째 압축 뒤 한 번, 카드 이름 포함).
3. 질문 창이 닫힘 — 짝 없는 `ask` 를 `closed` 로 적는다.
5. 표지 든 질문 창이 다섯 번째(한 번) · 6. 새 항목 · 승인이 생김("summary 를 붙여라") ·
7. 새 `goal` 의 판정이 아직 없음("judge-brief --goals").
8. 남은 항목 수 — [E2] 가 사장님 Cursor 화면에 안 보여(§6.4 ①) 같은 글을 이 길로 한 번 더 넣는다.
9. 백그라운드 판정을 버림([E1]) — SubagentStop 길(`judge_stop.py`)의 글은 화면에만 뜨고 총괄에게 가지 않는다.
   `gate_log.jsonl` 에서 이 창의 `device=judge_stop` · `rule=judge-skip` 줄 가운데 아직 알리지 않은 것을
   맨 앞에 한 번 넣고 `notified what="judge-skip:<줄 번호>"` 로 표시한다. 이 줄만은 기계 글
   (`<task-notification` 등 — 백그라운드 판정 일꾼이 끝났다는 알림이 바로 이 글이다)에서도 넣는다.

설계서 [F] 와 다르게 한 곳: 훅 고장 · 셸이 장부를 건드림 · 장부가 깨짐 알림은 `systemMessage` 만이 아니라
`additionalContext` 에도 넣는다(Cursor 화면에서 `systemMessage` 가 안 보임). 알린 것은 `state.jsonl` 에
`notified` 로 적어 두 번 알리지 않는다.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import Any, Callable

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
from task_card_state_items import ITEM_KINDS  # noqa: E402

from . import edits  # noqa: E402
from . import turn_end  # noqa: E402

DEVICE = "nudge"
BY = "orderkeep.nudge"
BUDGET = 1000
FAILURES_SHOWN = 3
APPROVAL_KINDS = ("allow", "short", "uncover", "force")
ASK_LIMIT = 5
COMPACT_LIMIT = 2
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
_WHY_RE = re.compile(r"왜")
_MOCK_RE = re.compile(r"목업|시안|똑같이|다르|안\s*만들|지시대로|말한\s*대로")

DIFF_TABLE = ("사과로 시작하지 말 것. 카드가 있으면 비교 보고서와 원문 대조표로 차이표(시안 줄이나 원문 · 실제 · "
              "다른 점)를 보이고, 어디서 샜는지(압축 · 일꾼 지시 · 관문 · 잣대 바꿔치기 중 무엇) 한 줄, "
              "다시 안 새게 할 장치 한 줄로 답할 것.")
CLOSED_ASK = "질문 창이 답 없이 닫혔습니다. 그 물음에 기댄 일은 하지 마세요."
SUMMARY_LINE = "카드에 새 항목이나 승인이 생겼습니다. 보고 글에 `task_card.py summary` 를 붙이세요."
GOALS_LINE = ("만들기 전에 판정 일꾼에게 기준부터 보이세요: `task_card.py judge-brief --goals` "
              "(목표 기준을 새로 적었고 판정이 아직 없습니다)")

Line = tuple[str, Callable[[], None] | None]  # (넣을 글, 넣은 뒤 할 일 — 표시 적기)


# ---------------------------------------------------------------- 도우미

def _safe(fn: Callable[[], Any], sid: str, default: Any) -> Any:
    """한 줄 장치가 고장 나도 다른 줄은 간다. 고장은 `hook_errors.jsonl` 에 적는다."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
        return default


def _one_line(text: Any, limit: int = 160) -> str:
    return " ".join(str(text or "").split())[:limit]


def _keep_tail(text: Any, limit: int) -> str:
    """한 줄로 펴서 `limit` 자 안으로 — 넘치면 가운데를 줄이고 마지막 문장(무엇을 하라는 말)은 살린다."""
    flat = _one_line(text, 10**6)
    if len(flat) <= limit:
        return flat
    head, dot, tail = flat.rpartition(". ")
    if not dot or len(tail) > limit // 2:
        return flat[:limit]
    return f"{head[:limit - len(tail) - 2]}… {tail}"


def _tag_text(tag: Any) -> str:
    return " ".join(str(t) for t in tag) if isinstance(tag, (list, tuple)) else str(tag or "")


def _marker(sid: str, what: str) -> Callable[[], None]:
    return lambda: turn_end.mark(sid, what)


def _markers(sid: str, whats: list[str]) -> Callable[[], None]:
    def run() -> None:
        for what in whats:
            turn_end.mark(sid, what)
    return run


# 알림 줄에 보이는 버린 까닭(가장 늦은 한 건)의 글자 상한 — 마지막 문장(다른 창 말 · 다시 부르라는 말)은
# `_keep_tail` 이 살린다. 나머지는 "모두 N건"으로 세기만 해서, 몇 건이 쌓여도 줄이 500자를 넘지 않아 같은 턴의
# 다른 줄(차이표 안내 등)을 1,000자 예산 밖으로 밀어내지 않는다(검토 7차).
SKIP_REASON_MAX = 280


# ---------------------------------------------------------------- 모든 창의 줄(1 · 3)

def diff_table_lines(prompt: str) -> list[Line]:
    """[F] 1 — 사장님 글에 "왜"와 시안 낱말이 함께 있으면 차이표 줄."""
    return [(DIFF_TABLE, None)] if _WHY_RE.search(prompt) and _MOCK_RE.search(prompt) else []


def closed_ask_lines(sid: str) -> list[Line]:
    """[F] 3 — 짝 없는 물음을 `closed` 로 적고 알린다."""
    path = ol.tasks_root() / "_sessions" / sid / "owner.jsonl"
    if not path.is_file():
        return []
    rows = ol.read(path)
    paired = {r.get("tool_use_id") for r in rows if r.get("k") in ("answer", "no-answer", "closed")}
    open_asks = [r for r in rows if r.get("k") == "ask" and r.get("tool_use_id") not in paired]
    if not open_asks:
        return []

    def close_all() -> None:
        for r in open_asks:
            ol.append(path, "closed", BY, tool_use_id=r.get("tool_use_id"))
    return [(CLOSED_ASK, close_all)]


def judge_skip_lines(sid: str, seen: set[str]) -> list[Line]:
    """[E1] · [F] 9 — 백그라운드 판정 일꾼의 보고를 버린 까닭(아직 안 알린 것)을 한 줄로 한 번.

    Args:
        sid: 창 번호.
        seen: 이미 알린 표시(`notified` 의 `what`)들.

    Returns:
        버린 줄이 있으면 (글, 표시 적기) 하나. 글에는 가장 늦은 한 건만 담고 모두 몇 건인지만 세며,
        표시는 모두 적는다.
    """
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    if not path.is_file():
        return []
    new = [r for r in ol.read(path)
           if r.get("session") == sid and r.get("device") == "judge_stop" and r.get("rule") == "judge-skip"
           and f"judge-skip:{r['n']}" not in seen]
    if not new:
        return []
    reasons = [str((r.get("reasons") or [""])[0]) for r in new]
    last = f"카드 {new[-1].get('card')} — {_keep_tail(reasons[-1], SKIP_REASON_MAX)}"
    more = f"(모두 {len(new)}건, 가장 늦은 것만 보입니다)" if len(new) > 1 else ""
    # 까닭 글이 모두 다시 부르라는 말로 끝나면 같은 말을 또 붙이지 않는다
    tail = "" if all(w.rstrip(". ").endswith("주세요") for w in reasons) else ". 판정이 필요하면 표지 한 줄로 판정 일꾼을 다시 부르세요"
    text = f"백그라운드 판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다{more}: {last}{tail}."
    return [(text, _markers(sid, [f"judge-skip:{r['n']}" for r in new]))]


# ---------------------------------------------------------------- 큰 일 카드 창의 줄(2 · 4 · 5 · 6 · 7 · 8)

def big_line(sid: str, card: str, state: dict[str, Any], seen: set[str]) -> list[Line]:
    """[F] 2 — 큰 일 사유가 처음 섰으면 한 번. 알아볼 이름은 사장님께 여쭙지 않는다(G9)."""
    key = f"big:{card}"
    if key in seen:
        return []
    text = (f"큰 일로 잡혔습니다(사유: {turn_end.reason_words(state['reasons'])}). "
            "`task_card.py owner` 로 사장님 글을 보고 `order --pick` 으로 원문을 올리세요. "
            "알아볼 이름은 `open <이름>` 으로 붙입니다.")
    return [(text, _marker(sid, key))]


def new_window_line(sid: str, card: str, rows: list[dict[str, Any]], seen: set[str]) -> list[Line]:
    """[G] — 큰 일 사유가 선 뒤 압축이 두 번째가 되면 한 번. 새 창이 앞 카드에 닿는 길은 `attach` 한 줄뿐이다."""
    key = f"newwin:{card}"
    marks = [r["n"] for r in rows if r.get("what") in (f"big:{card}", f"big-turn:{card}")]
    if key in seen or not marks:
        return []
    path = turn_end.state_path(sid)
    compacts = [r for r in ol.read(path) if r.get("k") == "compact" and r["n"] > min(marks)]
    if len(compacts) < COMPACT_LIMIT:
        return []
    text = (f"단위가 큽니다. 커밋하고 새 창에서 `python tools/harness/task_card.py attach {card}` "
            "으로 이어 가세요.")
    return [(text, _marker(sid, key))]


def ask_count_line(sid: str, card: str, data: Any, seen: set[str]) -> list[Line]:
    """[Q] — 이 카드의 표지가 든 물음이 다섯 번째가 되면 한 번."""
    key = f"ask5:{card}"
    head = f"[카드 {card} "
    ids = {r.get("tool_use_id") for r in data.owner
           if r.get("k") == "ask" and _tag_text(r.get("tag")).startswith(head)}
    if key in seen or len(ids) < ASK_LIMIT:
        return []
    text = (f"이 카드에서 표지가 든 질문 창이 {len(ids)}번째입니다. 중요한 갈림길만 묻고 "
            "나머지는 `task_card.py summary` 로 보고 글에 붙여 알리세요.")
    return [(text, _marker(sid, key))]


def summary_line(sid: str, card: str, data: Any, seen: set[str]) -> list[Line]:
    """[F] 6 — 지난 턴에 카드에 새 항목이나 승인이 생겼으면 한 번(적어 둔 가장 큰 줄 번호보다 큰 줄이 있을 때)."""
    prefix = f"summary:{card}:"
    done = max((int(w[len(prefix):]) for w in seen if w.startswith(prefix)), default=0)
    newest = max((int(r.get("n") or 0) for r in data.events
                  if r.get("k") in ITEM_KINDS + APPROVAL_KINDS), default=0)
    if newest <= done:
        return []
    return [(SUMMARY_LINE, _marker(sid, f"{prefix}{newest}"))]


def goal_line(sid: str, card: str, state: dict[str, Any], data: Any, seen: set[str]) -> list[Line]:
    """[F] 7 — 새로 적은 `goal` 의 `goal_checks` 판정이 아직 없으면 한 번([I])."""
    checked = {r.get("item") for r in data.events if r.get("k") == "goal_check"}
    fresh = [it["no"] for it in state["items"]
             if it["kind"] == "goal" and not it["virtual"] and it["no"] not in checked
             and f"goal:{card}:{it['no']}" not in seen]
    if not fresh:
        return []
    return [(GOALS_LINE, _markers(sid, [f"goal:{card}:{no}" for no in fresh]))]


def remaining_line(state: dict[str, Any]) -> list[Line]:
    """[E2] 를 이 길로 한 번 더 — 남은 항목이 있거나 풀어 준 줄이 있으면 "답 첫 줄에 적어라"."""
    n = len(state["remaining"])
    released = turn_end.released_text(state["released"])
    if not n and not released:
        return []
    text = f"작업 카드 {state['card']}: 남은 항목 {n}개. 이번 답 첫 줄에 이 수를 적으세요."
    return [(text + (" " + released if released else ""), None)]


def card_lines(sid: str, card: str, payload: dict[str, Any], seen: set[str],
               rows: list[dict[str, Any]]) -> tuple[list[Line], list[str]]:
    """카드가 붙은 창의 줄들과, 장부 이상 알림(고장 · 건드림 · 깨짐)."""
    data = tcs.load_card(card, edits.project_root(payload))
    state = tcs.card_state(data)
    alerts = _safe(lambda: ledger_alerts(sid, card, state, data, seen), sid, [])
    if not state["big"]:
        return [], alerts
    lines = big_line(sid, card, state, seen)
    lines += _safe(lambda: new_window_line(sid, card, rows, seen), sid, [])
    lines += _safe(lambda: ask_count_line(sid, card, data, seen), sid, [])
    lines += _safe(lambda: summary_line(sid, card, data, seen), sid, [])
    lines += _safe(lambda: goal_line(sid, card, state, data, seen), sid, [])
    lines += remaining_line(state)
    return lines, alerts


# ---------------------------------------------------------------- 고장 · 건드림 · 깨짐 알림

def failure_alerts(sid: str, seen: set[str]) -> list[str]:
    """아직 알리지 않은 훅 고장(이 창 것) — 가장 늦은 셋만 글로 내고 모두 알렸다고 적는다."""
    path = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    if not path.is_file():
        return []
    new = [r for r in ol.read(path)
           if r.get("session") in (sid, None, "") and f"error:{r['n']}" not in seen]
    for r in new:
        turn_end.mark(sid, f"error:{r['n']}")
    return [f"지시 지킴 장치 고장: {r.get('device')} {_one_line(r.get('err'))}"
            for r in new[-FAILURES_SHOWN:]]


def ledger_alerts(sid: str, card: str, state: dict[str, Any], data: Any, seen: set[str]) -> list[str]:
    """셸이 장부를 건드림(`tamper`) · 장부가 깨짐 — 한 번씩만."""
    out = []
    for r in data.events:
        key = f"tamper:{card}:{r['n']}"
        if r.get("k") == "tamper" and key not in seen:
            turn_end.mark(sid, key)
            out.append(f"셸이 장부를 건드렸습니다: {r.get('file')} — {_one_line(r.get('why'))}")
    for file, problems in state["broken"].items():
        digest = hashlib.sha1("|".join(problems).encode("utf-8")).hexdigest()[:8]
        key = f"broken:{card}:{file}:{digest}"
        if key not in seen:
            turn_end.mark(sid, key)
            out.append(f"장부가 깨졌습니다: {file} — {_one_line(problems[0] if problems else '')}")
    return out


# ---------------------------------------------------------------- 모아서 내기

def pack(lines: list[Line], budget: int = BUDGET) -> list[str]:
    """줄을 담되 1,000자를 넘기면 뺀다(아무것도 못 담았으면 넘쳐도 하나는 담는다). 담은 줄의 표시 적기만 한다.

    표시 적기가 없는 줄(차이표 안내처럼 그 턴에만 오는 줄)부터 담는다 — 표시 적기가 있는 줄은 빠져도 표시가
    안 적혀 다음 턴에 다시 오지만, 표시 없는 줄은 빠지면 다시 오지 않는다. 내는 차례는 원래 차례 그대로다.
    """
    keep: set[int] = set()
    used = 0
    for i in sorted(range(len(lines)), key=lambda i: lines[i][1] is not None):
        size = len(lines[i][0])
        if used + size > budget and keep:
            continue
        keep.add(i)
        used += size
    kept = []
    for i, (text, after) in enumerate(lines):
        if i in keep:
            kept.append(text)
            if after:
                after()
    return kept


def _context_out(lines: list[str]) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "\n".join(lines)}}


def _machine_run(sid: str) -> dict[str, Any] | None:
    """기계 글 — [F] 9 줄(백그라운드 판정을 버림)만 넣는다. 표시는 사장님 글 때와 같이 적는다."""
    text = pack(judge_skip_lines(sid, {r.get("what") for r in turn_end.notified_rows(sid)}))
    return _context_out(text) if text else None


def _run(payload: dict[str, Any], sid: str, prompt: str) -> dict[str, Any] | None:
    lines = _safe(lambda: judge_skip_lines(sid, {r.get("what") for r in turn_end.notified_rows(sid)}), sid, [])
    lines += diff_table_lines(prompt)
    lines += _safe(lambda: closed_ask_lines(sid), sid, [])
    alerts = _safe(lambda: failure_alerts(sid, {r.get("what") for r in turn_end.notified_rows(sid)}), sid, [])
    card = edits.current_card(sid)
    if card:
        rows = turn_end.notified_rows(sid)
        seen = {r.get("what") for r in rows}
        more, bad = _safe(lambda: card_lines(sid, card, payload, seen, rows), sid, ([], []))
        lines, alerts = lines + more, alerts + bad
    text = pack(lines)
    if not text and not alerts:
        return None
    body = ["[지시 지킴] " + a for a in alerts] + text
    out = _context_out(body)
    if alerts:
        out["systemMessage"] = "\n".join(alerts)
    return out


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """UserPromptSubmit 입력 하나를 받아 알림 줄을 낸다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `prompt` · `cwd` …).

    Returns:
        `additionalContext` 출력(고장 · 건드림 · 깨짐 알림이 있으면 `systemMessage` 도). 낼 줄이 없거나
        `off` 이면 None. 기계 글(`<task-notification` 등)에는 [F] 9 줄만 넣는다.
    """
    sid = str(payload.get("session_id") or "")
    prompt = str(payload.get("prompt") or "")
    if not _ID_RE.fullmatch(sid) or ol.mode(DEVICE) == "off":
        return None
    if ol.is_machine_text(prompt):
        return _safe(lambda: _machine_run(sid), sid, None)
    return _safe(lambda: _run(payload, sid, prompt), sid, None)
