"""고치기 막기 훅 — Edit · Write · NotebookEdit 앞에서 규칙 넷을 본다(설계서 [E0] · §3.2, U7b).

도는 때: PreToolUse(`Edit|Write|NotebookEdit`). `edit_pre(payload)` 하나가 들머리다.
저장소 파일을 고치려는 것이면 맨 먼저 카드를 열고(`edits.open_card`) `pre` 줄을 적은(`edits.note_pre`)
다음 규칙을 본다. 켜는 방식이 `off` 면 아무것도 하지 않는다.

규칙(조건과 돌려주는 말은 설계서 [E0] 표 그대로)
1. `docs/harness/runtime/tasks/` 안을 고치려 한다(모든 창, 카드가 없어도).
2. 큰 일 사유가 이미 선 카드인데 원문(`order` 줄)이 한 줄도 없다.
3. 화면 파일을 고치려는데 시안 낌새가 살아 있거나 `mockup` 사유가 섰고 시안 칸(`cover`)도
   `no-mockup` 줄도 없다. 시안 파일을 만들거나 고친 카드는 시안 칸만 받는다.
4. 조각이 아닌 새 템플릿을 만들려는데 시안 칸도 그 파일의 `small` 줄도 없다.

enforce 에서는 `permissionDecision: deny` 를 돌려주고 `gate_log.jsonl` 에 `did: deny` 를 적는다.
log 에서는 출력 없이 `would: deny` 를 같은 카드 · 같은 규칙에 한 번만 적는다(§3.1-4).
`핫픽스` 로 시작한 사장님 글부터 운영 승격이 끝날 때까지 규칙 2~4 를 걸지 않는다(§3.2).

막지 않는 알림(`additionalContext`, 카드마다 한 번)
- 큰 일 카드에 시안 칸도 목표 기준도 없는 채 `templates/` · `static/` · `foms/` 파일을 처음 고칠 때.
- 새 조각 템플릿을 만들거나, 있던 템플릿에 새 탭 낌새가 있을 때(`gate_log.jsonl` 에 `new-area` 한 줄).

고장은 `hook_errors.jsonl` 에 적고 지나간다(일을 막지 않는다, §3.1-5). 다만 판정은 할 수 있는데
곁가지만 틀어진 때(창 장부의 깨진 줄 · `pre` 줄 적기 · 알림)는 그 부분만 건너뛰고 판정을 이어 간다 —
깨진 줄 하나로 막음이 통째로 사라지지 않게 한다.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
import task_card_state_load as tcsl  # noqa: E402
import task_card_state_reasons as tcr  # noqa: E402

from . import edits, prompt, turn_end  # noqa: E402

DEVICE = "gate"
BY = "orderkeep.gate"
HOTFIX_WORD = "핫픽스"
RUNTIME_TASKS = "/docs/harness/runtime/tasks/"
GOAL_PREFIXES = ("templates/", "static/", "foms/")
_SESSION_RE = re.compile(r"[A-Za-z0-9_-]+")
# 있던 템플릿에 새 탭을 더하는 낌새(§3.2 일곱째 낌새). 맞히는 비율을 아직 몰라 사유로는 세지 않는다.
_NEW_TAB_RE = re.compile(r"""role=["']tab["']|data-tab\b|nav-tabs|tab-btn|tab-button""")

MSG_1 = "카드와 장부는 `task_card.py` 와 훅만 적습니다."
MSG_2 = ("큰 일로 잡혔습니다(사유: {reasons}). `task_card.py owner` 로 사장님 글을 보고 "
         "`order --pick <번호>` 로 원문을 올린 뒤 고치세요.")
MSG_3 = ("사장님 글에 시안 얘기가 있거나 이 카드에서 시안 파일을 고쳤습니다. `cover` 로 시안 칸을 적은 뒤 "
         "고치세요. 시안 없는 일이면 `task_card.py no-mockup \"<까닭>\"` 을 적으세요. "
         "이 줄은 턴 끝 알림과 승격 때 사장님 화면에 그대로 보입니다.")
MSG_3_FILE = ("사장님 글에 시안 얘기가 있거나 이 카드에서 시안 파일을 고쳤습니다. 이 카드는 시안 파일을 "
              "고친 일이라 `no-mockup` 으로는 풀리지 않습니다. `cover` 로 시안 칸을 적은 뒤 고치세요. "
              "시안 칸은 턴 끝 알림과 승격 때 사장님 화면에 그대로 보입니다.")
MSG_4 = ("큰 새 화면은 시안부터 만들어 사장님 확인을 받습니다. 시안을 만들어 `cover` 로 적거나, "
         "작은 화면이면 `task_card.py small {file} \"<까닭>\"` 을 적으세요. "
         "이 줄은 턴 끝 알림과 승격 때 사장님 화면에 그대로 보입니다.")
HINT_GOAL = ("이 카드는 큰 일인데 시안 칸도 목표 기준(`goal`)도 아직 없습니다. 만들기에 들어가기 전에 "
             "`task_card.py goal` 로 목표 기준을 적어 두세요.")
HINT_AREA = ("새 탭 · 새 영역이면 시안부터입니다. 작은 것이면 `task_card.py small {file} \"<까닭>\"` "
             "으로 적으세요. 정말 새 영역인지는 판정 일꾼이 봅니다.")


# ---------------------------------------------------------------- 작은 도우미

def _norm(path: str | Path) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))


