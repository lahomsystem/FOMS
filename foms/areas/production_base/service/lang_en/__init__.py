"""영어 낱말 표 열다섯을 화면 글(``WORDS``)과 스크립트 글(``SCRIPT``) 두 표로 합친다."""

from __future__ import annotations

from typing import Mapping

from foms.areas.production_base.service.lang_en import (
    alarm,
    board,
    changes,
    common,
    date,
    defects,
    find,
    materials,
    materials_stats,
    packing,
    pc,
    remake,
    reply,
    sheet,
    steps,
)

Entry = str | tuple[str, str]


def _joined(*tables: Mapping[str, Entry]) -> dict[str, Entry]:
    """표를 적은 차례로 합친다. 같은 열쇠가 또 나오면 앞의 값을 남긴다."""
    out: dict[str, Entry] = {}
    for table in tables:
        for key, value in table.items():
            out.setdefault(key, value)
    return out


WORDS = _joined(
    alarm.WORDS,
    board.WORDS,
    changes.WORDS,
    common.WORDS,
    date.WORDS,
    defects.WORDS,
    find.WORDS,
    materials.WORDS,
    materials_stats.WORDS,
    packing.WORDS,
    pc.WORDS,
    remake.WORDS,
    reply.WORDS,
    sheet.WORDS,
    steps.WORDS,
)
SCRIPT = _joined(
    changes.SCRIPT,
    common.SCRIPT,
    date.SCRIPT,
    defects.SCRIPT,
    find.SCRIPT,
    materials.SCRIPT,
    materials_stats.SCRIPT,
    remake.SCRIPT,
    sheet.SCRIPT,
    steps.SCRIPT,
)
