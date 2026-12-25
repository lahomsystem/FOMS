"""보내기 전 임시본을 읽고, 보낼 때 시트의 지난 판을 남기는 규칙."""

import io
import json
import logging
import re
from typing import Any

from werkzeug.datastructures import FileStorage

from foms.areas.drawing_as.service.drawing import current_round as current_as_round
from foms.areas.drawing_as.service.drawing_run import run_transfer
from foms.areas.drawing_base.service.transfer import clean_sheet_id, clean_sheet_sig
from foms.areas.drawing_wizard.service.common import _load_structured_data
from foms.core.files import get_storage
from foms.services.datetime_kst import now_kst

logger = logging.getLogger(__name__)

# 주문마다 남겨 두는 지난 판의 수. 넘으면 오래된 것부터 뺀다.
_MAX_VERSIONS = 30


def _versions_prefix(order_id: int) -> str:
    """그 주문의 지난 판을 두는 저장소 폴더. 끝에 ``/`` 가 붙는다. 다른 주문의 파일을 막을 때도 쓴다."""
    return f"orders/{order_id}/drawing_wizard/versions/"


_PENDING_SIG_RE = re.compile(r'^v\d{1,2}:[0-9a-z.]{1,32}$')


def _clean_pending_sig(raw) -> str | None:
    """[저장] 때 브라우저가 보낸 그림 지문(``'v1:' + sheetSig``)을 형식만 보고 받는다.

    다시 연 마법사가 전달본이 '예전 것'인지 정확히 가리는 기준일 뿐이라 틀리면 거절하지 않고 버린다.
    """
    s = str(raw or '').strip()
    return s if _PENDING_SIG_RE.match(s) else None


def _pending_list(sd: dict) -> list[dict]:
    """``sd['drawing_wizard']['pending']`` (dict) → 목록 [{sheet_id, key, filename, at, sheet_name, sig?}].

    파일 자리가 비었거나 꼴이 틀린 항목은 건너뛴다. 넣은 차례를 그대로 지킨다.
    ``sig`` 는 [저장] 때 그림 지문이 있을 때만 싣는다(형식이 틀린 옛 값은 뺀다).
    """
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    pending = dw.get('pending') if isinstance(dw, dict) else None
    out = []
    if isinstance(pending, dict):
        for sheet_id, entry in pending.items():
            if not isinstance(entry, dict):
                continue
            key = (entry.get('key') or '').strip()
            if not key:
                continue
            out.append({
                'sheet_id': sheet_id,
                'key': key,
                'filename': entry.get('filename') or key.rsplit('/', 1)[-1],
                'at': entry.get('at') or '',
                'sheet_name': entry.get('sheet_name') or sheet_id,
            })
            sig = _clean_pending_sig(entry.get('sig'))
            if sig:
                out[-1]['sig'] = sig
    return out


def _alive_pending_list(sd: dict) -> list[dict]:
    """``_pending_list`` 에서 지금 마법사에 남아 있는 시트의 것만 남긴다.

    탭 ×로 지운 시트의 대기 그림이 ``pending`` 에 남아 작업실 전달에 다시 실렸다.
    ``sheets`` 가 목록이 아니면(옛 자료) 거르지 않고 그대로 돌려준다.
    """
    items = _pending_list(sd)
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    sheets = dw.get('sheets') if isinstance(dw, dict) else None
    if not isinstance(sheets, list):
        return items
    alive = {sh.get('id') for sh in sheets if isinstance(sh, dict)}
    return [p for p in items if p['sheet_id'] in alive]


def _append_sheet_version(storage, order_id: int, sheet: dict, sheet_id: str,
                          sheet_name: str, versions: list, current_user,
                          stale_keys: list | None = None) -> int | None:
    """시트 한 장을 지난 판 파일로 올리고 ``versions`` 목록 끝에 적는다. 새 판 번호를 준다.

    파일을 올리지 못하면 목록을 건드리지 않고 ``None`` 을 준다. 30개를 넘으면 오래된 것부터 목록에서 뺀다.
    뺀 판의 파일은 ``stale_keys`` 를 주면 거기에 모아 부르는 쪽이 커밋한 뒤 지운다. 먼저 지우면 저장이
    취소됐을 때 목록에는 남았는데 파일만 사라진다. ``stale_keys`` 를 주지 않으면 바로 지운다.
    """
    next_v = max([p.get('v', 0) for p in versions if isinstance(p, dict)], default=0) + 1
    payload = json.dumps(sheet, ensure_ascii=False).encode('utf-8')
    filename = f"v{next_v}_{sheet_id}.json"
    file_obj = FileStorage(stream=io.BytesIO(payload), filename=filename)
    result = storage.upload_file(file_obj, filename, _versions_prefix(order_id).rstrip('/'))
    if not result.get('success'):
        return None
    versions.append({
        'v': next_v,
        'sheet_id': sheet_id,
        'sheet_name': sheet_name,
        'key': result.get('key'),
        'at': now_kst().strftime('%Y-%m-%d %H:%M'),
        'by_name': current_user.name if current_user else '',
    })
    while len(versions) > _MAX_VERSIONS:
        stale = versions.pop(0)
        stale_key = stale.get('key') if isinstance(stale, dict) else None
        if not stale_key:
            continue
        if stale_keys is not None:
            stale_keys.append(stale_key)
        else:
            delete_stale_version_files([stale_key], storage)
    return next_v


