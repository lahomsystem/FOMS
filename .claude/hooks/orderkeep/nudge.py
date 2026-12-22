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
   총괄이 풀어 준 줄은 까닭마다 100자로 자르고 세 줄까지만 보이며 나머지는 "외 N줄" 로 센다.
9. 백그라운드 판정을 버림([E1]) — SubagentStop 길(`judge_stop.py`)의 글은 화면에만 뜨고 총괄에게 가지 않는다.
   `gate_log.jsonl` 에서 이 창의 `device=judge_stop` · `rule=judge-skip` 줄 가운데 아직 알리지 않은 것을
   맨 앞에 한 번 넣고 `notified what="judge-skip:<줄 번호>"` 로 표시한다. 이 줄만은 기계 글
   (`<task-notification` 등 — 백그라운드 판정 일꾼이 끝났다는 알림이 바로 이 글이다)에서도 넣는다.
   0줄 보고 뒤 같은 일꾼의 다시 보고가 적히면(`rule=judge-recorded`) 그 일꾼의 앞선 "적지 않았습니다" 줄은
   글에서 빼고(세지도 않는다) 표시만 적으며, 실제로 적은 결과는 버림 묶음과 따로 한 줄로 알린다.

설계서 [F] 와 다르게 한 곳: 훅 고장 · 셸이 장부를 건드림 · 장부가 깨짐 알림은 `systemMessage` 만이 아니라
`additionalContext` 에도 넣는다(Cursor 화면에서 `systemMessage` 가 안 보임). 알린 것은 `state.jsonl` 에
`notified` 로 적어 두 번 알리지 않는다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Callable

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
from sha_builtin import sha1  # noqa: E402
import task_card_state as tcs  # noqa: E402
import task_card_words  # noqa: E402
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
NO_RETRY_END = "판정은 큰 일 카드에만 적힙니다"  # `judge_stop.MSG_LIGHT` 의 끝말(시험이 맞춰 본다) — 이 까닭에는 다시 부르라는 꼬리를 붙이지 않는다
RECORDED_RULE = "judge-recorded"  # `judge_stop.RECORDED_RULE` 와 같은 값(시험이 맞춰 본다) — 이 훅이 판정 짐을 지지 않게 따로 둔다
DROPPED_RULE = "judge-dropped"  # `judge._note_dropped` 가 남기는 rule — 뒤 길이면 device 가 judge_stop 이다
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
# 남은 항목 줄에 붙는 "풀어 준 줄" 글 — 줄을 통째로 자르지 않고 까닭마다 따로 줄인다(까닭 하나당 RELEASED_WHY_MAX 자,
# 줄은 RELEASED_SHOWN 개까지, 더 있으면 "외 N줄"). 까닭이 짧은 줄은 그대로 보이고, 줄이 빠져도 몇 줄이 더 있는지 남는다.
# 남은 항목 줄은 매 턴 나가야 하므로 버림 알림 · 차이표 안내를 담고 남은 자리(`room`)에 맞춰 풀어 준 줄을 덜 보인다
# (자리가 모자라면 "외 N줄"이 늘고, 끝내는 몇 줄인지만 남는다).
# 턴 끝 화면(`turn_end.status_text`)에는 전문이 그대로 나간다.
RELEASED_WHY_MAX = 100
RELEASED_SHOWN = 3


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


def _judge_rows(sid: str, seen: set[str]) -> list[dict[str, Any]]:
    """이 창의 SubagentStop 길 줄(버림 `judge-skip` · 다시 보고 적힘 `judge-recorded` · 빼고 적음 `judge-dropped`) 가운데 아직 안 알린 것."""
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    if not path.is_file():
        return []
    return [r for r in ol.read(path)
            if r.get("session") == sid and r.get("device") == "judge_stop"
            and r.get("rule") in ("judge-skip", RECORDED_RULE, DROPPED_RULE) and f"judge-skip:{r['n']}" not in seen]


