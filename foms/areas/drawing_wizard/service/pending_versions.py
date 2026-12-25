"""도면 마법사의 규칙."""

import io
import json
import logging
import re

from flask import jsonify
from werkzeug.datastructures import FileStorage

from foms.areas.drawing_as.routes.drawing import run_as_transfer
from foms.areas.drawing_as.service.drawing import current_round as current_as_round
from foms.areas.drawing_base.service.transfer import clean_sheet_id, clean_sheet_sig
from foms.areas.drawing_wizard.service.common import _load_structured_data
from foms.core.files import get_storage
from foms.services.datetime_kst import now_kst

logger = logging.getLogger(__name__)

# 버전 이력 — 전달 시점 시트 상태 스냅샷 포인터 최대 보관 수(초과 시 오래된 것부터 제거).
_MAX_VERSIONS = 30


def _versions_prefix(order_id: int) -> str:
    """주문별 버전 스냅샷 R2 접두사(경로 격리 검증·업로드 폴더 공용, 끝에 ``/``)."""
    return f"orders/{order_id}/drawing_wizard/versions/"


_PENDING_SIG_RE = re.compile(r'^v\d{1,2}:[0-9a-z.]{1,32}$')


def _clean_pending_sig(raw) -> str | None:
    """[저장] 때 브라우저가 보낸 그림 지문(``'v1:' + sheetSig``)을 형식만 보고 받는다.

    다시 연 마법사가 전달본이 '예전 것'인지 정확히 가리는 기준일 뿐이라 틀리면 거절하지 않고 버린다
    (설계서 ``docs/plans/2026-10-26-drawing-wizard-sheet-integrity-spec.md`` §2.2).
    """
    s = str(raw or '').strip()
    return s if _PENDING_SIG_RE.match(s) else None


def _pending_list(sd: dict) -> list[dict]:
    """``sd['drawing_wizard']['pending']`` (dict) → 목록 [{sheet_id, key, filename, at, sheet_name, sig?}].

    key 가 비어있거나 항목이 dict 가 아니면 건너뛴다(방어). 삽입 순서를 그대로 유지한다.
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

    탭 ×로 지운 시트의 대기 그림이 ``pending`` 에 남아 작업실 전달에 다시 실렸다(운영 6102, 2026-12-08).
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
    """검증된 시트 1장을 버전 스냅샷 파일로 업로드하고 ``versions`` 포인터 리스트에 append한다.

    ``versions`` 를 in-place 로 갱신하며(30개 초과분은 오래된 것부터 포인터 제거), 새 버전
    번호를 반환한다. 업로드 실패 시 ``versions`` 를 건드리지 않고 ``None`` 을 반환한다.
    제거한 포인터의 R2 파일은 ``stale_keys`` 가 주어지면 거기에 모아 호출자가 **커밋 뒤**
    지우게 하고(트랜잭션이 롤백되면 포인터는 남는데 파일만 사라지는 일을 막는다), 없으면
    바로 지운다(삭제 실패는 로그만).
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
    """버전 포인터에서 빠진 스냅샷 파일을 R2 에서 지운다(실패는 로그만 — 고아 파일일 뿐)."""
    if not keys:
        return
    storage = storage or get_storage()
    for stale_key in keys:
        try:
            storage.delete_file(stale_key)
        except Exception as del_err:
            logger.warning("version-snapshot stale delete failed (%s): %s", stale_key, del_err)