def in_runtime_tasks(raw: str | None, payload: dict[str, Any]) -> bool:
    """고치려는 경로가 카드 · 장부 폴더(`docs/harness/runtime/tasks/`) 안인가(규칙 1)."""
    if not raw:
        return False
    p = Path(raw)
    if not p.is_absolute():
        p = Path(payload.get("cwd") or os.getcwd()) / p
    full = _norm(p)
    if RUNTIME_TASKS in (full.replace("\\", "/").lower() + "/"):
        return True
    try:
        root = _norm(ol.tasks_root())
    except (ol.LedgerError, OSError):
        return False
    return full == root or full.startswith(root + os.sep)


def _soft_error(sid: str, text: str) -> None:
    """판정을 멈추지 않을 고장을 `hook_errors` 에 남긴다. 그마저 못 적어도 판정은 이어 간다."""
    try:
        ol.log_error(DEVICE, text[:300], sid)
    except Exception:  # noqa: BLE001 — 오류 장부를 못 적었다고 막음이 사라지면 안 된다
        pass


def _rows(path: Path, sid: str) -> list[dict[str, Any]]:
    """창 장부를 읽되 깨진 곳에서 멈추고 그 앞 줄들만 낸다. 깨진 곳은 `hook_errors` 에 남긴다.

    창 장부(`owner.jsonl` · `state.jsonl`)에 깨진 줄 하나가 있다고 판정 전체가 바깥 except 로 빠져
    막음이 통째로 사라지면 안 된다(12-13 검토). 카드가 깨졌다는 판단은 `load_card` 의 `problems` 가 따로 한다.
    """
    rows, problems = ol.read_checked(path)
    if problems:
        _soft_error(sid, f"{path.name} 깨진 곳 뒤는 빼고 판정: " + " · ".join(problems))
    return rows


def _try(sid: str, what: str, fn: Any, *args: Any, default: Any = None) -> Any:
    """판정 앞뒤의 적기 · 알림 단계. 실패하면 `hook_errors` 에 남기고 `default` 로 판정을 이어 간다."""
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001 — 적기 고장이 막음을 삼키지 않게
        _soft_error(sid, f"{what} 건너뜀: {type(exc).__name__}: {exc}")
        return default


