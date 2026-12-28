"""사장님 말씀을 장부에 적고, 대화가 압축된 뒤와 고치는 일꾼이 시작할 때 다시 넣는다.

훅이 부르는 것
- `record_prompt(payload) -> None` · `UserPromptSubmit`: 치신 글을 적는다.
- `record_answer(payload) -> str` · `PostToolUse`(AskUserQuestion): 고르신 답을 적는다. 답이 없었으면 다시 여쭈라는 글을 낸다.
- `inject(payload) -> str` · `SessionStart`(compact) · `SubagentStart`: 넣을 글. 넣을 것이 없으면 빈 글.

`judge_run` 과 `merge_note` 가 함께 쓰는 것: `load` · `said_since` · `last_promoted` · `render` · `pasted_note` · `append`.
말씀은 고르지도 고쳐 쓰지도 않는다. 기계가 넣은 글만 거르고, 한도를 넘을 때만 정해진 차례로 줄인다(`render`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, NamedTuple

import keep
from keep import clean, ol

BY = "keep.words"
SAID = ("prompt", "answer")
BUDGET = 9_000   # 훅이 넣는 글의 한도. Claude Code 는 10,000자에서 자른다.
PER = 1_000      # 넘칠 때 말씀 하나에 남기는 글자 수
ASK_TAIL = 60    # 넘칠 때 물음에서 남기는 끝 글자 수. 정작 여쭌 말은 물음 끝에 있다.
OLD_HEAD = 80    # 그래도 넘칠 때 오래된 말씀에서 남기는 앞 글자 수
FRESH = 5        # 가장 새 말씀 다섯은 `OLD_HEAD` 로 줄이지 않는다

ANSWER_NOTE = "- '답'의 물음은 총괄이 쓴 글이고, 사장님 말씀은 화살표 뒤입니다."
MAIN_HEAD = f"""[사장님 말씀] 이 창에서 사장님이 하신 말씀과 질문 창에서 고르신 답을 온 차례대로 글자 그대로 옮겼습니다. 요약보다 이 글이 먼저입니다.
- 나중 말씀이 앞 말씀을 바꿨으면 나중 것을 따르십시오.
- 이미 끝낸 일도 섞여 있습니다. 요약과 깃 기록으로 끝났는지 확인하고, 끝난 일은 다시 하지 마십시오.
{ANSWER_NOTE}"""
WORKER_HEAD = f"""[사장님 말씀] 총괄이 맡긴 일은 사장님의 아래 말씀에서 나왔습니다. 맡은 일에 해당하는 말씀을 글자 그대로 지키고, 총괄의 지시가 말씀과 어긋나면 보고에 그 차이를 적으십시오. 맡지 않은 일은 하지 마십시오.
{ANSWER_NOTE}"""
NO_ANSWER = '답이 없었습니다. 이 물음에 기댄 일은 하지 말고 다시 여쭈십시오: "{q}"'

_PASTED = re.compile(r"<pasted_content\b[^>]*>(.*?)</pasted_content\b[^>]*>", re.S)   # 닫는 표에도 id 가 붙는다
_MACHINE = re.compile(
    r"\s*(?:<(?:task-notification|agent-message|cross-session-message|system-reminder|command-|local-command|bash-)"
    r"|Another Claude session sent a message|\[Cross-session |Continue from where you left off"
    # 총괄이 예약해 둔 글. 기록에 남은 꼴만 거른다. 넓게 거르면 "[카드 결제] 단추 …" 같은 말씀을 잃는다.
    r"|\[(?:작업 )?카드 w-\d{4}-|\[밤 AI 시험 |(?:FOMS 지식 온톨로지 )?2주 지켜보기\()")
_ANSWERED = re.compile(r'\s*Answering your earlier question "(.*?)": (.*)$', re.S)   # 창이 닫힌 뒤 늦게 하신 답
_NUMBERS = re.compile(r"\d{1,2}(?:\s*번)?(?:[\s,·]+\d{1,2}(?:\s*번)?)*")   # "1" · "2번" · "1, 3"
_SKIPPED = ("[No preference]", "No preference")


class Word(NamedTuple):
    """말씀 하나, 또는 운영에 올린 자리(`promoted`). `text` 는 치신 글 · 고르신 답 · PR 번호다."""

    n: int
    t: str
    kind: str              # prompt · answer · promoted
    text: str
    q: str = ""            # 답의 물음
    label: str = ""        # 번호로 답하셨을 때 그 보기의 글
    upto: int = 0          # promoted: 병합할 때의 마지막 말씀 번호
    row_kind: str = ""     # 장부에 적힌 종류. 늦게 하신 답은 prompt 다.
    prompt_id: str = ""
    tool_use_id: str = ""


def is_machine(text: str) -> bool:
    """기계가 넣은 글인가. 붙여 넣은 글을 뺀 나머지의 첫머리로 가린다."""
    return bool(_MACHINE.match(_PASTED.sub(" ", text or "")))


# ---------------------------------------------------------------- 적기

def owner_file(sid: str) -> Path:
    """그 창의 말씀 장부."""
    return keep.session_dir(sid) / "owner.jsonl"


def append(sid: str, by: str, plan: Any) -> list[dict[str, Any]]:
    """장부에 `plan(줄들)` 이 낸 `[(종류, 칸 사전), …]` 를 덧붙이고 붙인 줄들을 낸다.

    장부가 깨져 있으면 읽히는 줄로 다시 만든 뒤 한 번 더 적는다. 지난 줄이 깨졌다고 새 말씀을 잃지 않는다.
    """
    path = owner_file(sid)
    try:
        return ol.append_planned(path, by, plan)
    except OSError:  # 잠금을 못 잡았거나 파일이 안 열린 것이다. 깨진 것이 아니다.
        raise
    except Exception:  # noqa: BLE001 - 깨진 꼴마다 예외가 다르다
        import order_ledger_keep

        if did := order_ledger_keep.start_over(path):  # 빈 글이면 함께 온 다른 훅이 먼저 고쳐 놓은 것이다
            keep.log(sid, "broken", why=did[:300])
        return ol.append_planned(path, by, plan)


def record_prompt(payload: Any) -> None:
    """사장님이 치신 글을 적는다. 빈 글과 기계가 넣은 글은 적지 않는다. 장치를 꺼도 적는다."""
    sid = keep.sid_of(payload)
    text = clean(payload.get("prompt")) if sid else ""
    if not text.strip():
        return
    with keep.quiet(sid, "record_prompt"):
        if is_machine(text):
            return
        pid = clean(payload.get("prompt_id"))

        def plan(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
            last = next((r for r in reversed(rows) if r.get("k") == "prompt"), {})
            again = pid and (last.get("prompt_id"), last.get("text")) == (pid, text)
            return [] if again else [("prompt", {"prompt_id": pid, "text": text})]

        append(sid, BY, plan)


def record_answer(payload: Any) -> str:
    """질문 창에서 고르신 답을 적는다. 답이 없는 물음이 있으면 다시 여쭈라는 글을 낸다."""
    sid, note = keep.sid_of(payload), ""
    if not sid:
        return ""
    with keep.quiet(sid, "record_answer"):
        given, blank = _answers(payload)
        if keep.on("words"):
            note = "\n".join(NO_ANSWER.format(q=_tail(_one_line(q), 120)) for q in blank)
        tid = clean(payload.get("tool_use_id"))

        def plan(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
            done = {r.get("q") for r in rows if tid and r.get("k") in ("answer", "no-answer") and r.get("tool_use_id") == tid}
            new = [("answer", {"tool_use_id": tid, **fields}) for fields in given]
            new += [("no-answer", {"tool_use_id": tid, "q": q}) for q in blank]
            return [row for row in new if row[1]["q"] not in done]

        if given or blank:
            append(sid, BY, plan)
    return note


def _answers(payload: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
    """질문 창 결과를 (답한 것들의 장부 칸, 답이 없는 물음들)로 푼다. 결과의 모양을 모르면 답이 없었다고 하지 않고 예외를 낸다."""
    asked: dict[str, list[str]] = {}
    response, given = _as_dict(payload.get("tool_response")), []
    if not isinstance(response.get("answers"), dict):
        raise ValueError("질문 창 결과에 answers 칸이 없습니다")
    for box in (response, _as_dict(payload.get("tool_input"))):
        for one in box["questions"] if isinstance(box.get("questions"), list) else []:
            if isinstance(one, dict) and isinstance(one.get("question"), str) and one["question"].strip():
                asked.setdefault(one["question"], _labels(one.get("options")))
    answers = {q: _picked(value) for q, value in response["answers"].items() if q.strip()}
    for q in [*asked, *(q for q in answers if q not in asked)]:
        if picked := answers.get(q, ""):
            label = _label(picked, asked.get(q, []))
            given.append({"q": clean(q), "picked": picked, **({"label": label} if label else {})})
    return given, [clean(q) for q in asked if not answers.get(q)]


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return {}
    return value if isinstance(value, dict) else {}


def _labels(options: Any) -> list[str]:
    names = [o.get("label") if isinstance(o, dict) else o for o in options] if isinstance(options, list) else []
    return [clean(name) for name in names if isinstance(name, str)]


def _picked(value: Any) -> str:
    """고르신 글. 여러 개를 고르셨으면 쉼표로 잇는다. 건너뛰신 답은 빈 글."""
    many = value if isinstance(value, list) else [value]
    return ", ".join(text for one in many if (text := clean(one).strip()) and text not in _SKIPPED)


def _label(picked: str, options: list[str]) -> str:
    """번호로만 답하셨으면 그 번호의 보기 글. 보기에 그대로 있는 글이거나 맞는 번호가 없으면 빈 글."""
    if picked in options or not _NUMBERS.fullmatch(picked):
        return ""
    numbers = [int(x) for x in re.findall(r"\d+", picked)]
    return ", ".join(options[n - 1] for n in numbers) if all(1 <= n <= len(options) for n in numbers) else ""


# ---------------------------------------------------------------- 읽기

def load(sid: str) -> list[Word]:
    """그 창의 말씀과 운영에 올린 자리를 온 차례대로 낸다. 기계 글과 깨진 줄은 뺀다.

    잠그지 않고 읽는다. 다른 훅이 장부를 쥐고 있다고 압축 뒤 말씀이 빠지면 안 된다. 그 사이 덧붙는 줄은 맨 끝뿐이다.
    """
    found = [_word(row, at) for at, row in enumerate(keep.read_lines(owner_file(sid)), 1)]
    return sorted((w for w in found if w), key=lambda w: (w.upto, 1) if w.kind == "promoted" else (w.n, 0))


def _word(row: dict[str, Any], at: int) -> Word | None:
    kind, n = row.get("k"), row.get("n") if type(row.get("n")) is int else at
    ids = {"row_kind": str(kind), "prompt_id": clean(row.get("prompt_id")), "tool_use_id": clean(row.get("tool_use_id"))}
    when = clean(row.get("t"))
    if kind == "promoted":
        upto = row.get("upto")
        return Word(n, when, kind, str(row.get("pr") or ""), upto=upto if type(upto) is int else n, **ids)
    if kind == "answer":
        return Word(n, when, kind, clean(row.get("picked")), q=clean(row.get("q")), label=clean(row.get("label")), **ids)
    text = clean(row.get("text")) if kind == "prompt" else ""
    if not text.strip() or is_machine(text):
        return None
    late = _ANSWERED.match(text)
    return Word(n, when, "answer", late[2].strip(), q=late[1], **ids) if late else Word(n, when, "prompt", text, **ids)


def said_since(words: Iterable[Word], upto: int) -> list[Word]:
    """`upto` 번 뒤에 하신 말씀만."""
    return [w for w in words if w.kind in SAID and w.n > upto]


def last_promoted(words: Iterable[Word]) -> tuple[int, str]:
    """마지막으로 운영에 올린 자리(그때의 마지막 말씀 번호, 시각). 올린 적이 없으면 (0, 빈 글)."""
    upto, _, when = max(((w.upto, w.n, w.t) for w in words if w.kind == "promoted"), default=(0, 0, ""))
    return upto, when


# ---------------------------------------------------------------- 글로 만들기

def render(words: Iterable[Word], budget: int = BUDGET, per: int = PER, path: str = "") -> str:
    """말씀을 온 차례대로 줄로 만든다. 다 들어가면 한 글자도 줄이지 않는다.

    `budget` 자를 넘으면 들어갈 때까지 이 차례로, 저마다 오래된 것부터 하나씩 줄인다.
    물음을 끝 60자만 → 말씀을 앞 `per` 자만 → 물음을 뺌(가장 새 답의 물음은 남긴다) → 말씀을 앞 80자만(가장 새 다섯은
    그대로) → 맨 앞 줄을 뺌(몇 개를 뺐고 어디에 있는지 한 줄로 적는다).
    """
    kept = list(words)
    lines = [_line(w) for w in kept]
    said = [i for i, w in enumerate(kept) if w.kind in SAID]
    asked = [i for i in said if kept[i].q]
    steps = [(i, None, ASK_TAIL) for i in asked] + [(i, per, ASK_TAIL) for i in said] + [(i, per, 0) for i in asked[:-1]]
    steps += [(i, min(per, OLD_HEAD), ASK_TAIL if i in asked[-1:] else 0) for i in said[:-FRESH]]
    size = sum(map(len, lines)) + len(lines)
    for i, said_keep, ask_keep in steps:
        if size <= budget:
            break
        short = _line(kept[i], said_keep, ask_keep)
        size += len(short) - len(lines[i])
        lines[i] = short
    gone, note = 0, ""
    while len(lines) > 1 and size + len(note) > budget:
        size -= len(lines.pop(0)) + 1
        gone += kept.pop(0).kind in SAID
        note = f"(앞의 {gone}개는 장부에 있습니다: {path})\n"
    return (note + "\n".join(lines))[:max(budget, 0)]


def pasted_note(words: Iterable[Word], path: str) -> str:
    """붙여 넣으신 글이 있으면 원문이 어디 있는지 알리는 줄(줄바꿈으로 시작한다). 없으면 빈 글."""
    pasted = any(_PASTED.search(w.text) for w in words)
    return f"\n- 붙여 넣으신 글은 글자 수만 적었습니다. 원문은 {path} 에 같은 번호로 있습니다." if pasted else ""


def _line(word: Word, said: int | None = None, ask: int | None = None) -> str:
    """말씀 하나를 한 줄로. `said` 와 `ask` 는 말씀과 물음에 남길 글자 수다(None 이면 모두, `ask` 가 0 이면 물음을 뺀다)."""
    at = keep.moment(word.t)
    when = at.strftime("%m-%d %H:%M") if at else "때 모름"
    if word.kind == "promoted":
        return f"── 여기까지 운영에 올렸습니다({when}{f', #{word.text}' if word.text else ''}) ──"
    text = _PASTED.sub(lambda m: f"(붙여 넣으신 글 {len(m[1].strip()):,}자)", word.label or word.text)
    text = re.sub(r"\s*\n", "\n  ", text.replace("\r\n", "\n").replace("\r", "\n").strip())  # 이어지는 줄은 두 칸 들여 쓴다
    if said is not None and len(text) > said:
        text = f"{text[:said].rstrip()}…(모두 {len(text):,}자)"
    q = _tail(_one_line(word.q), ask) if word.kind == "answer" else ""
    return f"[{word.n}] {when}  " + (f"답: {q} → {text}" if q else f"답: {text}" if word.kind == "answer" else text)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _tail(text: str, keep_last: int | None) -> str:
    if keep_last is None or len(text) <= keep_last:
        return text
    return "…" + text[-keep_last:].lstrip() if keep_last else ""


# ---------------------------------------------------------------- 넣기

def inject(payload: Any) -> str:
    """대화가 압축된 직후의 총괄과, 막 시작한 `fixer` 에게 넣을 글. 다른 때와 다른 일꾼에게는 빈 글."""
    sid, out = keep.sid_of(payload), ""
    who, when = _reader(payload) if sid else ("", "")
    if not who:
        return ""
    with keep.quiet(sid, "inject"):
        if not keep.on("words"):
            return ""
        words, path = load(sid), owner_file(sid).as_posix()
        said = [w for w in words if w.kind in SAID]
        head = (MAIN_HEAD if who == "main" else WORKER_HEAD) + pasted_note(said, path)
        if said:
            out = f"{head}\n\n{render(words, BUDGET - len(head) - 2, path=path)}"
        keep.log(sid, "inject", who=who, when=when, words=len(said), chars=len(out))
    return out


def _reader(payload: dict[str, Any]) -> tuple[str, str]:
    """이 훅에서 말씀을 받을 쪽(main · fixer)과 때(compact · start). 받을 쪽이 없으면 빈 글 둘.

    압축은 일꾼에게도 일어난다. 일꾼인지는 `agent_id` 로 가린다. `agent_type` 은 일꾼 이름으로 연 총괄 창에도 온다.
    """
    event, kind = payload.get("hook_event_name"), payload.get("agent_type")
    if event == "SubagentStart":
        return ("fixer", "start") if kind == "fixer" else ("", "")
    if event != "SessionStart" or payload.get("source") != "compact":
        return "", ""
    if not payload.get("agent_id"):
        return "main", "compact"
    return ("fixer", "compact") if kind in ("fixer", "", None) else ("", "")