def _skip_line(sid: str, skips: list[dict[str, Any]]) -> list[Line]:
    """버림 묶음 한 줄 — 가장 늦은 한 건만 글로 내고 모두 몇 건인지(버림만) 센다. 표시는 모두 적는다."""
    if not skips:
        return []
    more = f"(모두 {len(skips)}건이라 가장 최근 것만 보여 드립니다)" if len(skips) > 1 else ""
    reason = str((skips[-1].get("reasons") or [""])[0])
    last = f"카드 {skips[-1].get('card')} — {_keep_tail(reason, SKIP_REASON_MAX)}"
    # 화면에 보이는 한 건(가장 최근 것)이 다시 부르라는 말로 끝나면 같은 말을 또 붙이지 않는다.
    # 숨은 줄의 끝말은 보지 않는다 — 보이지 않는 글 때문에 꼬리를 빼면 다시 부르라는 안내가 사라진다.
    # 가벼운 카드 창의 까닭은 다시 불러도 적히지 않으니 다시 부르라는 꼬리도 붙이지 않는다.
    end = reason.rstrip(". ")
    tail = "" if end.endswith(("주세요", NO_RETRY_END)) else ". 판정이 필요하면 표지 한 줄로 판정 일꾼을 다시 부르세요"
    text = f"판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다{more}: {last}{tail}."
    return [(text, _markers(sid, [f"judge-skip:{r['n']}" for r in skips]))]


def _recorded_line(sid: str, recs: list[dict[str, Any]], stale: list[dict[str, Any]]) -> list[Line]:
    """다시 보고 적힘 한 줄(버림 묶음과 따로) — 가장 늦은 한 건을 보이고, 가려진 낡은 버림 줄의 표시도 함께 적는다."""
    if not recs:
        return []
    who = f"판정 일꾼 {len(recs)}명이 다시 보고했습니다(가장 최근 것만 보여 드립니다)" if len(recs) > 1 \
        else "판정 일꾼이 다시 보고했습니다"
    reason = _keep_tail((recs[-1].get("reasons") or [""])[0], SKIP_REASON_MAX)
    text = f"앞선 보고에 옮겨 적을 것이 없었던 {who}. {reason}"
    return [(text, _markers(sid, [f"judge-skip:{r['n']}" for r in stale + recs]))]


def _dropped_line(sid: str, drops: list[dict[str, Any]]) -> list[Line]:
    """빼고 적음 한 줄 — 판정 가운데 일부(호출에 없던 항목 · 합격을 적지 않은 "셸이 장부를 건드림")를 뺀 까닭과
    합격을 적었어도 열린 채 남은 까닭.

    가장 늦은 한 건을 보이고 모두 몇 건인지 센다. 앞 길(PostToolUse)은 알림 글에 바로 실리므로 뒤 길 줄만 온다.
    """
    if not drops:
        return []
    more = f"(모두 {len(drops)}건이라 가장 최근 것만 보여 드립니다)" if len(drops) > 1 else ""
    reason = _keep_tail(str((drops[-1].get("reasons") or [""])[0]), SKIP_REASON_MAX)
    # 한 줄도 못 적고 빼기만 했으면(`written` 거짓) '적지 않았다'고 한다 — 버림 줄은 따로 남기지 않는다(judge_stop).
    head = "옮겨 적었지만 알려 드릴 것이 있습니다" if drops[-1].get("written", True) else "옮겨 적지 않았습니다"
    text = f"판정 일꾼의 보고를 카드에 {head}{more}: 카드 {drops[-1].get('card')} — {reason}"
    return [(text, _markers(sid, [f"judge-skip:{r['n']}" for r in drops]))]