def delete_stale_version_files(keys, storage=None) -> None:
    """목록에서 빠진 지난 판 파일을 저장소에서 지운다. 못 지우면 기록만 남긴다."""
    if not keys:
        return
    storage = storage or get_storage()
    for stale_key in keys:
        try:
            storage.delete_file(stale_key)
        except Exception as del_err:  # noqa: BLE001 — 옛 판 파일을 못 지워도 저장 결과는 그대로다
            logger.warning("version-snapshot stale delete failed (%s): %s", stale_key, del_err,
                           exc_info=True)


def _clear_pending(dw: dict[str, Any], sheet_ids: list | None) -> None:
    """보낸 시트를 임시본에서 뺀다. ``sheet_ids`` 가 None 이면 모두 비운다."""
    pending_map = dw.get('pending')
    if sheet_ids is None or not isinstance(pending_map, dict):
        dw['pending'] = {}
        return
    for sid in sheet_ids:
        pending_map.pop(str(sid), None)
        pending_map.pop(sid, None)


def stage_pending_snapshot(sd: dict, order_id, current_user, sheet_ids=None,
                           stale_keys: list | None = None) -> int:
    """보내는 시트의 지난 판을 남기고 임시본에서 빼는 일을 주문 문서 ``sd`` 에 담는다. 커밋은 하지 않는다.

    도면 보내기가 주문을 잠근 채 저장하기 바로 전에 부른다. 그래서 지난 판과 보내기가 한 번에 저장된다.
    보내기를 저장한 뒤 따로 하면, 그 사이 다른 사람이 저장한 수정 요청이나 주문 내용을 덮어쓴다.

    Args:
        sd: 고칠 주문 문서. 잠근 주문에서 베낀 것이다.
        order_id: 주문 번호.
        current_user: 보내는 사람. 지난 판에 이름을 적는다.
        sheet_ids: 보내는 시트 번호들. None 이면 임시본 전부다.
        stale_keys: 30개를 넘어 빠진 지난 판의 파일 자리를 모을 목록. 커밋한 뒤
            :func:`delete_stale_version_files` 로 지운다.

    Returns:
        지난 판을 남길 임시본의 수.
    """
    dw = sd.get('drawing_wizard')
    if not isinstance(dw, dict):
        dw = {}
    sheets_by_id = {s['id']: s for s in (dw.get('sheets') or [])
                    if isinstance(s, dict) and isinstance(s.get('id'), str)}
    versions = dw.get('versions')
    if not isinstance(versions, list):
        versions = []

    pending_items = _pending_list(sd)
    if sheet_ids is not None:
        wanted = {str(sid) for sid in sheet_ids}
        pending_items = [p for p in pending_items if p['sheet_id'] in wanted]

    storage = get_storage()
    for item in pending_items:
        sheet = sheets_by_id.get(item['sheet_id'])
        if sheet is not None:
            _append_sheet_version(
                storage, order_id, sheet, item['sheet_id'], item['sheet_name'],
                versions, current_user, stale_keys=stale_keys,
            )
    dw['versions'] = versions
    _clear_pending(dw, sheet_ids)
    sd['drawing_wizard'] = dw
    return len(pending_items)


def _current_sigs(sd: dict) -> list[dict]:
    """지금 전달본의 시트별 그림 지문 [{sheet_id, sig}] — 지문이 없는 옛 전달본은 ``sig`` 가 ``None``.

    저장 창이 [저장] 하고 보낼 때, 전달본과 달라진 다른 시트를 다시 그려 함께 보내려고 본다.
    시트 id 가 없는 항목은 뺀다.
    """
    out = []
    for f in (sd.get('drawing_current_files') or []) if isinstance(sd, dict) else []:
        if not isinstance(f, dict):
            continue
        sid = clean_sheet_id(f.get('sheet_id'))
        if sid:
            out.append({'sheet_id': sid, 'sig': clean_sheet_sig(f.get('sig')) or None})
    return out


def transfer_pending_as(db, order, current_user, note: str, *, if_match: str | None,
                        idempotency_key: str | None) -> tuple[dict[str, Any], int]:
    """시공이 끝난 주문의 [저장] 창 보내기 → AS 도면 보내기(``drawing_run.run_transfer``).

    작업실에서 한꺼번에 보낼 때와 마법사 [저장] 창에서 도면을 보낼 때 함께 쓴다.

    Returns:
        ``(답, 상태 번호)``. 답은 최종 도면을 보낼 때와 같은 꼴이라 화면이 나눠 읽지 않아도 된다.
    """
    db.rollback()  # 처음 읽을 때 건 잠금을 푼다. AS 도면 보내기가 다시 잠근다
    if current_as_round(_load_structured_data(order)) is None:
        return {'success': False, 'error': 'NO_OPEN_ROUND',
                'message': '시공이 끝난 주문이에요. 실행판에서 [AS 도면 시작]을 먼저 눌러 주세요.'}, 400
    result, err = run_transfer(order.id, current_user, note, if_match=if_match, idempotency_key=idempotency_key)
    if err:
        return {'success': False, 'error': err.code or 'AS_TRANSFER_FAILED',
                'message': err.message or 'AS 도면을 보내지 못했어요.'}, err.status
    count = int(result.get('sent') or 0)
    return {'success': True, 'data': {
        'count': count, 'as_drawing': True,
        'message': f'AS 도면 {count}장을 보냈어요. 영업 담당과 AS 담당이 확인해요.',
    }}, 200
