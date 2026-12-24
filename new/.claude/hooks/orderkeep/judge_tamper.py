"""가상 항목 "셸이 장부를 건드림"(`tamper`)의 판정을 카드에 적는 길(설계서 [E1] 조건 5, 12-13 사장님 결정).

장부는 덧붙이기만 되므로 `tamper` 줄은 지울 수 없다. 그래서 판정 일꾼이 "진짜 장부는 온전하다"고 보고 합격을
주면 그 합격을 적어 항목을 닫는다. 다만 일꾼 말만 믿지 않는다 — 훅이 적기 직전에 그 카드 장부(카드 폴더의
장부와 카드에 붙은 창 장부)가 온전한지 스스로 다시 잰다. 깨졌으면 합격 줄은 적지 않는다(불합격은 적는다).

- 번호와 범위는 판정을 **부를 때** 정한다: [C] 가 `judge_call` 줄에 그때의 `tamper` 항목 번호(`tamper_no`)와
  마지막 `tamper` 줄 번호(`tamper_upto`)를 적는다(`call_fields`). 두 칸이 없는 옛 호출이면 이 항목은 판정을 받지 않는다.
- 보고의 번호가 `tamper_no` 와 같을 때만 이 항목의 판정으로 본다. 부른 뒤 항목이 늘어 그 번호가 지금 장부 항목이
  됐으면 그 줄은 빼고(`Refused`, 까닭 `moved`) 엉뚱한 항목에 적지 않는다.
- 적는 판정 줄에는 `auto: "tamper"` 와 `upto`(= `tamper_upto`)를 붙인다. 읽는 쪽(`task_card_state_items.tamper_status`)은
  번호가 아니라 이 칸으로 붙이고, `upto` 뒤에 `tamper` 줄이 있으면(판정하는 동안 생긴 줄 포함) 항목을 연 채로 둔다.
- 합격은 `upto` 안의 `tamper` 줄이 모두 장부가 아닌 기록 파일(예 `_log/hook_ms.jsonl`)을 가리킬 때만 적는다. 진짜
  장부(`order_ledger_checks.is_ledger_rel`)나 비교 보고서 폴더(`<카드>/compare/…`)를 가리킨 줄이 하나라도 있으면
  적지 않는다 — 장부와 끝 표시를 함께 지우면 사슬은 온전하게 나오므로, 사슬 검사만으로는 없어지거나 줄어든 장부가
  온전하다고 증명할 수 없다(총괄 결정). 카드 장부가 깨진 동안 생겨 `_log/gate_log.jsonl` 로 간 이 카드의 `tamper`
  줄(`edits_bash.watch_ledgers`)도 같이 본다 — 그쪽은 카드 줄 번호가 없어 `upto` 와 상관없이 본다. 그 기록이 깨져
  있으면(다시 불러도 안 풀린다) 합격을 적지 않는다(`gate`). 판정으로 못 닫는 항목은 사람이 확인한 뒤
  `task_card.py short <번호> --pick …` 로 뺀다(`task_card_items._tamper_fields`).
- 판정하는 사이 `tamper` 줄이 새로 생기면 합격은 적되 항목은 열린 채 남는다. 알림에 그 까닭(`reopened`)을 붙인다.
- "장부가 깨짐"(`broken`)은 여기서 열지 않는다 — 판정으로 닫지 못하고 장부가 온전해져야 빠진다.
- `call_fields()` · `context()` 는 장부를 읽으므로 잠금 밖에서 부른다. `split()` · `mark()` 는 받은 줄만 쓰는 순수 함수다.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
from task_card_state import virtual_offsets  # noqa: E402
from task_card_state_items import TAMPER, build_items  # noqa: E402
from task_card_state_load import load_card  # noqa: E402

READ_ERRORS = (ol.LedgerError, OSError, TimeoutError, ValueError)
_ITEM = "'셸이 장부를 건드림' 항목({nos})"
_SHORT = ("사람이 장부를 직접 확인한 뒤, 사장님 승인(줄여서 하기)을 받으면 이 항목을 빼고 카드를 닫을 수 있습니다 — "
          "물음에 `[카드 <카드> #<번호>]` 표지를 달아 받은 답으로 "
          "`python tools/harness/task_card.py short <번호> --pick <답 번호>` 를 부릅니다.")
NOTES = {
    "unread": "장부를 읽지 못해 " + _ITEM + "의 합격은 적지 않았습니다. 잠시 뒤 판정 일꾼을 다시 불러 주세요.",
    "broken": ("장부가 온전하지 않아 " + _ITEM + "의 합격은 적지 않았습니다. "
               "`python tools/harness/task_card_read.py status --card <카드> --json` 의 `broken` 칸과 "
               "`python tools/harness/order_ledger.py verify <카드>` 로 깨진 장부를 확인하세요."),
    "gate": ("카드 장부가 깨졌을 때 대신 적어 두는 기록(`_log/gate_log.jsonl`)이 깨졌습니다. 그래서 " + _ITEM
             + "은 판정으로 닫을 수 없습니다. 이 기록은 덧붙이기만 하므로 판정 일꾼을 다시 불러도 그대로입니다. " + _SHORT
             + " 답을 받은 뒤에 이 기록이 또 바뀌면 항목이 다시 열립니다."),
    "ledger": ("진짜 장부나 비교 보고서를 건드린 줄이 있어 " + _ITEM + "은 판정으로 닫을 수 없습니다 — 사람이 직접 "
               "확인해야 합니다. " + _SHORT),
    "moved": ("판정을 부른 뒤 항목이 늘어, 부를 때 '셸이 장부를 건드림'이던 번호({nos})가 지금은 다른 항목입니다. "
              "그 번호의 판정은 적지 않았으니 판정 일꾼을 다시 불러 주세요."),
    "reopened": ("판정하는 사이 '셸이 장부를 건드림' 줄이 새로 생겨, " + _ITEM + "은 합격을 적었어도 열린 채 남았습니다. "
                 "새 줄을 확인한 뒤 판정 일꾼을 다시 불러 주세요."),
}
KEPT = ("reopened",)  # 판정 줄은 적었고 알림만 붙이는 까닭 — 뺀 항목 번호로 세지 않는다


class Refused(int):
    """합격(또는 판정)을 적지 않은 항목 번호와 그 까닭(`NOTES` 의 열쇠). `dropped` 목록에 함께 담겨 알림 글만 따로 만든다."""

    why: str

    def __new__(cls, no: int, why: str = "broken") -> Refused:
        obj = super().__new__(cls, no)
        obj.why = why
        return obj


def _tamper_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in events if r.get("k") == "tamper"]


def call_fields(card: str, repo_root: Path | None = None) -> dict[str, int]:
    """판정을 부를 때 `judge_call` 줄에 덧붙일 칸 — `tamper` 가상 항목 번호와 그때까지의 마지막 `tamper` 줄 번호.

    `last_no`(부를 때의 마지막 장부 항목 번호)는 늘 넣는다 — 부른 뒤 생긴 항목은 판정 일꾼이 보지 못했으므로
    그 번호의 판정을 적지 않는다(`judge_plan._plan`). `tamper` 항목이 없으면 `last_no` 만. 장부를 못 읽으면 예외가 그대로 올라간다(부르는 쪽이 고장 줄을 남긴다).
    """
    data = load_card(card, repo_root)
    offset = virtual_offsets(data).get(TAMPER)
    last = max((it["no"] for it in build_items(data)), default=0)
    if offset is None:
        return {"last_no": last}
    upto = max((int(r.get("n") or 0) for r in _tamper_rows(data.events)), default=0)
    return {"tamper_no": last + int(offset), "tamper_upto": upto, "last_no": last}


def _touched_ledger(events: list[dict[str, Any]], upto: int | None) -> bool:
    """`upto` 안(None 이면 모두)의 `tamper` 줄 가운데 진짜 장부(이름 표에 있거나 끝 표시가 있는 `.jsonl`)나
    비교 보고서 폴더(`<카드>/compare/…`)를 가리킨 줄이 있나."""
    root = ol.tasks_root()
    for r in _tamper_rows(events):
        rel = str(r.get("file") or "")
        if upto is not None and int(r.get("n") or 0) > upto:
            continue
        if "/compare/" in f"/{rel}" or chk.is_ledger_rel(rel, ol.head_path(root / rel).is_file()):
            return True
    return False


def _gate_rows(card: str) -> tuple[list[dict[str, Any]], bool]:
    """(카드 장부를 못 써서 `_log/gate_log.jsonl` 로 간 이 카드의 줄, 그 기록이 깨졌나). 잠금을 못 잡으면 예외."""
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    if not path.is_file():
        return [], False
    rows, problems = ol.read_checked(path)
    return [r for r in rows if r.get("card") == card], bool(problems)


def context(card: str, call: dict[str, Any]) -> dict[str, Any] | None:
    """잠금 밖에서 잰다: 부를 때의 번호 · 범위와, 합격을 적으면 안 되는 까닭(`refuse`, 없으면 None).

    `judge_call` 에 `tamper_no` 가 없으면(옛 호출이거나 그때 이 항목이 없었다) None — 카드를 다시 읽지 않는다.
    """
    no, upto = call.get("tamper_no"), call.get("tamper_upto")
    if not isinstance(no, int) or not isinstance(upto, int):
        return None
    try:
        data = load_card(card)
        broken = bool(data.problems or chk.verify(card))
        gate, gate_broken = _gate_rows(card)
        touched = _touched_ledger(data.events, upto) or _touched_ledger(gate, None)
    except READ_ERRORS:
        return {"no": no, "upto": upto, "refuse": "unread"}
    refuse = "broken" if broken else "gate" if gate_broken else "ledger" if touched else None
    return {"no": no, "upto": upto, "refuse": refuse}


def split(items: list[dict[str, Any]], ctx: dict[str, Any] | None) -> tuple[int | None, int | None]:
    """잠금 안에서 읽은 항목으로 (지금도 이 항목인 번호, 부른 뒤 다른 항목이 된 번호). 해당 없으면 None."""
    if not ctx:
        return None, None
    no = int(ctx["no"])
    moved = no in {it["no"] for it in items}  # 장부 항목은 가상 항목보다 앞 번호다 — 그 번호를 장부 항목이 차지했다
    return (None, no) if moved else (no, None)


def mark(plan: list[tuple[str, dict]], ctx: dict[str, Any] | None, items: list[dict[str, Any]],
         dropped: list[int] | None, rows: list[dict[str, Any]] = ()) -> list[tuple[str, dict]]:
    """`tamper` 항목 판정 줄에 `auto` · `upto` 를 붙인다. 적으면 안 되는 줄은 빼고 `Refused` 번호를 남긴다.

    부른 뒤 다른 항목이 된 번호의 줄은 결과와 상관없이 뺀다. 그 밖에 까닭(`refuse`)이 있으면 합격 줄만 뺀다.
    적는 합격 줄의 `upto` 뒤에 `rows`(잠금 안에서 읽은 카드 줄)의 `tamper` 줄이 있으면 `Refused(…, "reopened")` 로 알린다.
    """
    last = max((int(r.get("n") or 0) for r in _tamper_rows(list(rows))), default=0)
    no, moved = split(items, ctx)
    if no is None and moved is None:
        return plan
    out = []
    for kind, fields in plan:
        item = fields.get("item") if kind == "verdict" else None
        if item is None or item not in (no, moved):
            out.append((kind, fields))
        elif item == moved or (fields.get("result") == "pass" and ctx and ctx.get("refuse")):
            if dropped is not None:
                dropped.append(Refused(item, "moved" if item == moved else str(ctx["refuse"])))
        else:
            out.append((kind, {**fields, "auto": TAMPER, "upto": int(ctx["upto"])}))
            if fields.get("result") == "pass" and last > int(ctx["upto"]) and dropped is not None:
                dropped.append(Refused(item, "reopened"))
    return out


def notes(refused: list[Refused]) -> list[str]:
    """`Refused` 번호들을 까닭별로 묶은 알림 문장들(`NOTES` 차례)."""
    out = []
    for why, text in NOTES.items():
        nos = sorted({int(n) for n in refused if n.why == why})
        if nos:
            out.append(text.format(nos=", ".join(f"#{n}" for n in nos)))
    return out
