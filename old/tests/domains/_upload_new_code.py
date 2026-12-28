"""새 화면 코드(frontend/<스위치>/**/*.ts)를 올리기 검사에 넘긴다."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# 모양만 적은 곳은 이름이 나와도 아무것도 보내지 않는다.
_TYPES_ONLY = re.compile(r"^(?:export )?(?:declare global\s*|interface \w+[^{\n]*)\{.*?^\}", re.S | re.M)


def new_ts_sources():
    """(저장소 기준 길, 타입 선언을 뺀 글)."""
    for path in sorted((ROOT / "frontend").rglob("*.ts*")):
        yield path.relative_to(ROOT).as_posix(), _TYPES_ONLY.sub("", path.read_text(encoding="utf-8"))