def stage_pending_snapshot(sd: dict, order_id, current_user, sheet_ids=None,
                           stale_keys: list | None = None) -> int:
    """대기(pending) 시트를 버전 스냅샷으로 올리고 pending 에서 빼는 변경을 ``sd`` 에 담는다(공용).

    도면 전달(``perform_drawing_transfer`` 의 ``prepare_structured``)이 행 잠금을 쥔 채,
    구조화 쓰기 **직전에** 부른다. ``sd`` 는 전달이 잠근 최신 행에서 deepcopy 한 dict 이고,
    전달의 REV-00 엔진 쓰기가 이것을 재대입·``flag_modified`` 하므로 스냅샷과 전달이 한
    트랜잭션·버전 +1 한 번이다. 예전에는 전달 커밋(잠금 해제) 뒤 잠금 없이 다시 읽고 R2 에
    올린 다음 통째로 되써서, 그 사이 커밋된 남의 쓰기(수정요청·폼 저장)를 지웠다(리뷰 P2).
    여기서는 커밋하지 않는다. 30개를 넘겨 빠진 옛 스냅샷 파일 key 는 ``stale_keys`` 에 모아
    호출자가 커밋 뒤 :func:`delete_stale_version_files` 로 지운다.

    :param sheet_ids: ``None`` 이면 전체 pending 을 스냅샷+초기화(작업실 일괄 transfer-pending
        동작 그대로). 리스트면 해당 ``sheet_id`` 들만 스냅샷하고 pending 에서 제거(부분 전달).
    :returns: 스냅샷 대상 대기 시트 수(int).
    """
    dw = sd.get('drawing_wizard')
    if not isinstance(dw, dict):
        dw = {}

    sheets_by_id = {}
    for s in (dw.get('sheets') or []):
        if isinstance(s, dict) and isinstance(s.get('id'), str):
            sheets_by_id[s['id']] = s
    versions = dw.get('versions')
    if not isinstance(versions, list):
        versions = []

    # 스냅샷 대상 = pending 유효 목록(_pending_list) 중 sheet_ids 필터.
    pending_items = _pending_list(sd)
    if sheet_ids is not None:
        wanted = {str(sid) for sid in sheet_ids}
        pending_items = [p for p in pending_items if p['sheet_id'] in wanted]

    storage = get_storage()
    for item in pending_items:
        sheet = sheets_by_id.get(item['sheet_id'])
        if isinstance(sheet, dict):
            _append_sheet_version(
                storage, order_id, sheet, item['sheet_id'], item['sheet_name'],
                versions, current_user, stale_keys=stale_keys,
            )
    dw['versions'] = versions

    # pending 비움: None=전체 초기화, 리스트=해당 sheet_id 만 제거.
    if sheet_ids is None:
        dw['pending'] = {}
    else:
        pending_map = dw.get('pending')
        if isinstance(pending_map, dict):
            for sid in sheet_ids:
                pending_map.pop(str(sid), None)
                pending_map.pop(sid, None)
            dw['pending'] = pending_map
        else:
            dw['pending'] = {}

    sd['drawing_wizard'] = dw
    return len(pending_items)


def _current_sigs(sd: dict) -> list[dict]:
    """지금 전달본의 시트별 그림 지문 [{sheet_id, sig}] — 지문이 없는 옛 전달본은 ``sig`` 가 ``None``.

    저장 창(save-send.js)이 [저장] + 발송 때 전달본과 달라진 다른 시트를 다시 그려 함께 보낸다
    (설계서 ``docs/specs/2026-11-06-wizard-send-stale-sheets_SPEC.md`` §2.2). 시트 id 가 없는 항목은 뺀다.
    """
    out = []
    for f in (sd.get('drawing_current_files') or []) if isinstance(sd, dict) else []:
        if not isinstance(f, dict):
            continue
        sid = clean_sheet_id(f.get('sheet_id'))
        if sid:
            out.append({'sheet_id': sid, 'sig': clean_sheet_sig(f.get('sig')) or None})
    return out


def transfer_pending_as(db, order, current_user, note: str):
    """시공이 끝난 주문의 [저장] 창 보내기 → AS 도면 보내기(``as_drawing.run_as_transfer``).

    transfer-pending(작업실 일괄)과 transfer-drawing(마법사 [저장] 창 '도면 발송')이 같이 쓴다.

    응답 모양은 지금 transfer-pending 과 같다(``{success, data:{count, message}}``) — 화면을 고치지 않는다.
    """
    db.rollback()  # 첫 조회 행 잠금을 풀고 AS 전달 mutation 이 다시 잠근다
    if current_as_round(_load_structured_data(order)) is None:
        return jsonify({'success': False, 'error': 'NO_OPEN_ROUND',
                        'message': '시공이 끝난 주문이에요. 실행판에서 [AS 도면 시작]을 먼저 눌러 주세요.'}), 400
    result, err = run_as_transfer(order.id, current_user, note)
    if err:
        body, status = err
        payload = body.get_json(silent=True) or {}
        return jsonify({'success': False, 'error': payload.get('code') or 'AS_TRANSFER_FAILED',
                        'message': payload.get('error') or 'AS 도면을 보내지 못했어요.'}), status
    count = int(result.get('sent') or 0)
    return jsonify({'success': True, 'data': {
        'count': count, 'as_drawing': True,
        'message': f'AS 도면 {count}장을 보냈어요. 영업 담당과 AS 담당이 확인해요.',
    }})
