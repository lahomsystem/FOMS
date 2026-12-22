"""압축 · 새 창 훅 — 압축을 거쳐도, 새 창으로 넘어가도 사장님 원문이 살아남게 한다(설계서 [B], U8).

함수 둘.
- `pre_compact(payload)` — PreCompact. 돌려주는 글이 그대로 stdout 이 되고, 그 글이 요약 지시가 된다.
- `session_start(payload)` — SessionStart(`source` 가 무엇이든). 돌려주는 출력이 `additionalContext` 다.

일하는 창은 "원문이 한 줄 이상 올라간 큰 일 카드가 붙은 창"뿐이다. 가벼운 카드 창과 카드 없는 창은
다시 넣는 글이 없다. 다만 `source=compact` 인 SessionStart 는 모든 창에서 압축 줄(`compact`)을 장부에 적는다
([G] 이 센다). 일꾼(훅 입력에 `agent_id` 가 옴) 안에서 난 압축은 총괄 창의 압축이 아니라서 적지 않는다. 새 창(`startup` · `clear` · `fork`)은 카드가 없는 창이고, 다른 창의 카드를 알리지 않는다.

갈아 끼울 곳 둘(U0b 실측 뒤)
- `ORIGIN_SENTENCE` — ④ 가 "안 따름"으로 나오면 아래 `ORIGIN_SENTENCE_REPORT` 로 한 줄만 바꾼다.
- `PREV_SESSION_KEYS` — ⑫ 에서 앞 창 번호 칸 이름이 드러나면 그 이름만 남긴다.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
import task_card_state as tcs  # noqa: E402
import task_card_words as words  # noqa: E402
from task_card_read_summary import APPROVAL_TEXT  # noqa: E402
from task_card_state_items import build_items  # noqa: E402

from . import edits, turn_end  # noqa: E402

DEVICE = "compact"
BY = "orderkeep.compact"
BUDGET = 9000          # 1만 자를 넘으면 파일로 빠지고 앞 2,000자만 보인다(문서)
FIRST_CAP = 6000       # 맨 처음 원문이 너무 길면 앞 6,000자만
RESERVE = 1500         # 시안 칸 · 남은 항목 수 · 안내 글 몫
TAIL_CAP = 1300
APPROVAL_CAP = 1000
COVER_LINES = 12
UNSORTED_CAP = 3000    # 확인 안 한 말씀 몫
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")

# [B2] 출처 문장. 지금은 설계서 글이다. U0b ④ 에서 모델이 따르지 않으면 아래 한 줄을 바꾼다:
#   ORIGIN_SENTENCE = ORIGIN_SENTENCE_REPORT
ORIGIN_SENTENCE_REPORT = ("지금 `{order_md}` 를 읽고, 지금 하는 일이 거기 적힌 말과 어긋나는 곳을 "
                          "사장님께 보고하라.")
ORIGIN_SENTENCE = tcs.ORIGIN_SENTENCE

# [B3] SessionStart 입력에 앞 창 번호가 오는 칸의 이름(U0b ⑫ 전이라 짐작한 목록). 첫 번째로 값이 있는 칸을 쓴다.
PREV_SESSION_KEYS = ("previous_session_id", "parent_session_id", "forked_from_session_id",
                     "forked_from", "source_session_id", "prev_session_id", "origin_session_id")

INTRO_PRE = "요약에 아래 글을 글자 그대로 넣어라(줄이거나 바꿔 쓰지 마라)."
ATTACH_LINE = ("앞 창의 카드 {card} 에 붙이려면 `python tools/harness/task_card.py attach {card}` "
               "을 부르세요.")
NO_OWN_TEXT = "(직접 쓰신 글은 아직 올리지 않았다)"
ANSWER_HEAD = f"질문 창에서 고르신 답(물음{tcs.ANSWER_ARROW}고른 글):"
MORE_LINE = "나머지 원문 {n}개는 `{order_md}` 에 있다. 지금 읽어라."
FIRST_CHANGED = "사장님 원문(맨 처음 — 이 가운데 나중에 바꾸신 지시가 있다. 바꾸신 지시는 아래 새 글을 따른다):"
CUT_LINE = "(맨 처음 원문이 길어 앞 {n}자만 넣었다. 나머지는 `{order_md}` 에 있다. 지금 읽어라.)"


# ---------------------------------------------------------------- 글 조각

def order_texts(data: Any) -> list[str]:
    """카드의 원문 줄을 올린 차례대로(빈 것은 뺀다)."""
    texts = [str(r.get("part") or r.get("text") or "") for r in data.events if r.get("k") == "order"]
    return [t for t in texts if t.strip()]


def _picked(pick: Any) -> str:
    try:
        return " ".join(str(chk.resolve_pick(str(pick)).get("picked") or "").split())[:80]
    except (ol.LedgerError, OSError):
        return ""


def approval_lines(data: Any) -> list[str]:
    """③ 일부러 다르게 하기로 사장님이 답한 곳(`allow` · `short` · `uncover`) — 고르신 글 그대로."""
    out = []
    for r in data.events:
        if r.get("k") not in ("allow", "short", "uncover"):
            continue
        picked = _picked(r.get("pick"))
        out.append(f"- {APPROVAL_TEXT[r['k']]} #{r.get('item')}" + (f" — 고르신 글 「{picked}」" if picked else ""))
    return out


def cover_lines(data: Any) -> list[str]:
    """⑤ 시안 칸 목록 — 파일과 줄만."""
    rows = [(it["no"], it["row"]) for it in build_items(data) if it["kind"] == "cover"]
    return [f"- 시안 칸 #{n}: {r.get('mockup')} 줄 {r.get('lines')}" for n, r in rows][:COVER_LINES]


def _fit(lines: list[str], cap: int) -> str:
    """줄을 차례로 담되 `cap` 자를 넘기면 뒤를 뺀다."""
    kept, used = [], 0
    for line in lines:
        if used + len(line) + 1 > cap:
            break
        kept.append(line)
        used += len(line) + 1
    return "\n".join(kept)


def build_text(card: str, data: Any, state: dict[str, Any], intro: str = "") -> str:
    """[B] 의 넣는 차례: ① 출처 · 경로 ② 처음 원문(과 나중에 바꾸신 지시) ③ 승인 ④ 나머지 원문(새것부터) ⑤ 시안 칸 ⑥ 남은 항목 수."""
    order_md = (data.card_dir / "ORDER.md").as_posix()
    orders, answers = tcs.split_orders(data)
    head = [ORIGIN_SENTENCE.format(order_md=order_md), f"작업 카드: {card}",
            f"카드 경로: {data.card_dir.as_posix()}"] + ([intro] if intro else []) + [
        "", FIRST_CHANGED if words.first_order_changed(data) else "사장님 원문(맨 처음):"]
    first = orders[0] if orders else next((words.word_text(r) for r in words.unsorted_words(data)), NO_OWN_TEXT)
    if len(first) > BUDGET - len("\n".join(head)) - RESERVE:
        first = first[:FIRST_CAP] + "\n" + CUT_LINE.format(n=FIRST_CAP, order_md=order_md)
    tail = _fit(cover_lines(data), TAIL_CAP - 80)
    tail = (tail + "\n" if tail else "") + f"남은 항목 {len(state['remaining'])}개."
    parts = ["\n".join(head), first]
    left = BUDGET - sum(len(p) + 1 for p in parts) - len(tail) - 1 - 150
    changed = words.changed_block(data, min(words.CHANGED_LIMIT, left - 150), order_md)
    if changed:
        parts.append("\n".join(changed))
        left -= len(parts[-1]) + 1
    approvals = _fit(approval_lines(data), min(APPROVAL_CAP, max(left, 0)))
    if approvals:
        parts.append("일부러 다르게 하기로 한 곳:\n" + approvals)
        left -= len(parts[-1]) + 1
    if answers:
        picks = _fit(tcs._answer_lines(answers, order_md), max(min(tcs.BRIEF_ANSWER_LIMIT + 200, left - 150), 0))
        if picks:
            parts.append(ANSWER_HEAD + "\n" + picks)
            left -= len(parts[-1]) + 1
    fresh = words.unsorted_block(data, min(UNSORTED_CAP, left - 300), order_md)
    if fresh:
        parts.append("\n".join(fresh))
        left -= len(parts[-1]) + 1
    parts += _more_orders(orders[1:], left, order_md)
    parts.append(tail)
    return "\n".join(parts)[:BUDGET]


def _more_orders(rest: list[str], left: int, order_md: str) -> list[str]:
    """④ 나머지 원문을 새것부터 담고, 못 담은 개수를 안내한다."""
    out, shown = [], 0
    for text in reversed(rest):
        if len(text) + 1 > left - 150:
            break
        out.append(text)
        left -= len(text) + 1
        shown += 1
    if shown < len(rest):
        out.append(MORE_LINE.format(n=len(rest) - shown, order_md=order_md))
    return ["\n나머지 원문(새것부터):"] + out if out else []


# ---------------------------------------------------------------- 창 · 카드 찾기

def _sid(payload: dict[str, Any]) -> str:
    sid = str(payload.get("session_id") or "")
    return sid if _ID_RE.fullmatch(sid) else ""


def working_card(payload: dict[str, Any], sid: str) -> tuple[str, Any, dict[str, Any]] | None:
    """원문이나 확인 안 한 말씀이 한 줄 이상 있는 큰 일 카드가 붙은 창이면 (카드, 장부, 상태)."""
    card = edits.current_card(sid)
    if not card:
        return None
    data = tcs.load_card(card, edits.project_root(payload))
    state = tcs.card_state(data)
    if not state["big"] or not (order_texts(data) or words.unsorted_words(data)):
        return None
    words.refresh_order_md(data)
    return card, data, state


def prev_card(payload: dict[str, Any], sid: str) -> str | None:
    """[B3] 입력에 앞 창 번호가 있으면 그 창의 열린 카드 이름. 번호가 없으면 아무것도 짐작하지 않는다."""
    for key in PREV_SESSION_KEYS:
        prev = str(payload.get(key) or "")
        if prev and prev != sid and _ID_RE.fullmatch(prev):
            return edits.current_card(prev)
    return None


def _log_failure(exc: Exception, sid: str) -> None:
    try:
        ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- 훅 둘

def pre_compact(payload: dict[str, Any]) -> str | None:
    """PreCompact — 요약에 글자 그대로 넣을 글(stdout). 일하는 창이 아니거나 `off` 이면 None."""
    sid = _sid(payload)
    if not sid or ol.mode(DEVICE) == "off":
        return None
    try:
        found = working_card(payload, sid)
        return build_text(*found, intro=INTRO_PRE) if found else None
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        _log_failure(exc, sid)
        return None


def _from_worker(payload: dict[str, Any]) -> bool:
    """일꾼(서브에이전트) 안에서 돈 훅이면 True. 훅 입력에 `agent_id` 가 오면 일꾼이다.

    실측(12-13, Claude Code 2.1.345, 일꾼이 압축된 헤드리스 시험): 일꾼의 SessionStart(compact) · PreCompact 입력에는
    `agent_id` · `agent_type` 이 붙고, 총괄 창의 압축에는 둘 다 없다. `session_id` 와 `transcript_path` 는 일꾼도
    총괄 것이라 가르는 데 못 쓴다. `agent_type` 은 `--agent` 로 연 총괄 창에도 오므로 쓰지 않는다.
    """
    return bool(str(payload.get("agent_id") or "").strip())


def _note_compact(sid: str) -> None:
    """모든 창에서 압축 줄을 적는다(가벼운 카드가 나중에 큰 일이 될 수 있다). 일꾼 압축은 부르는 쪽이 거른다."""
    path = turn_end.state_path(sid)
    count = sum(1 for r in ol.read(path) if r.get("k") == "compact") + 1 if path.is_file() else 1
    ol.append(path, "compact", BY, count=count)


def _context(text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def session_start(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SessionStart — 일하는 창에는 원문을 다시 넣고, 새 창에는 앞 창 번호가 올 때만 `attach` 를 권한다."""
    sid = _sid(payload)
    if not sid or ol.mode(DEVICE) == "off":
        return None
    try:
        if payload.get("source") == "compact" and not _from_worker(payload):
            _note_compact(sid)  # 일꾼이 압축된 것은 총괄 창의 압축이 아니므로 세지 않는다(새 창 권고 · §9.2 셈)
        found = working_card(payload, sid)
        if found:
            return _context(build_text(*found))
        if edits.current_card(sid):
            return None  # 가벼운 카드 창 — 다시 넣을 글이 없다
        prev = prev_card(payload, sid)
        return _context(ATTACH_LINE.format(card=prev)) if prev else None
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        _log_failure(exc, sid)
        return None
