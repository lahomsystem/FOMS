"""판정 일꾼이 끝날 때 보고를 카드에 옮겨 적는 훅(설계서 [E1], 12-12 7판 고침: 이 창은 일꾼이 늘 백그라운드).

도는 때: SubagentStop. 백그라운드로 부른 판정 일꾼은 PostToolUse 에 `async_launched` 만 와서
그 길로는 보고를 못 읽는다. 일꾼이 끝날 때 오는 이 입력의 `last_assistant_message` 를 읽는다.

차례
1. 짝 찾기가 먼저다 — `agent-<agent_id>.meta.json` 의 `toolUseId` 로 이 창의 `judge_call` 줄을 찾는다.
   입력의 `agent_type` 이 mockup-judge 면 meta.json 이 아직 없거나 반쯤 쓰였을 수 있어 0.2초 간격으로
   3번까지 다시 읽는다. 그래도 짝이 없으면, 판정 일꾼이고 이 창에 열린 카드가 있을 때만 까닭을 남긴다.
   판정 일꾼이 아닌 Stop(압축 요약기 같은 남의 Stop)은 조용히 넘긴다. 짝을 찾다 창 장부를 못 읽으면
   (깨짐 · 잠금 3초 넘김 · 읽기 실패) 판정 일꾼일 때만 까닭을 남긴다. 가벼운 카드 창은 `judge_call` 을
   적지 않으므로(큰 일 카드에만 판정을 적는다) 그 까닭을 따로 알린다.
2. 앞에서 부른 일꾼(meta.json `requestShape` 가 background 가 아님)은 마지막 말이 있든 없든 None 을 내고
   PostToolUse 에 맡긴다 — 그 길이 `tool_response` 로 적는다(auto 방식에서는 이 입력에 마지막 말이 없다).
3. `judge.take_report` — 결과와 상관없이 먼저 `judge_seen` 을 남긴다. 같은 일꾼의 두 번째 이후 Stop
   (SendMessage 로 다시 깨운 경우)과 덧말(`judge_sent`)을 받은 일꾼의 보고는 버린다 — 첫 보고가 버려진 뒤
   총괄이 일꾼을 고쳐 다시 보고하게 하는 길을 막는다.
4. 일꾼 종류는 meta.json 의 `agentType` 과 입력의 `agent_type` 이 둘 다 mockup-judge 여야 하고,
   `judge_call.tagged` 가 참이어야 한다. 보고 글이 비면 까닭을 남긴다(auto 방식 백그라운드는 이 입력에
   마지막 말이 오지 않아 끝내 못 적는다).
5. 카드는 Stop 때 열린 카드가 아니라 `judge_call.card` 다. 그 카드가 아직 열려 있어야 한다.
6. 나머지(판정하는 동안 고친 것 막기 · judge-json 읽기 · 항목 범위 · 목표 반례 · 적기)는
   `judge.record` 를 PostToolUse 길과 함께 탄다.

출력은 화면 알림 `systemMessage` 하나뿐이다. `hookSpecificOutput` · `decision` 은 절대 내지 않는다
(`decision: "block"` 이면 일꾼이 멈추지 않는다). 그래서 버린 까닭은 `gate_log.jsonl` 에 `device: judge_stop`
으로 남기고, 다음 사장님 글이나 기계 글 때 `nudge.judge_skip_lines` 가 총괄에게 한 번 알린다.
"""

from __future__ import annotations

import time
from typing import Any

from . import judge
from .judge import Skip

DEVICE = judge.DEVICE
VIA = "judge_stop"  # 버림 줄의 device 칸 — nudge 가 이 값으로 골라 총괄에게 알린다
META_RETRIES = 3
META_GAP = 0.2
MSG_NO_PAIR = "짝(meta.json)을 못 찾았습니다. 일꾼 기록이 아직 쓰이지 않았거나 깨졌습니다"
MSG_NO_CALL = "이 호출의 judge_call 줄이 없습니다(표지 한 줄로 부르지 않았거나 짝이 안 맞음)"
MSG_LIGHT = "이 창의 카드는 큰 일 카드가 아니라서 판정을 적지 않습니다. 판정은 큰 일 카드에만 적힙니다"
MSG_NO_LEDGER = "창 장부를 읽지 못해 짝을 맞추지 못했습니다({err})"
UNKNOWN_CARD = "(알 수 없음)"
_sleep = time.sleep  # 시험이 갈아 끼운다


