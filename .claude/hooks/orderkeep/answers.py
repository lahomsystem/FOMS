"""질문 창 답 붙잡기 훅 — 물음과 사장님이 고른 글자를 같은 장부에 적는다(설계서 [A2], U6).

도는 때: PreToolUse · PostToolUse 의 `AskUserQuestion`. 적는 일은 모든 창에서 한다.

- PreToolUse: 물음을 종류 `ask`(`tool_use_id` · `qs` = [{q, options}] · `tag`)로 적는다.
- PostToolUse: 고른 글자 그대로를 종류 `answer`(`tool_use_id` · `q` · `picked`)로 적는다.
  실측(U0b ②, Cursor): `tool_response` 는 `{"questions": [...], "answers": {"질문 글": "고른 이름"}}` 이다.
  Cursor 질문 창에는 건너뛰기 단추가 없고, 창을 닫으면 PostToolUse 도 PostToolUseFailure 도 돌지 않는다.
  그래서 승인은 `answers` 가 있는 기록만 센다. `answers` 가 비었거나 값이 빈 글이면(터미널판 대비)
  `answer` 대신 `no-answer` 로 적고 "이 물음에 기대지 말라"고 알린다.
- 표지(`[카드 <이름> #3 #5]` · `닫기` · `올리기`)가 든 질문 창만 살핀다. 카드 이름이 이 창의 카드가 아니거나,
  번호가 그 카드에 없거나, 선택지 이름에 "그대로"가 든 것이 없으면 enforce 에서 돌려보내고 log 에서는
  `gate_log.jsonl` 에 `would: deny` 로 적는다. 표지 없는 평범한 창(다음 진행 묻기)은 적기만 하고 지나간다.
"""

from __future__ import annotations

import json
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

from . import edits, prompt  # noqa: E402

DEVICE = "answers"
BY = "orderkeep.answers"
TOOL_NAME = "AskUserQuestion"
KEEP_WORD = "그대로"
NO_ANSWER_NOTE = "답이 없었습니다. 이 물음에 기댄 일은 하지 말고 다시 여쭈세요."


# ---------------------------------------------------------------- 입력 읽기

