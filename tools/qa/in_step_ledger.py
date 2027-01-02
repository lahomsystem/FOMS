"""새 코드가 옛 코드의 어느 모습을 따라 만든 것인지 적어 두는 장부(``tools/qa/moves/<구역>/seen.json``)를 읽고 쓴다.

사람이 손으로 고치지 않는다. ``in_step.py seen`` 과 ``copy`` 가 쓴다.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

MOVES = "tools/qa/moves"
LEDGER = "seen.json"
#: 표와 같은 폴더에 있지만 옮길 표가 아닌 파일의 이름 끝. borrowed.json 은 clean_area.py 가, by_hand.json 은 moved_same.py 가 읽는다.
NOT_TABLES = (LEDGER, "borrowed.json", ".by_hand.json")
#: 구역이 아닌 폴더의 장부에 적는 구역 이름. 표에 적힌 것만 본다.
NO_AREA = "없음"
#: 이 깊이까지는 하나에 한 줄씩 적는다. 두 사람이 다른 것을 고쳤을 때 병합이 부딪히지 않는다.
OPEN_DEPTH = 3


class LedgerError(ValueError):
    """장부를 읽지 못했다."""


@dataclass
class Seen:
    """옛것과 새것 한 짝을 견준 결과.

    Attributes:
        old, new: 뜻 지문. 새 코드에 아직 없는 이름이면 ``new`` 가 빈 글이다.
        verdict: same_code.py 와 same_script.mjs 의 판정.
        calls: 부르는 것 가운데 같다고 증명되지 않은 것 → 그것을 이루는 짝(짝지을 수 없으면 빈 글).
        dropped: 옮길 때 떼어 낸 데코레이터.
        beside: 표에는 없지만 표의 함수가 부르는 짝.
    """

    old: str
    new: str
    verdict: str
    calls: dict[str, str] = field(default_factory=dict)
    dropped: str = ""
    beside: bool = False


@dataclass
class SeenTable:
    """옮길 표 하나를 견준 결과.

    Attributes:
        text: 표의 글 지문.
        reads: 견줄 때 읽은 파일의 글 지문. 모두 그대로면 다시 견주지 않는다.
        pairs: ``옛 파일:이름 → 새 파일:이름`` 마다의 결과.
        rest: 옛 스크립트에서 표로 옮기지 않은 나머지 글의 지문.
    """

    text: str
    reads: dict[str, str] = field(default_factory=dict)
    pairs: dict[str, Seen] = field(default_factory=dict)
    rest: dict[str, str] = field(default_factory=dict)


@dataclass
class Ledger:
    """구역 하나의 장부.

    Attributes:
        area: ``areas.py`` 에 적힌 구역 이름이나 ``NO_AREA``.
        files: 구역의 옛 파일 → [글 지문, 표에 없는 부분의 뜻 지문, 그때 표에 있던 이름 …]. 모두 표에 있으면 뜻 지문이 비어 있다.
        styles: 일부러 새 CSS 에 두지 않은 규칙. 옛 CSS → ``조건|고르개`` → 선언의 지문.
    """

    area: str
    files: dict[str, list[str]] = field(default_factory=dict)
    tables: dict[str, SeenTable] = field(default_factory=dict)
    styles: dict[str, dict[str, list[str]]] = field(default_factory=dict)


def read_ledger(path: Path) -> Ledger:
    """장부를 읽는다.

    Raises:
        LedgerError: 깨졌거나 모르는 칸이 있다.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        tables = {name: SeenTable(**{**table, "pairs": {pair: Seen(**seen) for pair, seen in table["pairs"].items()}})
                  for name, table in data["tables"].items()}
        return Ledger(data["area"], data["files"], tables, data.get("styles", {}))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        raise LedgerError(f"장부를 읽지 못했습니다: {path} ({err!r})") from err


def write_ledger(path: Path, ledger: Ledger) -> None:
    """장부를 쓴다. 차례를 늘 같게 해서 바뀐 줄만 달라진다."""
    data = asdict(ledger)
    for table in data["tables"].values():
        table["pairs"] = {pair: {key: value for key, value in seen.items() if value or key == "new"} for pair, seen in table["pairs"].items()}
    if not data["styles"]:
        del data["styles"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_laid(data, 0) + "\n", encoding="utf-8", newline="\n")


def _laid(value: object, depth: int) -> str:
    if not isinstance(value, dict) or not value or depth > OPEN_DEPTH:
        return json.dumps(value, ensure_ascii=False)
    items = value.items() if depth == 0 else sorted(value.items())
    pad = " " * (depth + 1)
    return "{\n" + ",\n".join(f"{pad}{json.dumps(key, ensure_ascii=False)}: {_laid(part, depth + 1)}" for key, part in items) + f"\n{pad[1:]}}}"