def _waiting(sid: str) -> bool:
    """이 창에 열린 카드가 있고, 아직 보고를 맡지 않은(`judge_seen` 없는) `judge_call` 이 있나.

    둘 중 하나라도 없으면 meta.json 을 다시 읽어도 짝이 맞을 수 없다 — 그런 Stop 을 0.6초 붙들지 않는다.
    창 장부를 못 읽으면 False(뒤의 `take_report` 가 까닭을 남긴다).
    """
    path = judge._state_path(sid)
    try:
        if not judge._window_card(sid) or not path.is_file():
            return False
        rows = judge.ol.read(path)
    except judge.LEDGER_ERRORS:
        return False
    seen = {r.get("tool_use_id") for r in rows if r.get("k") == "judge_seen"}
    return any(r.get("k") == "judge_call" and r.get("tool_use_id") not in seen for r in rows)


def _meta(payload: dict[str, Any], sid: str, agent: str) -> dict[str, Any] | None:
    """meta.json 내용. 판정 일꾼의 Stop 이면 없거나 반쯤 쓰였을 때 0.2초 간격으로 3번까지 다시 읽는다.

    기다리는 판정 호출이 없으면(`_waiting`) 다시 읽지 않는다.
    """
    meta = judge.meta_of(payload, agent)
    if payload.get("agent_type") != judge.JUDGE_TYPE or not _waiting(sid):
        return meta
    for _ in range(META_RETRIES):
        if meta and meta.get("toolUseId"):
            break
        _sleep(META_GAP)
        meta = judge.meta_of(payload, agent)
    return meta


def _call_of(sid: str, meta: dict[str, Any] | None) -> dict[str, Any] | None:
    """meta.json 의 `toolUseId` 로 찾은 이 창의 `judge_call` 줄. 없거나 카드 이름이 이상하면 None."""
    if not meta or not meta.get("toolUseId"):
        return None
    call = judge._judge_call(sid, meta.get("toolUseId"))
    if call is None or not judge._ID_RE.fullmatch(str(call.get("card") or "")):
        return None
    return call


def _check(payload: dict[str, Any], meta: dict[str, Any], call: dict[str, Any]) -> str:
    """일꾼 종류 · 표지 · 보고 글을 따지고 보고 글을 낸다. 어긋나면 `Skip`."""
    kinds = (meta.get("agentType"), payload.get("agent_type"))
    if kinds != (judge.JUDGE_TYPE, judge.JUDGE_TYPE):
        raise Skip(f"일꾼 종류가 {judge.JUDGE_TYPE} 가 아닙니다(meta.json {kinds[0]} · 입력 {kinds[1]})")
    if not call.get("tagged"):
        raise Skip("지시문이 표지 한 줄이 아니었습니다(tagged 가 거짓)")
    text = payload.get("last_assistant_message")
    if not isinstance(text, str) or not text.strip():
        raise Skip("일꾼의 마지막 말이 비어 있습니다(auto 방식 백그라운드는 보고 글이 오지 않습니다)")
    return text


def _note(message: str) -> dict[str, Any]:
    return {"systemMessage": message}


def _skip(sid: str, card: str, why: str | Skip) -> dict[str, Any]:
    return _note(judge.log_skip(sid, card, str(why), via=VIA, tail=not isinstance(why, judge.TreeSkip)))


def _is_light(payload: dict[str, Any], card: str) -> bool:
    """카드가 큰 일 카드가 아닌가. 못 가리면 False(원래 까닭을 남긴다)."""
    from . import edits
    import task_card_state as tcs  # 드문 길에서만 — 모든 Stop 이 이 짐을 지지 않게
    try:
        return not tcs.is_big(card, edits.project_root(payload))
    except Exception:  # noqa: BLE001 — 카드를 못 읽으면 원래 까닭으로 넘어간다
        return False