def hotfix_active(sid: str) -> bool:
    """`핫픽스` 로 시작한 사장님 글이 있고, 그 뒤로 이 창의 운영 승격(`promoted`)이 아직 없나."""
    owner = prompt.owner_file(sid)
    if not owner.is_file():
        return False
    last = None
    for row in _rows(owner, sid):
        text = str(row.get("text") or "")
        if row.get("k") == "prompt" and not ol.is_machine_text(text) \
                and text.lstrip().startswith(HOTFIX_WORD):
            last = row
    if last is None:
        return False
    state = edits.session_dir(sid) / "state.jsonl"
    if not state.is_file():
        return True
    return not any(r.get("k") == "promoted" and str(r.get("t", "")) >= str(last.get("t", ""))
                   for r in _rows(state, sid))


def words_alive(data: tcsl.CardData) -> bool:
    """시안 말이 나온 글부터 사장님 글 `window` 개 안인가. 지금 고치면 `mockup` 사유가 서는 때다."""
    prompts = [r for r in data.owner if r.get("k") == "prompt"]
    return any(tcr.mentions_mockup(str(r.get("text", ""))) and i + data.window >= len(prompts)
               for i, r in enumerate(prompts))


def _has(data: tcsl.CardData, kind: str, **match: Any) -> bool:
    return any(r.get("k") == kind and all(r.get(k) == v for k, v in match.items())
               for r in data.events)


def _reason_text(reasons: list[str]) -> str:
    if not reasons:  # 장부를 잘라 사유가 꺼졌어도 큰 일로 친 경우
        return "장부가 깨졌거나 잘렸음"
    return " · ".join(turn_end.REASON_WORDS.get(r, r) for r in reasons)


def _new_text(payload: dict[str, Any]) -> str:
    ti = payload.get("tool_input") or {}
    return str(ti.get("new_string") or ti.get("content") or ti.get("new_source") or "")


# ---------------------------------------------------------------- 규칙 보기

def violations(rel: str, existed_now: bool, data: tcsl.CardData, reasons: list[str],
               big: bool | None = None) -> list[tuple[int, str]]:
    """규칙 2~4 가운데 걸린 것 [(규칙 번호, 돌려줄 말)]. `big` 을 안 주면 사유가 있는지로 본다."""
    out: list[tuple[int, str]] = []
    if (bool(reasons) if big is None else big) and not _has(data, "order"):
        out.append((2, MSG_2.format(reasons=_reason_text(reasons))))
    if tcsl.is_screen(rel):
        by_file = tcr.mockup_by_file(data)
        if by_file or "mockup" in reasons or words_alive(data):
            released = _has(data, "no-mockup") and not by_file
            if not (_has(data, "cover") or released):
                out.append((3, MSG_3_FILE if by_file else MSG_3))
    if tcsl.is_new_screen_path(rel) and not existed_now:
        small = any(r.get("k") == "small" and str(r.get("file") or "").replace("\\", "/").lstrip("./") == rel
                    for r in data.events)
        if not (_has(data, "cover") or small):
            out.append((4, MSG_4.format(file=rel)))
    return out


def _log_row(sid: str, card: str | None, rule: str, **fields: Any) -> None:
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", BY, device=DEVICE, rule=rule,
              session=sid, card=card, **fields)


def _record(sid: str, card: str | None, rule: str, why: str, enforce: bool) -> None:
    """enforce 면 막을 때마다 `did`, log 면 같은 카드 · 규칙에 한 번만 `would`(§3.1-4)."""
    if enforce:
        _log_row(sid, card, rule, did="deny", reasons=[why])
        return
    base = ol.tasks_root() / card if card else edits.session_dir(sid)
    mark = base / "would" / f"{DEVICE}-{rule}"
    if mark.exists():
        return
    _log_row(sid, card, rule, would="deny", did="allow", reasons=[why])
    mark.parent.mkdir(parents=True, exist_ok=True)  # 줄을 적은 뒤에 표시(적기가 틀어지면 다음에 다시 적는다)
    mark.write_text("", encoding="utf-8")


