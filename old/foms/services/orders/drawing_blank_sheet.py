"""빈 도면 시트 판정 — 그림이 없는 시트는 공장 · 영업에 보내지 않는다.

설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md. JS 짝은 ``static/js/drawing/blank-sheet.js`` 이고,
두 쪽이 같은 사례 파일(``tests/fixtures/blank_sheet_cases.json``)로 함께 시험받는다.

빈 시트 = ``objects`` 가 목록이 아니거나 비었거나, 모든 object 가 글(``type == 'text'``)이고 앞뒤 공백 ·
줄바꿈을 지운 글이 자리표(``PRESET_TEXTS``) 가운데 하나인 시트. 제목 칸(``form``)은 보지 않는다.
"""
from __future__ import annotations

import json
from typing import Any, Iterable

# wizard.js PRESETS 의 값과 같아야 한다(tests/domains/test_blank_sheet_pair.py 가 대조).
PRESET_TEXTS: tuple[str, ...] = ('[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]')

# JS blank-sheet.js 의 EDGE 정규식과 같은 글자.
_EDGE_CHARS = ' \t\r\n\u00a0\u3000\ufeff'


def _is_preset_text(obj: Any) -> bool:
    if not isinstance(obj, dict) or obj.get('type') != 'text':
        return False
    text = obj.get('text')
    return isinstance(text, str) and text.strip(_EDGE_CHARS) in PRESET_TEXTS


def is_blank_sheet(sheet: Any) -> bool:
    """그림이 없는 빈 시트인가. 시트(dict)가 아닌 값은 빈 시트로 보지 않는다(안전 쪽)."""
    if not isinstance(sheet, dict):
        return False
    objects = sheet.get('objects')
    if not isinstance(objects, list) or not objects:
        return True
    return all(_is_preset_text(o) for o in objects)


def blank_sheet_ids(sd: Any, sheet_ids: Iterable[Any]) -> set[str]:
    """``sd['drawing_wizard']['sheets']`` 에서 ``sheet_ids`` 에 든 시트 가운데 빈 시트의 id 집합.

    시트를 못 찾으면(지운 시트 · 옛 자료 · 시트 목록이 없음) 넣지 않는다 — 모르면 빼지 않는다.
    """
    if isinstance(sd, str):   # 옛 자료는 문자열로 들어 있다
        try:
            sd = json.loads(sd)
        except (ValueError, TypeError):
            return set()
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    sheets = dw.get('sheets') if isinstance(dw, dict) else None
    if not isinstance(sheets, list):
        return set()
    wanted = {str(x) for x in sheet_ids}
    return {
        str(s['id']) for s in sheets
        if isinstance(s, dict) and s.get('id') is not None and str(s['id']) in wanted and is_blank_sheet(s)
    }


NO_SHEET_TO_SEND_MESSAGE = '보낼 도면이 없어요. 그림이 없는 시트는 보내지 않아요.'