def judge_skip_lines(sid: str, seen: set[str]) -> list[Line]:
    """[E1] · [F] 9 — 백그라운드 판정 일꾼의 보고를 버린 까닭과 다시 보고가 적힌 결과(아직 안 알린 것)를 한 번.

    Args:
        sid: 창 번호.
        seen: 이미 알린 표시(`notified` 의 `what`)들.

    Returns:
        (글, 표시 적기) 0~3개 — 버림 묶음 한 줄과 다시 보고 적힘 한 줄, 그리고 빼고 적음 한 줄(늘 맨 뒤). 0줄 보고 뒤 같은 카드 · 같은 일꾼의
        다시 보고가 적혔으면(`judge-recorded`) 그 일꾼의 앞선 버림 줄은 낡았으니 글에서 빼고 세지도 않으며,
        표시는 다시 보고 적힘 줄과 함께 적는다.
    """
    new = _judge_rows(sid, seen)
    recs = [r for r in new if r.get("rule") == RECORDED_RULE]
    done = {(r.get("card"), r.get("agent")): r["n"] for r in recs}
    skips = [r for r in new if r.get("rule") == "judge-skip"]
    stale = [r for r in skips if r.get("agent") and done.get((r.get("card"), r.get("agent")), 0) > r["n"]]
    shown = [r for r in skips if r not in stale]
    skip_line, recorded_line = _skip_line(sid, shown), _recorded_line(sid, recs, stale)
    # 일어난 차례(장부 줄 번호 `n`)대로 — 적힌 뒤에 보고가 또 버려졌으면 적힘 줄이 먼저 나온다.
    dropped_line = _dropped_line(sid, [r for r in new if r.get("rule") == DROPPED_RULE])
    if recs and shown and max(r["n"] for r in recs) < max(r["n"] for r in shown):
        return recorded_line + skip_line + dropped_line
    return skip_line + recorded_line + dropped_line


# ---------------------------------------------------------------- 큰 일 카드 창의 줄(2 · 4 · 5 · 6 · 7 · 8)

