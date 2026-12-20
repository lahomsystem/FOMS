"""판정 일꾼이 끝날 때 보고를 카드에 옮겨 적는 훅(설계서 [E1], 12-12 7판 고침: 이 창은 일꾼이 늘 백그라운드).

도는 때: SubagentStop. 백그라운드로 부른 판정 일꾼은 PostToolUse 에 `async_launched` 만 와서
그 길로는 보고를 못 읽는다. 일꾼이 끝날 때 오는 이 입력의 `last_assistant_message` 를 읽는다.

차례
1. 짝 찾기가 먼저다 — `agent-<agent_id>.meta.json` 의 `toolUseId` 로 이 창의 `judge_call` 줄을 찾는다.
   입력의 `agent_type` 이 mockup-judge 면 meta.json 이 아직 없거나 반쯤 쓰였을 수 있어 0.2초 간격으로
   3번까지 다시 읽는다. 그래도 짝이 없으면, 판정 일꾼이고 이 창에 열린 카드가 있을 때만 까닭을 남긴다.
   판정 일꾼이 아닌 Stop(압축 요약기 같은 남의 Stop)은 조용히 넘긴다. 짝을 찾다 창 장부를 못 읽으면
   (깨짐 · 잠금 3초 넘김 · 읽기 실패) 판정 일꾼일 때만 까닭을 남긴다. 가벼운 카드 창은 `judge_call` 을
   적지 않으므로(큰 일 카드에만 판정을 적는다) 그 까닭을 따로 알린다. 부를 때 가벼웠다가(`judge_light` 줄)
   그 사이 카드가 큰 일이 됐으면(`MSG_TURNED_BIG`), 부른 뒤 창의 카드가 바뀌었으면(`MSG_CARD_CHANGED`) 다시
   부르라는 까닭으로 버린다.
2. 앞에서 부른 일꾼(meta.json `requestShape` 가 background 가 아님)은 마지막 말이 있든 없든 None 을 내고
   PostToolUse 에 맡긴다 — 그 길이 `tool_response` 로 적는다(auto 방식에서는 이 입력에 마지막 말이 없다).
3. `judge.take_report` — 결과와 상관없이 먼저 `judge_seen` 을 남긴다. 같은 일꾼의 두 번째 이후 Stop
   (SendMessage 로 다시 깨운 경우)과 덧말(`judge_sent`)을 받은 일꾼의 보고는 버린다. 한 가지 예외가 있다:
   앞선 보고가 판정 줄 0개로 끝나 `verdicts/<일꾼>.empty` 표시가 남아 있으면 다시 받고, 판정 줄이 1개 이상
   적히면 그 표시를 지운다(덧말을 받은 일꾼은 표시가 있어도 버린다).
4. 일꾼 종류는 meta.json 의 `agentType` 과 입력의 `agent_type` 이 둘 다 mockup-judge 여야 하고,
   `judge_call.tagged` 가 참이어야 한다. 보고 글이 비면 까닭을 남긴다(백그라운드로 부르면 이 입력에 마지막
   말이 오지 않을 때가 있어 보고 글이 비므로 적히지 않는다. 이번에는 끝날 때까지 기다리는 방식으로 다시
   부르게 한다). 버림 줄에는 일꾼 번호(`agent`)도 남긴다 — 같은 일꾼의 다시 보고가 적히면 낡은 버림이 가려진다.
5. 카드는 Stop 때 열린 카드가 아니라 `judge_call.card` 다. 그 카드가 아직 열려 있어야 한다.
   0줄 보고 뒤 같은 일꾼의 다시 보고가 적히면 `rule=judge-recorded` 줄을 남긴다 — `nudge` 가 같은 일꾼의
   낡은 "옮겨 적지 않았습니다" 알림을 가리고 실제로 적은 결과를 알린다.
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
RECORDED_RULE = "judge-recorded"  # 0줄 보고 뒤 같은 일꾼의 다시 보고가 적힌 줄 — nudge 가 낡은 "적지 않았습니다" 알림을 이 글로 바꾼다
META_RETRIES = 3
META_GAP = 0.2
MSG_NO_PAIR = "이 일꾼의 기록을 찾지 못했습니다. 아직 쓰이는 중이거나 깨졌을 수 있으니 판정 일꾼을 다시 불러 주세요"
MSG_NO_CALL = judge.MSG_NO_CALL
# 앞말("판정 보고를 카드 X 에 옮겨 적지 않았습니다 — " 와 총괄에게 가는 "판정 일꾼의 보고를 카드에 옮겨 적지 않았습니다: 카드 X — ")
# 뒤에 붙는다. 앞말에 나오는 "판정 일꾼의 보고" · "옮겨 적지" 를 또 쓰지 않는다.
MSG_BLANK = ("보고 글이 비어 있었습니다. 백그라운드로 불러 보고가 오지 않았을 수 있으니, "
             "이번에는 끝날 때까지 기다리는 방식으로 표지 한 줄만 써서 다시 불러 주세요")
# 버림 줄 · 다시 보고 적힘 줄을 못 썼을 때 고장 줄 글 — 어느 줄을 못 썼는지 가른다.
ERR_NOTHING = "판정 줄이 없다는 기록을 남기지 못했습니다"
ERR_RECORDED = "다시 보고를 옮겨 적었다는 기록을 남기지 못했습니다"
MSG_LIGHT = judge.MSG_LIGHT
MSG_TURNED_BIG = judge.MSG_TURNED_BIG
MSG_CARD_CHANGED = judge.MSG_CARD_CHANGED
MSG_NO_LEDGER = "창 기록을 읽지 못해 이 보고가 어느 판정 호출의 것인지 맞추지 못했습니다({err})"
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
        raise Skip(f"일꾼 종류가 {judge.JUDGE_TYPE} 가 아닙니다(일꾼 기록 {kinds[0]} · 입력 {kinds[1]})")
    if not call.get("tagged"):
        raise Skip(judge.MSG_UNTAGGED)
    text = payload.get("last_assistant_message")
    if not isinstance(text, str) or not text.strip():
        raise Skip(MSG_BLANK)
    return text


def _note(message: str) -> dict[str, Any]:
    return {"systemMessage": message}


def _skip(sid: str, card: str, why: str | Skip, agent: str = "") -> dict[str, Any]:
    """버림 줄을 남기고 화면 글을 낸다. `agent` 는 줄에 함께 남겨 같은 일꾼의 다시 보고가 적히면 가려지게 한다."""
    tail = not isinstance(why, judge.TreeSkip) and str(why) != MSG_LIGHT  # 가벼운 카드는 다시 불러도 안 적힌다
    return _note(judge.log_skip(sid, card, str(why), via=VIA, tail=tail, agent=agent))


_light_kind = judge.light_kind  # 앞 길(`judge._check_call`)과 같은 판단(`judge_light.py`) — 시험이 갈아 끼운다


def _unpaired(payload: dict[str, Any], sid: str, meta: dict[str, Any] | None,
              agent: str = "") -> dict[str, Any] | None:
    """짝이 없는 Stop. 판정 일꾼이고 열린 카드가 있을 때만 까닭을 남긴다(판정 중 셈이 남지 않게).

    meta.json 은 있는데 앞에서 부른 일꾼이면 넘긴다 — PostToolUse 가 같은 까닭을 남긴다.
    """
    if payload.get("agent_type") != judge.JUDGE_TYPE:
        return None
    card = judge._window_card(sid)
    if not card:
        return None
    if not meta or not meta.get("toolUseId"):
        return _skip(sid, card, MSG_NO_PAIR, agent)
    if meta.get("requestShape") != "background":
        return None
    kind = _light_kind(payload, card, meta.get("toolUseId"))
    return _skip(sid, card, MSG_LIGHT if kind == judge.LIGHT else MSG_TURNED_BIG if kind == judge.TURNED_BIG
                 else MSG_CARD_CHANGED if kind == judge.CARD_CHANGED else MSG_NO_CALL, agent)


def _pair(payload: dict[str, Any], sid: str, agent: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """meta.json 과 짝 `judge_call` 줄. 창 장부를 못 읽으면 `Skip`(까닭은 부르는 쪽이 남긴다)."""
    try:
        meta = _meta(payload, sid, agent)
        return meta, _call_of(sid, meta)
    except judge.LEDGER_ERRORS as exc:
        raise Skip(MSG_NO_LEDGER.format(err=f"{type(exc).__name__}: {exc}")) from None


def _pair_failed(payload: dict[str, Any], sid: str, why: str, agent: str = "") -> dict[str, Any] | None:
    """짝 찾기에서 장부를 못 읽음 — 판정 일꾼이면 까닭을 남기고, 남의 Stop 이면 조용히 넘긴다."""
    if payload.get("agent_type") != judge.JUDGE_TYPE:
        return None
    try:
        card = judge._window_card(sid) or UNKNOWN_CARD
    except judge.LEDGER_ERRORS:
        card = UNKNOWN_CARD
    return _skip(sid, card, why, agent)


def _run(payload: dict[str, Any], sid: str, agent: str) -> dict[str, Any] | None:
    try:
        meta, call = _pair(payload, sid, agent)
    except Skip as skip:
        return _pair_failed(payload, sid, str(skip), agent)
    if meta is None or call is None:
        return _unpaired(payload, sid, meta, agent)
    if meta.get("requestShape") != "background":
        return None  # 앞에서 부른 일꾼 — 마지막 말이 있든 없든 PostToolUse 가 맡는다
    card = str(call["card"])
    try:
        judge.take_report(sid, call.get("tool_use_id"), agent, card)
        had_empty = judge._empty_marker(card, agent).exists()  # 앞선 보고가 0줄이었나 — 적은 뒤에는 표시가 지워진다
        dropped: list[int] = []  # 이 호출에 없던 항목이라 빼고 적은 번호(judge.record 가 gate_log 에 남긴다)
        plan = judge.record(card, agent, _check(payload, meta, call), call, sid, dropped, via=VIA)  # 뺀 줄은 nudge 가 다음 턴에 알린다
    except Skip as skip:
        return _skip(sid, card, skip, agent)
    if not plan and not dropped:  # 뺀 줄만 있으면 judge-dropped 한 줄로 알린다. 화면 글만으로는 총괄이 모른다 — 버림 줄과 같은 길로 다음 글 때 알린다(nudge)
        _log_nothing(sid, card, agent)
    elif had_empty and plan:  # 앞서 남긴 "적지 않았습니다" 알림이 낡았다 — 실제로 적은 결과로 바꿔 알린다(nudge). 빼기만 했으면 judge-dropped 한 줄로 충분하다
        _log_nothing(sid, card, agent, recorded=judge.done_text(card, plan, dropped))
    return _note(judge.done_text(card, plan, dropped))


def _log_nothing(sid: str, card: str, agent: str = "", recorded: str = "") -> None:
    """적을 줄이 0개인 보고의 버림 줄(`recorded` 가 있으면 0줄 뒤 다시 보고가 적힌 결과 줄).

    못 적어도 고장 줄만 남긴다 — 화면 글(`done_text`)은 그대로 나가야 한다. 고장 글은 어느 줄을 못 썼는지 가른다.
    """
    try:
        if recorded:
            judge.ol.append(judge.ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=VIA,
                            rule=RECORDED_RULE, session=sid, card=card, agent=agent, reasons=[recorded])
        else:
            judge.log_skip(sid, card, judge.MSG_NOTHING, via=VIA, agent=agent)
    except Exception as exc:  # noqa: BLE001 — 버림 줄을 못 써도 판정은 이미 적혔다
        try:
            what = ERR_RECORDED if recorded else ERR_NOTHING
            judge.ol.log_error(DEVICE, f"{what}: {type(exc).__name__}: {exc}"[:300], sid)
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
