"""옛 코드와 새 코드가 함께 있는 작은 저장소. 옮길 표 하나와 장부를 갖췄다."""
from __future__ import annotations

import subprocess
from pathlib import Path

from tests.support.moving_code import FILES, build
from tools.qa import in_step, move_code
from tools.qa.areas import SHARED

FOLDER = "sample"
TABLE = f"{in_step.MOVES}/{FOLDER}/rows.json"
SEEN = f"{in_step.MOVES}/{FOLDER}/{in_step.LEDGER}"


class TwoCodes:
    """파일을 고치고 ``in_step.py`` 를 돌린다."""

    def __init__(self, root: Path, files: dict[str, str] | None = None, table: dict[str, object] | None = None) -> None:
        self.root = root
        made = build(root, files or FILES, table)
        self.write(TABLE, made.read_text(encoding="utf-8"))
        made.unlink()
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        self.git("config", "core.autocrlf", "false")

    def git(self, *words: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *words], check=True, capture_output=True)

    def move(self) -> None:
        """표대로 새 파일을 만들고 장부를 처음 적는다."""
        assert move_code.main([str(self.root / TABLE), "--write"], self.root) == 0
        self.git("add", ".")
        assert self.run("seen", FOLDER, "--area", SHARED) == 0

    def run(self, *words: str) -> int:
        return in_step.main([*words], self.root)

    def read(self, path: str) -> str:
        return (self.root / path).read_bytes().decode("utf-8")

    def write(self, path: str, text: str) -> None:
        where = self.root / path
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_bytes(text.encode("utf-8"))

    def change(self, path: str, before: str, after: str) -> None:
        """파일에서 한 군데를 바꾼다."""
        text = self.read(path)
        assert text.count(before) == 1, f"{path} 에 {before!r} 가 {text.count(before)}번 있다"
        self.write(path, text.replace(before, after))

    def gaps(self) -> list[str]:
        """어긋난 곳의 이름."""
        return [gap.name for gaps in in_step.look(self.root).values() for gap in gaps]