def big_line(sid: str, card: str, state: dict[str, Any], seen: set[str]) -> list[Line]:
    """[F] 2 — 큰 일 사유가 처음 섰으면 한 번. 알아볼 이름은 사장님께 여쭙지 않는다(G9)."""
    key = f"big:{card}"
    if key in seen:
        return []
    text = (f"큰 일로 잡혔습니다(사유: {turn_end.reason_words(state['reasons'])}). "
            "사장님 말씀은 카드에 저절로 들어가니, 지시인지 아닌지만 갈라 주세요(지시면 `order --pick`). "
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


def released_line(rows: list[dict[str, Any]], room: int | None = None) -> str:
    """풀어 준 줄 글 — 까닭마다 줄이고, 줄이 `RELEASED_SHOWN` 개를 넘으면 앞의 몇 줄만 보이고 "외 N줄"을 붙인다.

    `room` 을 주면 그 글자 수 안에 들 때까지 보이는 줄을 하나씩 줄인다. 한 줄도 못 담으면 몇 줄인지만 남긴다.
    """
    parts = turn_end.released_parts(rows, RELEASED_WHY_MAX)
    if not parts:
        return ""
    for shown in range(min(RELEASED_SHOWN, len(parts)), 0, -1):
        more = f" 외 {len(parts) - shown}줄" if len(parts) > shown else ""
        text = "총괄이 풀어 준 줄: " + " · ".join(parts[:shown]) + more
        if room is None or len(text) <= room:
            return text
    return f"총괄이 풀어 준 줄도 {len(parts)}줄 있습니다."


def remaining_line(state: dict[str, Any], room: int | None = None) -> list[Line]:
    """[E2] 를 이 길로 한 번 더 — 남은 항목이 있거나 풀어 준 줄이 있으면 "답 첫 줄에 적어라".

    `room` 은 이 줄이 쓸 수 있는 글자 수다(앞 문장은 늘 넣고, 풀어 준 줄 글을 남은 자리에 맞춘다).
    """
    n = len(state["remaining"])
    text = f"작업 카드 {state['card']}: 남은 항목 {n}개. 이번 답 첫 줄에 이 수를 적으세요."
    released = released_line(state["released"], None if room is None else room - len(text) - 1)
    if not n and not released:
        return []
    return [(text + (" " + released if released else ""), None)]


def card_lines(sid: str, card: str, payload: dict[str, Any], seen: set[str],
               rows: list[dict[str, Any]], room: int | None = None) -> tuple[list[Line], list[str]]:
    """카드가 붙은 창의 줄들과, 장부 이상 알림(고장 · 건드림 · 깨짐). `room` 은 남은 항목 줄에 줄 자리."""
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
    task_card_words.refresh_order_md(data)
    sort = _safe(lambda: task_card_words.nudge_line(data), sid, "")
    if sort:
        lines.append((sort, None))
        room = None if room is None else room - len(sort) - 1
    lines += remaining_line(state, room)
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
        digest = sha1("|".join(problems).encode("utf-8")).hexdigest()[:8]
        key = f"broken:{card}:{file}:{digest}"
        if key not in seen:
            turn_end.mark(sid, key)
            out.append(f"장부가 깨졌습니다: {file} — {_one_line(problems[0] if problems else '')}")
    return out


# ---------------------------------------------------------------- 모아서 내기

def pack(lines: list[Line], budget: int = BUDGET, first: int = 0) -> list[str]:
    """줄을 담되 1,000자를 넘기면 뺀다(아무것도 못 담았으면 넘쳐도 하나는 담는다). 담은 줄의 표시 적기만 한다.

    표시 적기가 없는 줄(차이표 안내처럼 그 턴에만 오는 줄)부터 담는다 — 표시 적기가 있는 줄은 빠져도 표시가
    안 적혀 다음 턴에 다시 오지만, 표시 없는 줄은 빠지면 다시 오지 않는다. 내는 차례는 원래 차례 그대로다.
    `first` 가 있으면 맨 앞의 그 수만큼의 줄(버림 알림 · 다시 보고 적힘)을 가장 먼저 담는다 — 표시 없는 줄이
    예산을 다 써도 밀려나면 안 된다.
    """
    keep: set[int] = set()
    used = 0
    for i in sorted(range(len(lines)), key=lambda i: (i >= first, lines[i][1] is not None)):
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


def _room(lines: list[Line], first: int) -> int:
    """남은 항목 줄에 줄 자리 — 먼저 담기는 줄(맨 앞 `first` 줄과 표시 없는 줄)을 뺀 예산. 줄바꿈 몫도 센다."""
    return BUDGET - sum(len(text) + 1 for i, (text, after) in enumerate(lines) if i < first or after is None)


def _machine_run(sid: str) -> dict[str, Any] | None:
    """기계 글 — [F] 9 줄(백그라운드 판정을 버림 · 다시 보고 적힘)만 넣는다. 표시는 사장님 글 때와 같이 적는다.

    이 길에는 표시 있는 줄만 오므로 담는 차례를 따로 정하지 않는다(`first` 를 주어도 결과가 같다).
    """
    text = pack(judge_skip_lines(sid, {r.get("what") for r in turn_end.notified_rows(sid)}))
    return _context_out(text) if text else None


def _run(payload: dict[str, Any], sid: str, prompt: str) -> dict[str, Any] | None:
    lines = _safe(lambda: judge_skip_lines(sid, {r.get("what") for r in turn_end.notified_rows(sid)}), sid, [])
    first = len(lines)
    lines += diff_table_lines(prompt)
    lines += _safe(lambda: closed_ask_lines(sid), sid, [])
    room = _room(lines, first)
    alerts = _safe(lambda: failure_alerts(sid, {r.get("what") for r in turn_end.notified_rows(sid)}), sid, [])
    card = edits.current_card(sid)
    if card:
        rows = turn_end.notified_rows(sid)
        seen = {r.get("what") for r in rows}
        more, bad = _safe(lambda: card_lines(sid, card, payload, seen, rows, room), sid, ([], []))
        lines, alerts = lines + more, alerts + bad
    text = pack(lines, first=first)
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