def _unpaired(payload: dict[str, Any], sid: str, meta: dict[str, Any] | None) -> dict[str, Any] | None:
    """짝이 없는 Stop. 판정 일꾼이고 열린 카드가 있을 때만 까닭을 남긴다(판정 중 셈이 남지 않게).

    meta.json 은 있는데 앞에서 부른 일꾼이면 넘긴다 — PostToolUse 가 같은 까닭을 남긴다.
    """
    if payload.get("agent_type") != judge.JUDGE_TYPE:
        return None
    card = judge._window_card(sid)
    if not card:
        return None
    if not meta or not meta.get("toolUseId"):
        return _skip(sid, card, MSG_NO_PAIR)
    if meta.get("requestShape") != "background":
        return None
    return _skip(sid, card, MSG_LIGHT if _is_light(payload, card) else MSG_NO_CALL)


def _pair(payload: dict[str, Any], sid: str, agent: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """meta.json 과 짝 `judge_call` 줄. 창 장부를 못 읽으면 `Skip`(까닭은 부르는 쪽이 남긴다)."""
    try:
        meta = _meta(payload, sid, agent)
        return meta, _call_of(sid, meta)
    except judge.LEDGER_ERRORS as exc:
        raise Skip(MSG_NO_LEDGER.format(err=f"{type(exc).__name__}: {exc}")) from None


def _pair_failed(payload: dict[str, Any], sid: str, why: str) -> dict[str, Any] | None:
    """짝 찾기에서 장부를 못 읽음 — 판정 일꾼이면 까닭을 남기고, 남의 Stop 이면 조용히 넘긴다."""
    if payload.get("agent_type") != judge.JUDGE_TYPE:
        return None
    try:
        card = judge._window_card(sid) or UNKNOWN_CARD
    except judge.LEDGER_ERRORS:
        card = UNKNOWN_CARD
    return _skip(sid, card, why)


def _run(payload: dict[str, Any], sid: str, agent: str) -> dict[str, Any] | None:
    try:
        meta, call = _pair(payload, sid, agent)
    except Skip as skip:
        return _pair_failed(payload, sid, str(skip))
    if meta is None or call is None:
        return _unpaired(payload, sid, meta)
    if meta.get("requestShape") != "background":
        return None  # 앞에서 부른 일꾼 — 마지막 말이 있든 없든 PostToolUse 가 맡는다
    card = str(call["card"])
    try:
        judge.take_report(sid, call.get("tool_use_id"), agent)
        plan = judge.record(card, agent, _check(payload, meta, call), call, sid)
    except Skip as skip:
        return _skip(sid, card, skip)
    if not plan:  # 화면 글만으로는 총괄이 모른다 — 버림 줄과 같은 길로 다음 글 때 알린다(nudge)
        _log_nothing(sid, card)
    return _note(judge.done_text(card, plan))


def _log_nothing(sid: str, card: str) -> None:
    """적을 줄이 0개인 보고의 버림 줄. 못 적어도 고장 줄만 남긴다 — 화면 글(`done_text`)은 그대로 나가야 한다."""
    try:
        judge.log_skip(sid, card, judge.MSG_NOTHING, via=VIA)
    except Exception as exc:  # noqa: BLE001 — 버림 줄을 못 써도 판정은 이미 적혔다
        try:
            judge.ol.log_error(DEVICE, f"0줄 보고의 버림 줄을 못 씀: {type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001 — 고장 줄조차 못 써도 화면 글은 낸다
            pass


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SubagentStop 입력 하나를 받아 판정 일꾼 보고를 카드에 옮겨 적는다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `agent_id` · `agent_type` · `agent_transcript_path` ·
            `transcript_path` · `last_assistant_message` …).

    Returns:
        `systemMessage` 하나만 담은 출력. 짝이 없는 남의 Stop · 앞에서 부른 일꾼이거나 `off` 이면 None.
    """
    sid = str(payload.get("session_id") or "")
    agent = str(payload.get("agent_id") or "")
    if not judge._ID_RE.fullmatch(sid) or not judge._ID_RE.fullmatch(agent):
        return None
    if judge.ol.mode(DEVICE) == "off":
        return None
    return _run(payload, sid, agent)
