"""옮기는 도구와 견주는 도구를 시험할 작은 저장소. 임시 폴더에 만든다."""
from __future__ import annotations

import json
from pathlib import Path

OLD = "foms/old.py"
NEW = "foms/areas/sample/service.py"
QUERIES = "foms/areas/sample/queries.py"

#: 옛 코드 한 벌. 함수마다 도구가 틀리기 쉬운 것을 하나씩 넣었다.
FILES = {
    "foms/helpers.py": "def won(n):\n    return f'{n:,}원'\n\n\ndef dollar(n):\n    return f'{n:,}달러'\n",
    "foms/again.py": "from foms.helpers import won\n",
    "foms/rules.py": "def checked(limit):\n    return lambda f: f\n",
    OLD: '''"""옛 파일."""
import json
from functools import lru_cache

from foms.again import won
from foms.rules import checked

#: 한 번에 보일 주문 수
LIMIT = 30


# 위에 붙은 주석도 따라온다
@checked(3)
def many(count, least=1):
    """많은가."""
    return count >= least and count < LIMIT


@lru_cache
def label(price):
    # 원 단위로 적는다
    return won(price) + " 받음"


def saved(row):
    from foms.helpers import dollar
    return json.dumps([label(row), dollar(row)])
''',
}
MOVES = {NEW: {"about": "표본의 셈.", "from": [f"{OLD}:*"]}}


def build(root: Path, files: dict[str, str] | None = None, table: dict[str, object] | None = None, ending: str = "\n") -> Path:
    """작은 저장소와 표를 만들고 표의 경로를 준다."""
    for name, text in (FILES if files is None else files).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.replace("\n", ending).encode("utf-8"))
    where = root / "table.json"
    where.write_text(json.dumps({"moves": MOVES, **(table or {})}, ensure_ascii=False), encoding="utf-8")
    return where