def _deny(text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": text}}


def _context(text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}


def _refuse(sid: str, card: str | None, hits: list[tuple[int, str]]) -> dict[str, Any] | None:
    enforce = ol.mode(DEVICE) == "enforce"
    for rule, why in hits:
        try:  # 줄을 못 적어도 막음 응답은 돌려준다(적기 고장은 hook_errors 에만 남긴다)
            _record(sid, card, f"rule-{rule}", why, enforce)
        except Exception as exc:  # noqa: BLE001 — 기록 실패가 막음을 삼키지 않게
            _soft_error(sid, f"gate_log 적기 실패: {type(exc).__name__}: {exc}")
    return _deny("\n".join(why for _, why in hits)) if enforce else None


# ---------------------------------------------------------------- 알림

def _already(sid: str, what: str) -> bool:
    return any(r.get("what") == what for r in turn_end.notified_rows(sid))


def hints(sid: str, card: str, rel: str, existed_now: bool, data: tcsl.CardData,
          reasons: list[str], payload: dict[str, Any], big: bool | None = None) -> list[str]:
    """막지 않는 알림 글(카드마다 한 번). `new-area` 낌새는 카드마다 한 번 장부에 적는다."""
    out: list[str] = []
    html = rel.startswith("templates/") and rel.endswith(".html")
    area = html and ((tcsl.is_partial(rel) and not existed_now)
                     or (existed_now and bool(_NEW_TAB_RE.search(_new_text(payload)))))
    if area:
        what = f"gate-area:{card}"
        if not _already(sid, what):
            _log_row(sid, card, "new-area", reasons=[rel])
            turn_end.mark(sid, what)
            out.append(HINT_AREA.format(file=rel))
    first_code = not any(r.startswith(GOAL_PREFIXES) for _, r in tcsl.counted_edits(data))
    if (bool(reasons) if big is None else big) and rel.startswith(GOAL_PREFIXES) and first_code \
            and not _has(data, "cover") and not _has(data, "goal"):
        what = f"gate-goal:{card}"
        if not _already(sid, what):
            turn_end.mark(sid, what)
            out.append(HINT_GOAL)
    return out


# ---------------------------------------------------------------- 들머리

def _edit_pre(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    raw = edits.edit_target(payload)
    if in_runtime_tasks(raw, payload):
        return _refuse(sid, edits.current_card(sid), [(1, MSG_1)])
    hit = edits.repo_file(raw, payload)
    if hit is None:
        return None
    work, rel = hit
    card = edits.open_card(payload)
    # `pre` 줄은 기록일 뿐이다 — state.jsonl 이 깨져 못 적어도 판정은 이어 간다(§3.1-5 는 판정이 아예 못 돌 때만).
    _try(sid, "pre 줄 적기", edits.note_pre, payload)
    if not card:
        return None
    data = tcsl.load_card(card, edits.project_root(payload))
    reasons = tcs.big_reasons(data)
    big = tcs.is_big(data, reasons=reasons)  # 장부를 잘라 사유가 꺼져도 큰 일(card_state 와 같은 판단)
    existed_now = (work / rel).exists()
    hits = [] if hotfix_active(sid) else violations(rel, existed_now, data, reasons, big)
    if hits:
        return _refuse(sid, card, hits)
    notes = _try(sid, "알림", hints, sid, card, rel, existed_now, data, reasons, payload, big, default=[])
    return _context("\n".join(notes)) if notes else None


def edit_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """PreToolUse(`Edit|Write|NotebookEdit`) 입력 하나를 받아 규칙 넷을 본다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `tool_name` · `tool_input` · `cwd` …).

    Returns:
        enforce 에서 규칙에 걸리면 `permissionDecision: deny` 출력, 막지 않는 알림이 있으면
        `additionalContext` 출력. 그 밖에는(log 에서 걸렸을 때도) None.
    """
    sid = str(payload.get("session_id") or "")
    if payload.get("tool_name") not in edits.EDIT_TOOLS or not _SESSION_RE.fullmatch(sid):
        return None
    try:
        if ol.mode(DEVICE) == "off":
            return None
        return _edit_pre(payload, sid)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
    return None


handle = edit_pre