def _as_dict(value: Any) -> dict[str, Any]:
    """`tool_response` 가 글로 오면 JSON 으로 풀어 본다."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _labels(options: Any) -> list[str]:
    out = []
    for opt in options if isinstance(options, list) else []:
        label = opt.get("label") if isinstance(opt, dict) else opt
        if isinstance(label, str):
            out.append(label)
    return out


def questions_of(raw: Any) -> list[dict[str, Any]]:
    """`questions` 목록을 장부 모양 [{q, options}] 로. 물음 글이 없는 것은 뺀다."""
    out = []
    for q in raw if isinstance(raw, list) else []:
        text = q.get("question") if isinstance(q, dict) else None
        if isinstance(text, str) and text:
            out.append({"q": text, "options": _labels(q.get("options"))})
    return out


def tags_in(qs: list[dict[str, Any]]) -> list[tuple[str, str, set[int]]]:
    """물음 글들에 든 표지를 모두 (카드 이름, 닫기/올리기/'', 항목 번호들) 로."""
    return chk.find_tags("\n".join(q["q"] for q in qs))


def tag_text(tags: list[tuple[str, str, set[int]]]) -> str:
    """장부 `tag` 칸에 적을 표지 글(`task_card.py ask-tag` 가 만드는 꼴 그대로)."""
    return " ".join(tcs.ask_tag(card, sorted(items), action) for card, action, items in tags)


# ---------------------------------------------------------------- 표지 점검

def _card_numbers(card: str) -> set[int] | None:
    try:
        return {it["no"] for it in tcs.card_state(card)["items"]}
    except (ol.LedgerError, OSError, KeyError):
        return None  # 카드를 못 읽으면 번호는 따지지 않는다(막는 쪽으로 틀리지 않는다)


def problems(sid: str, qs: list[dict[str, Any]],
             tags: list[tuple[str, str, set[int]]]) -> list[str]:
    """표지가 든 물음의 흠. 비었으면 지나가도 된다."""
    window = edits.current_card(sid)
    out: list[str] = []
    for card, _action, items in tags:
        if card != window:
            now = window or "없음"
            out.append(f"표지의 카드 이름({card})이 이 창의 카드({now})와 다릅니다. "
                       "`task_card.py ask-tag` 가 만든 표지를 그대로 넣으세요")
            continue
        known = _card_numbers(card)
        missing = sorted(items - known) if known is not None else []
        if missing:
            out.append("표지의 " + " ".join(f"#{n}" for n in missing)
                       + f" 은 카드 {card} 에 없는 항목입니다")
    labels = [label for q in qs for label in q["options"]]
    if not any(KEEP_WORD in label for label in labels):
        out.append("선택지에 '그대로'가 든 것이 없습니다. 시안 그대로 · 원문 그대로 · "
                   "닫지 않고 그대로 마저 하기 같은 선택지를 하나 넣어 다시 여쭈세요")
    return out


def _log(sid: str, rule: str, **fields: Any) -> None:
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", BY, device=DEVICE,
              rule=rule, session=sid, **fields)


def _would_mark(sid: str, rule: str, card: str | None) -> Path:
    return edits.session_dir(sid) / "would" / f"{DEVICE}-{rule}-{card or 'none'}"


def _first_would(sid: str, rule: str, card: str | None) -> bool:
    """log 에서 같은 창 · 같은 규칙 · 같은 카드에 `would` 를 아직 안 적었으면 참(§3.1-4).
    표시는 줄을 적은 뒤에 `_mark_would` 로 만든다."""
    return not _would_mark(sid, rule, card).exists()


def _mark_would(sid: str, rule: str, card: str | None) -> None:
    mark = _would_mark(sid, rule, card)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("", encoding="utf-8")


def _deny(reasons: list[str]) -> dict[str, Any]:
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "승인을 여쭙는 질문 창이 맞지 않습니다 — " + " · ".join(reasons)}}


# ---------------------------------------------------------------- 앞 · 뒤

def ask_pre(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    """물음을 `ask` 줄로 적는다. 표지가 틀렸으면 enforce 에서 돌려보낸다(그때는 적지 않는다)."""
    qs = questions_of(_as_dict(payload.get("tool_input")).get("questions"))
    tags = tags_in(qs)
    bad = problems(sid, qs, tags) if tags else []
    if bad:
        deny = ol.mode(DEVICE) == "enforce"
        card = edits.current_card(sid)
        try:  # 줄을 못 적어도 막음 응답은 돌려준다(적기 고장은 hook_errors 에만 남긴다)
            if deny:
                _log(sid, "ask-tag", card=card, did="deny", reasons=bad)
            elif _first_would(sid, "ask-tag", card):
                _log(sid, "ask-tag", card=card, would="deny", did="allow", reasons=bad)
                _mark_would(sid, "ask-tag", card)
        except Exception as exc:  # noqa: BLE001 — 기록 실패가 막음을 삼키지 않게
            try:  # 오류 장부마저 못 적어도 막음 응답은 돌려준다
                ol.log_error(DEVICE, f"gate_log 적기 실패: {type(exc).__name__}: {exc}"[:300], sid)
            except Exception:  # noqa: BLE001
                pass
        if deny:
            return _deny(bad)
    ol.append(prompt.owner_file(sid), "ask", BY, tool_use_id=payload.get("tool_use_id"),
              qs=qs, tag=tag_text(tags))
    return None


SKIPPED = frozenset({"[No preference]", "No preference"})


def _picked(value: Any) -> str:
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    text = value.strip() if isinstance(value, str) else ""
    return "" if text in SKIPPED else text  # 설계서 [A2]: 건너뛴 답은 no-answer


def answer_post(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    """고른 글자를 물음마다 `answer` 로, 답이 비었으면 `no-answer` 로 적는다."""
    resp = _as_dict(payload.get("tool_response"))
    answers = resp.get("answers") if isinstance(resp.get("answers"), dict) else {}
    asked = questions_of(resp.get("questions")) or questions_of(
        _as_dict(payload.get("tool_input")).get("questions"))
    texts = [q["q"] for q in asked] or list(answers) or [""]
    tid, path, empty = payload.get("tool_use_id"), prompt.owner_file(sid), False
    for q in texts:
        picked = _picked(answers.get(q))
        if picked:
            ol.append(path, "answer", BY, tool_use_id=tid, q=q, picked=picked)
        else:
            ol.append(path, "no-answer", BY, tool_use_id=tid, q=q)
            empty = True
    if not empty:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": NO_ANSWER_NOTE}}


def open_asks(sid: str) -> list[dict[str, Any]]:
    """`ask` 만 있고 같은 `tool_use_id` 의 `answer` · `no-answer` · `closed` 가 없는 물음 줄(닫힌 질문 창 후보)."""
    path = prompt.owner_file(sid)
    rows = ol.read(path) if path.is_file() else []
    done = {r.get("tool_use_id") for r in rows if r.get("k") in ("answer", "no-answer", "closed")}
    return [r for r in rows if r.get("k") == "ask" and r.get("tool_use_id") not in done]


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """`AskUserQuestion` 의 앞 · 뒤 훅 입력 하나를 받아 장부에 적는다.

    Args:
        payload: 훅 입력 그대로(`hook_event_name` · `tool_name` · `tool_input` · `tool_response` …).

    Returns:
        앞 훅이 enforce 에서 돌려보낼 때의 `permissionDecision: deny` 출력, 뒤 훅이 빈 답을 만났을 때의
        `additionalContext` 출력. 그 밖에는 None(적기만 한다).
    """
    sid = str(payload.get("session_id") or "")
    if payload.get("tool_name") != TOOL_NAME or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        return None
    try:
        if ol.mode(DEVICE) == "off":
            return None
        if payload.get("hook_event_name") == "PreToolUse":
            return ask_pre(payload, sid)
        if payload.get("hook_event_name") == "PostToolUse":
            return answer_post(payload, sid)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
    return None
