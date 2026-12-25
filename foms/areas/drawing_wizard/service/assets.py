"""도면 마법사가 저장한 시트 그림을 임시본으로 적는 규칙."""

import re
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.key_safety import split_deletable_keys
from foms.areas.drawing_wizard.service.pending_versions import _clean_pending_sig
from foms.areas.drawing_wizard.service.validate import _MAX_SHEET_NAME_LEN
from foms.services.datetime_kst import now_kst


class SheetLabel(NamedTuple):
    """그림을 저장할 시트. ``sig`` 는 그림 지문이고, 없거나 꼴이 틀리면 비어 있다."""

    sheet_id: str
    name: str
    sig: str | None


def sheet_label(raw_id: str | None, raw_name: str | None, raw_sig: str | None) -> SheetLabel:
    """화면이 보낸 시트 번호 · 이름 · 지문을 저장해도 되는 글로 다듬는다."""
    sheet_id = re.sub(r'[^A-Za-z0-9_-]', '', str(raw_id or ''))[:40] or 'sheet'
    return SheetLabel(sheet_id, str(raw_name or sheet_id)[:_MAX_SHEET_NAME_LEN], _clean_pending_sig(raw_sig))


def _dict_at(holder: dict, name: str) -> dict:
    """``holder[name]`` 을 준다. dict 가 아니면 빈 dict 로 바꿔 넣고 그것을 준다."""
    if not isinstance(holder.get(name), dict):
        holder[name] = {}
    return holder[name]


def put_pending(db: Session, order_id: int, sd: dict, sheet: SheetLabel, key: str, filename: str) -> list[str]:
    """시트의 임시본을 새 그림으로 바꿔 적고, 커밋한 뒤에 지워도 되는 옛 그림의 자리를 준다."""
    pending = _dict_at(_dict_at(sd, 'drawing_wizard'), 'pending')
    old_entry = pending.get(sheet.sheet_id)
    old_key = old_entry.get('key') if isinstance(old_entry, dict) else None
    pending[sheet.sheet_id] = {
        'key': key,
        'filename': filename,
        'at': now_kst().strftime('%Y-%m-%d %H:%M'),
        'sheet_name': sheet.name,
    }
    if sheet.sig:
        pending[sheet.sheet_id]['sig'] = sheet.sig
    return _deletable_after(db, order_id, sd, [old_key] if old_key and old_key != key else [])


def _deletable_after(db: Session, order_id: int, sd_after: dict, keys: list[Any] | None) -> list[str]:
    """커밋한 뒤 지우려는 파일 가운데 지워도 되는 것만 남긴다. 전달본이나 지난 판이 쓰는 파일은 뺀다."""
    cands = [k for k in (keys or []) if isinstance(k, str) and k]
    if not cands:
        return []
    deletable, _retained = split_deletable_keys(db, order_id, sd_after, cands, scope='drawing')
    return [k for k in cands if k in deletable]
