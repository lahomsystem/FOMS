"""항목마다 상태 · 자동 항목 · 풀어 준 줄을 읽을 때 다시 따진다(설계서 [A] · [E1] · [I]).

`task_card_state.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `task_card_state` 에서 부른다.

- 판정 줄(verdict · goal_check · new_area)은 `verdicts/<agent>.md` 가 있고 그 sha256 이 줄의
  `report` 와 같을 때만 센다([E1] 읽을 때 유효 조건). 손으로 덧붙인 줄은 여기서 빠진다.
  장부에는 `transcript_path` 가 없으므로, 부르는 쪽이 `subagents_dir`(`<창 번호>/subagents/`)를
  넘기면 `agent-<id>.meta.json` 이 남아 있을 때 `agentType` 이 `mockup-judge` 인지도 다시 본다.
- 시안 칸의 합격은 그 판정 줄 바로 앞의 `compare` 줄(`cover` = 항목 번호)의 보고서 지문이 맞고, 보고서의
  `screen_shas`({경로: 지문}) 또는 줄바꿈을 LF 로 맞춘 `screen_shas_lf` 가 고친 파일 장부의 마지막 지문과 모두 같을 때만 유효하다.
  판정 앞에 비교가 없으면 "다시 확인"이다.
- `already --for` 와 `goal --for` 의 번호는 카드 항목 번호(`#n`)로 읽는다.
- 가상 항목 "셸이 장부를 건드림"의 판정 줄은 번호가 아니라 `auto: "tamper"` 칸으로 붙는다(번호는 항목이 늘면
  밀리므로). 합격 줄은 그 줄의 `upto` 번까지의 `tamper` 줄만 덮고, 그 뒤에 새 `tamper` 줄이 생기면 다시 열린다.
  "장부가 깨짐"은 판정으로 닫지 않는다 — 장부가 온전해져야 빠진다. `auto` 칸이 있는 판정 줄은 다른 항목에 붙지 않는다.
- 카드 장부가 깨진 동안 `_log/gate_log.jsonl` 로 간 이 카드의 `tamper` 줄(`CardData.gate_tampers`)도 이 항목을 연다.
  셸이 장부를 두 번에 나눠 되감으면 카드 장부에는 흔적이 남지 않기 때문이다. 그 줄에는 카드 줄 번호가 없어 `upto` 대신
  시각으로 견준다 — 마지막 판정 줄과 같은 초이거나 늦게 생긴 줄이 있으면 다시 연다.
- 진짜 장부를 건드려 판정으로 못 닫는 이 항목은 사람이 확인한 뒤 `short` 승인으로 뺀다. 그 승인 줄도 `auto: "tamper"` 와
  `upto` 를 달고 판정 줄과 같은 규칙으로 붙는다. 다만 사람이 본 때는 답을 받은 때라서 승인 줄의 `upto` 는 답 줄 시각
  앞의 `tamper` 줄까지고, gate_log 쪽 줄은 승인 줄의 `seen`(답 줄 시각)과 견준다. 번호만 있는 승인 줄은 장부 항목에만
  붙고 가상 항목에는 붙지 않는다.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import order_ledger as ol
from task_card_state_load import (FILES, PENDING_NAME, CardData, last_shas, load_card, rel_path,
                                  same_text_sha, sha256_file, work_roots)
from task_card_state_reasons import big_reasons_of, edited_screen, mockup_by_file
from task_card_words import WORDS, changed_numbers, unsorted_words

PASS, FAIL, UNSEEN, APPROVED, RECHECK, CHANGED = "합격", "불합격", "안 봄", "승인됨", "다시 확인", "바뀜"
ITEM_KINDS = ("cover", "clause", "goal", "check")
JUDGE_KINDS = ("verdict", "goal_check", "new_area")
AUTO_NAMES = {
    "order": "원문 올리기",
    "cover": "시안 칸 적기",
    "goal": "목표 기준 적기",
    "broken": "장부가 깨짐",
    "tamper": "셸이 장부를 건드림",
    WORDS: "확인 안 한 말씀",
}
LEDGER_AUTOS = ("order", "cover", "goal")  # 장부에 줄로 적는 자동 항목. broken · tamper · words 는 가상으로만 둔다
TAMPER = "tamper"  # 판정으로 닫을 수 있는 가상 항목(판정 줄의 `auto` 칸 값)
_AGENT_RE = re.compile(r"[A-Za-z0-9_-]+")
JUDGE_AGENT_TYPE = "mockup-judge"


def _dirs(subagents_dir: Path | list[Path] | None) -> list[Path]:
    if subagents_dir is None:
        return []
    if isinstance(subagents_dir, (str, Path)):
        return [Path(subagents_dir)]
    return [Path(d) for d in subagents_dir]


def _meta_type_ok(agent: str, dirs: list[Path]) -> bool:
    """남아 있는 meta.json 의 agentType 이 판정 일꾼인지. 파일이 없으면 따지지 않는다."""
    for d in dirs:
        meta = d / f"agent-{agent}.meta.json"
        if not meta.is_file():
            continue
        try:
            kind = json.loads(meta.read_text(encoding="utf-8")).get("agentType")
        except (OSError, ValueError, AttributeError):
            return False
        return kind == JUDGE_AGENT_TYPE
    return True


def valid_judge_rows(data: CardData,
                     subagents_dir: Path | list[Path] | None = None) -> list[dict[str, Any]]:
    """보고 글 사본과 지문이 맞고, meta.json 이 남아 있으면 그 agentType 도 맞는 판정 줄만."""
    dirs = _dirs(subagents_dir)
    out = []
    for row in data.events:
        if row.get("k") not in JUDGE_KINDS:
            continue
        agent = str(row.get("agent") or "")
        if not _AGENT_RE.fullmatch(agent):
            continue
        if sha256_file(data.card_dir / "verdicts" / f"{agent}.md") != row.get("report"):
            continue
        if _meta_type_ok(agent, dirs):
            out.append(row)
    return out


def _rows(data: CardData, kind: str) -> list[dict[str, Any]]:
    return [r for r in data.events if r.get("k") == kind]


def build_items(data: CardData) -> list[dict[str, Any]]:
    """시안 칸 · 원문 조각 · 목표 기준 · 완료 항목에 1부터 번호를 매긴다. 뺀 시안 칸은 빠진다."""
    items: list[dict[str, Any]] = []
    for row in data.events:
        if row.get("k") in ITEM_KINDS:
            items.append({"no": len(items) + 1, "kind": row["k"], "row": row,
                          "auto": row.get("auto") if row["k"] == "check" else None})
    removed = {int(r.get("item") or 0) for r in _rows(data, "uncover")}
    return [it for it in items if not (it["kind"] == "cover" and it["no"] in removed)]


def item_text(item: dict[str, Any]) -> str:
    """항목을 한 줄로."""
    row = item["row"]
    if item.get("auto"):
        return AUTO_NAMES.get(item["auto"], str(item["auto"]))
    if item["kind"] == "cover":
        return f"시안 칸 {row.get('mockup')}:{row.get('lines')}"
    if item["kind"] == "goal":
        return f"목표 기준: {row.get('criterion')}"
    return str(row.get("text") if item["kind"] == "clause" else row.get("item"))


def due_autos(data: CardData, reasons: list[str], items: list[dict[str, Any]]) -> list[str]:
    """조건이 섰는데 아직 줄로 적히지 않은 자동 항목 이름."""
    written = {it["auto"] for it in items if it.get("auto")}
    covers = [it for it in items if it["kind"] == "cover"]
    screen = edited_screen(data)
    due = []
    if reasons and not _rows(data, "order"):
        due.append("order")
    if "mockup" in reasons and screen:
        due.append("cover")
    if reasons and not covers and not (reasons == ["mockup"] and not screen):
        due.append("goal")
    if _rows(data, "tamper") or data.gate_tampers:  # "장부가 깨짐" 앞 — 장부가 고쳐져 그 항목이 빠져도 번호가 안 밀린다
        due.append("tamper")
    if data.problems:
        due.append("broken")
    if (reasons or kept_big(data)) and data.status == "open" and unsorted_words(data):  # 맨 끝 — 앞 가상 항목 번호가 안 밀린다
        due.append(WORDS)
    return [d for d in due if d not in written]


def kept_big(data: CardData) -> bool:
    """사유를 다시 세서 꺼져도 큰 일로 계속 칠 증거가 있나 — 깨진 장부 · tamper 줄 · 장부에 적힌 자동 항목.

    장부 끝 줄을 잘라 사유를 꺼도 "장부가 깨짐" 항목이 남아 카드가 닫히지 않게 한다(§3.3).
    """
    if data.status == "moved":
        return False
    return bool(data.problems or _rows(data, "tamper") or data.gate_tampers
                or any(r.get("auto") in LEDGER_AUTOS for r in _rows(data, "check")))


AUTO_FP_NAME = ".auto_fp.json"  # 카드 폴더 안 · 사슬 없는 기록 — 장부 감시(`is_ledger_rel`)는 `.jsonl` 만 장부로 본다


def _stat(path: Path) -> list[int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns]


def _ledger_stat(path: Path) -> list[list[int] | None]:
    """장부 파일과 그 끝 표시(`.head`)의 [크기, 고친 시각 ns]. 사슬 검사가 둘 다 읽는다."""
    return [_stat(path), _stat(ol.head_path(path))]


def auto_inputs(card: str, repo_root: Path | None, sessions: list[str]) -> dict[str, Any]:
    """`write_auto_items` 의 결과를 바꿀 수 있는 입력 파일 지문 — `load_card` 가 읽는 파일 전부.

    켜는 방식 파일(`mockup_window`) · 카드 장부 · gate_log(`gate_tampers`) · 붙은 창마다 장부 셋과
    못 옮긴 tamper 기록(`pending_tampers`). 사유 · 항목 · 자동 항목 계산은 읽은 줄만 쓰고 파일을 더 읽지 않는다.
    붙은 창 목록은 카드 장부에서만 나오므로, 카드 장부 지문이 같으면 지난번 목록을 그대로 써도 된다.
    """
    root = ol.tasks_root()
    side = {}
    for sid in sessions:
        d = root / "_sessions" / sid
        side[sid] = [_ledger_stat(d / f"{f}.jsonl") for f in FILES] + [_stat(d / PENDING_NAME)]
    gate = ol.gate_path()
    return {"root": str(root), "repo": str(repo_root) if repo_root else None,
            "gate": [str(gate), _stat(gate)], "events": _ledger_stat(root / card / "events.jsonl"),
            "gate_log": _ledger_stat(root / "_log" / "gate_log.jsonl"), "sessions": side}


def _inputs_or_none(card: str, repo_root: Path | None, sessions: list[str]) -> dict[str, Any] | None:
    try:
        return json.loads(json.dumps(auto_inputs(card, repo_root, sessions)))  # 파일에서 읽은 값과 같은 꼴로
    except Exception:  # noqa: BLE001 — 지문을 못 만들면 예전처럼 끝까지 돈다
        return None


def _fp_read(card: str) -> dict[str, Any]:
    try:
        got = json.loads((ol.tasks_root() / card / AUTO_FP_NAME).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 없거나 깨졌으면 끝까지 돈다
        return {}
    return got if isinstance(got, dict) else {}


def _fp_save(card: str, value: dict[str, Any] | None) -> None:
    """지문을 적는다. None 이면 지운다. 카드 폴더가 없으면 만들지 않는다. 실패해도 훅을 막지 않는다."""
    try:
        path = ol.tasks_root() / card / AUTO_FP_NAME
        if value is None:
            path.unlink(missing_ok=True)
        elif path.parent.is_dir():
            ol.atomic_write(path, json.dumps(value, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        pass


def _write_due(card: str, by: str, repo_root: Path | None) -> tuple[list[dict[str, Any]], CardData | None]:
    """한 번 읽고 적는다 — (적은 줄, 읽은 카드). 예외로 멈췄으면 카드 자리가 None."""
    out: list[dict[str, Any]] = []
    try:
        data = load_card(card, repo_root)
        if data.status != "open":
            return out, data
        for name in due_autos(data, big_reasons_of(data), build_items(data)):
            if name in LEDGER_AUTOS:
                out.append(ol.append(data.card_dir / "events.jsonl", "check", by,
                                     item=AUTO_NAMES[name], kind="자동", auto=name))
    except (ol.LedgerError, OSError):
        return out, None
    return out, data


def write_auto_items(card: str, by: str, repo_root: Path | None = None) -> list[dict[str, Any]]:
    """조건이 선 자동 항목(order · cover · goal)을 카드 장부에 완료 항목 줄로 한 번씩 적는다.

    이미 적힌 것은 다시 적지 않고, 가상 항목과 같은 차례로 적으므로 항목 번호가 바뀌지 않는다.
    열린 카드가 아니거나 장부가 깨져 적기를 거절당하면 조용히 건너뛴다(훅을 죽이지 않는다).

    훅이 셸 명령마다 부르므로, 지난번에 적을 것 없이 끝났고 입력 파일 지문(`auto_inputs`)이 그대로면 바로 돌아간다.
    지문은 읽기 전과 뒤가 같을 때만 남긴다 — 읽는 사이 다른 창이 줄을 붙였으면 남기지 않아 다음 번에 다시 본다.
    줄을 적었으면 다 적은 뒤의 상태로 한 번 더 돌아 그 상태의 지문을 남긴다.
    """
    saved = _fp_read(card)
    sids = saved.get("sessions")
    sids = sids if isinstance(sids, list) and all(isinstance(s, str) for s in sids) else []
    before = _inputs_or_none(card, repo_root, sids)
    if before is not None and saved.get("inputs") == before:
        return []
    out: list[dict[str, Any]] = []
    for _ in range(2):
        got, data = _write_due(card, by, repo_root)
        out += got
        if data is None:
            _fp_save(card, None)
            return out
        if not got:
            break
        sids = data.sessions
        before = _inputs_or_none(card, repo_root, sids)
    else:  # 두 번째에도 적었다 — 지문을 남기지 않는다
        _fp_save(card, {"sessions": data.sessions, "inputs": None})
        return out
    after = _inputs_or_none(card, repo_root, data.sessions)
    clean = after is not None and after == before and sids == data.sessions
    _fp_save(card, {"sessions": data.sessions, "inputs": after if clean else None})
    return out


def _latest(rows: list[dict[str, Any]], no: int, after: str = "") -> dict[str, Any] | None:
    hits = [r for r in rows if int(r.get("item") or 0) == no and str(r.get("t", "")) > after]
    return hits[-1] if hits else None


def _compares_before(data: CardData, no: int, before: int | None) -> list[dict[str, Any]]:
    """그 칸의 비교 줄 — `before` 가 있으면 그 줄 번호보다 앞의 것만."""
    return [r for r in _rows(data, "compare") if int(r.get("cover") or 0) == no
            and (before is None or int(r.get("n") or 0) < before)]


def _report_ok(data: CardData, no: int, before: int | None = None) -> bool:
    """시안 칸의 비교 보고서 지문과 화면 파일 지문이 지금 장부와 맞나.

    `before`(판정 줄 번호)가 있으면 그 판정 바로 앞의 비교로 본다 — 판정 일꾼이 본 화면이 그때 비교한 화면이어야 하므로,
    판정 뒤에 화면을 고치고 비교만 다시 돌려도 옛 합격이 살아나지 않는다(설계서 3-4).
    화면 파일은 그대로(`screen_shas`)나 줄바꿈을 LF 로 맞춰 잰 값(`screen_shas_lf`, 설계서 3-3) 가운데 하나가 장부와 같으면 맞다.
    """
    comps = _compares_before(data, no, before)
    if not comps:
        return False
    report = Path(str(comps[-1].get("report") or ""))
    if not report.is_absolute():
        report = data.card_dir / report
    if not comps[-1].get("sha") or sha256_file(report) != comps[-1].get("sha"):
        return False
    try:
        body = json.loads(report.read_text(encoding="utf-8"))
        screens, screens_lf = body.get("screen_shas") or {}, body.get("screen_shas_lf") or {}
    except (OSError, ValueError, AttributeError):
        return False
    now, roots = last_shas(data), work_roots(data)

    def same(p: str, sha: str) -> bool:
        rel = rel_path({"path": p}) or ""
        if now.get(rel) in (sha, screens_lf.get(p)):
            return True
        # 다른 창이 같은 파일을 나중에 고쳤으면 장부 지문은 옛것이다 — 지금 파일이 판정 때 찍은 파일과 같으면 맞다(2026-12-18 사장님 「지금 파일 기준」).
        root = roots.get(rel)
        return bool(rel) and root is not None and sha256_file(root / rel) == sha

    return all(same(p, sha) for p, sha in screens.items())


def _cover_status(data: CardData, item: dict[str, Any], verdict: dict | None) -> tuple[str, list]:
    row = item["row"]
    mock = Path(str(row.get("mockup") or ""))
    mock = mock if mock.is_absolute() else data.repo_root / mock
    if not same_text_sha(mock, row.get("sha")):  # 줄바꿈만 다른 것은 바뀐 것이 아니다
        return RECHECK, ["시안 파일이 바뀜"]
    if verdict is None:
        return UNSEEN, []
    if verdict.get("result") != "pass":
        return FAIL, []
    before = int(verdict["n"]) if verdict.get("n") else None
    if not _compares_before(data, item["no"], before):
        return RECHECK, ["판정 전에 비교한 기록이 없음"]
    return (PASS, []) if _report_ok(data, item["no"], before) else (RECHECK, ["비교 보고서 지문이 다름"])


def watch_changed_at(data: CardData, goal_row: dict[str, Any]) -> str:
    """목표 기준의 잣대 파일이 기준을 적은 뒤 고쳐진 마지막 시각(약한 줄도 본다). 없으면 빈 글."""
    watch = goal_row.get("watch") or []
    watch = {rel_path({"path": w}) for w in ([watch] if isinstance(watch, str) else watch)}
    since = str(goal_row.get("t", ""))
    hits = [str(r.get("t", "")) for r in data.edits
            if rel_path(r) in watch and str(r.get("t", "")) >= since]
    return max(hits) if hits else ""


def _goal_status(data: CardData, item: dict[str, Any], judged: list[dict[str, Any]]) -> tuple:
    changed = watch_changed_at(data, item["row"])
    notes = ["잣대가 바뀜"] if changed else []
    verdict = _latest([r for r in judged if r["k"] == "verdict"], item["no"], changed)
    check = _latest([r for r in judged if r["k"] == "goal_check"], item["no"], changed)
    if check and (check.get("result") != "pass" or str(check.get("counterexample") or "").strip()):
        return FAIL, notes + ["목표를 못 재는 경우가 있음"]
    if verdict is None:
        earlier = _latest([r for r in judged if r["k"] == "verdict"], item["no"])
        return (RECHECK if changed and earlier else UNSEEN), notes
    if verdict.get("result") != "pass" or check is None:
        return FAIL, notes
    return PASS, notes


def plain_judged(judged: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """번호로 붙는 판정 줄 — 가상 항목 판정(`auto` 칸)은 뺀다."""
    return [r for r in judged if not r.get("auto")]


def _tamper_after(data: CardData, row: dict[str, Any]) -> bool:
    """`row`(판정 · 승인 줄)가 덮지 못하는 `tamper` 줄이 있나 — 카드 쪽은 `upto` 뒤, gate_log 쪽은 같은 초이거나 뒤."""
    upto = int(row.get("upto") or 0)
    if any(int(r.get("n") or 0) > upto for r in _rows(data, "tamper")):
        return True
    seen = str(row.get("seen") or row.get("t", ""))  # 승인 줄은 답을 받은 때(`seen`), 판정 줄은 적은 때
    return any(str(r.get("t", "")) >= seen for r in data.gate_tampers)  # 같은 초면 연다


def tamper_status(data: CardData, judged: list[dict[str, Any]]) -> str:
    """"셸이 장부를 건드림": 마지막 판정 줄(`auto: tamper`)이 그 뒤 `tamper` 줄 없이 합격이고 장부가 온전할 때만 합격."""
    rows = [r for r in judged if r.get("k") == "verdict" and r.get("auto") == TAMPER]
    if not rows or data.problems or _tamper_after(data, rows[-1]):
        return UNSEEN
    return PASS if rows[-1].get("result") == "pass" else FAIL


def approved(data: CardData, item: dict[str, Any]) -> bool:
    """승인(allow · short) 줄이 이 항목에 붙었나. 번호 줄은 장부 항목에만, `auto: tamper` 줄은 그 가상 항목에만 붙는다.

    tamper 승인 줄은 판정 줄처럼 `upto` 뒤나 같은 초 뒤에 `tamper` 줄이 생기면 다시 연다(사람이 본 뒤의 줄이므로).
    """
    rows = _rows(data, "allow") + _rows(data, "short")
    if item.get("virtual"):
        mine = [r for r in rows if r.get("auto") == TAMPER] if item.get("auto") == TAMPER else []
        return bool(mine) and not _tamper_after(data, mine[-1])
    return any(not r.get("auto") and int(r.get("item") or 0) == item["no"] for r in rows)


def _auto_status(data: CardData, item: dict[str, Any], verdict: dict | None,
                 judged: list[dict[str, Any]]) -> str:
    auto = item["auto"]
    if auto in ("broken", WORDS):
        return UNSEEN  # 판정으로 닫지 않는다 — 장부가 온전해지거나 말씀을 다 갈라야 항목이 빠진다
    if auto == TAMPER:
        return tamper_status(data, judged)
    covers = _rows(data, "cover")
    if auto == "order":
        return PASS if _rows(data, "order") else UNSEEN
    if auto == "goal":
        return PASS if _rows(data, "goal") or covers else UNSEEN
    if auto == "cover":
        if covers:
            return PASS
        if mockup_by_file(data) or not _rows(data, "no-mockup"):
            return UNSEEN
    if verdict is None:
        return UNSEEN
    return PASS if verdict.get("result") == "pass" else FAIL


def item_status(data: CardData, item: dict[str, Any], judged: list[dict[str, Any]]) -> tuple:
    """항목 하나의 (상태, 덧붙일 말 목록)."""
    no = item["no"]
    if approved(data, item):
        return APPROVED, []
    plain = plain_judged(judged)
    if item["kind"] == "clause" and no in changed_numbers(data):
        return CHANGED, ["사장님이 나중 말씀으로 바꾸심"]
    if item["kind"] == "goal":
        return _goal_status(data, item, plain)
    verdict = _latest([r for r in plain if r["k"] == "verdict"], no)
    if item.get("auto"):
        return _auto_status(data, item, verdict, judged), []
    if item["kind"] == "cover":
        return _cover_status(data, item, verdict)
    if verdict is None:
        return UNSEEN, []
    return (PASS if verdict.get("result") == "pass" else FAIL), []


def released_claims(data: CardData, items: list[dict[str, Any]],
                    judged: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """판정 일꾼의 합격이 아직 붙지 않은 총괄 주장(no-mockup · small · already)."""
    verdicts = [r for r in plain_judged(judged) if r["k"] == "verdict" and r.get("result") == "pass"]
    auto_cover = [it["no"] for it in items if it.get("auto") == "cover"]
    out = []
    for row in data.events:
        k, since = row.get("k"), str(row.get("t", ""))
        if k == "no-mockup":
            ok = any(_latest(verdicts, no, since) for no in auto_cover)
            why = row.get("reason")
        elif k == "small":
            ok = any(r["k"] == "new_area" and r.get("file") == row.get("file")
                     and r.get("result") == "pass" and str(r.get("t", "")) > since for r in judged)
            why = f"{row.get('file')} — {row.get('reason')}"
        elif k == "already":
            fors = [int(x) for x in (row.get("for") or [])]
            ok = bool(fors) and all(_latest(verdicts, no, since) for no in fors)
            why = f"{row.get('claim')} (증거 {row.get('evidence')})"
        else:
            continue
        if not ok:
            out.append({"n": row.get("n"), "kind": k, "why": str(why or "")})
    return out
