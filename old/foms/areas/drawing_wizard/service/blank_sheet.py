"""그림이 없는 빈 도면 시트를 가리는 규칙."""

from __future__ import annotations

import json
from typing import Any, Iterable

#: 새 시트에 저절로 놓이는 글. 화면(wizard.js 의 PRESETS)과 같아야 하고, 시험(test_blank_sheet_pair)이 견준다.
PRESET_TEXTS: tuple[str, ...] = ('[SR]', '[EP]', '[DOOR]', '[옷봉]', '[마이다]')

#: 글의 앞뒤에서 떼는 빈칸들. 화면(blank-sheet.js 의 EDGE)과 같은 글자다.
_EDGE_CHARS = ' \t\r\n\u00a0\u3000\ufeff'


def _is_preset_text(obj: Any) -> bool:
    """저절로 놓이는 글을 손대지 않고 둔 것인지."""
    if not isinstance(obj, dict) or obj.get('type') != 'text':
        return False
    text = obj.get('text')
    return isinstance(text, str) and text.strip(_EDGE_CHARS) in PRESET_TEXTS


def is_blank_sheet(sheet: Any) -> bool:
    """그림이 없는 빈 시트인가. 시트의 꼴이 아닌 값은 빈 시트로 보지 않는다."""
    if not isinstance(sheet, dict):
        return False
    objects = sheet.get('objects')
    if not isinstance(objects, list) or not objects:
        return True
    return all(_is_preset_text(o) for o in objects)


def blank_sheet_ids(sd: Any, sheet_ids: Iterable[Any]) -> set[str]:
    """주문 문서 ``sd`` 의 시트 가운데 ``sheet_ids`` 에 들어 있고 그림이 없는 것의 번호.

    지웠거나 옛 자료라 시트를 찾을 수 없으면 넣지 않는다. 비었는지 알 수 없는 시트의 도면이 빠지면 안 된다.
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


#: 빈 시트를 빼고 나니 보낼 도면이 없을 때 보일 글.
NO_SHEET_TO_SEND_MESSAGE = '보낼 도면이 없어요. 그림이 없는 시트는 보내지 않아요.'
