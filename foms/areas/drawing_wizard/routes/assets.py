"""도면 마법사에 그림을 올리고 가져오고, 시트 그림을 저장하는 주소."""

import io
import logging
import os
from functools import partial
from typing import Any

from flask import Response, jsonify, request
from sqlalchemy.orm import Session
from werkzeug.datastructures import FileStorage

from foms.areas.drawing_as.service.drawing import sheet_png_block_reason
from foms.areas.drawing_handoff.service.assignee_write import maybe_auto_assign_wizard_saver
from foms.areas.drawing_wizard.queries.assets import measure_photo
from foms.areas.drawing_wizard.queries.common import load_order
from foms.areas.drawing_wizard.routes.common import audit_auto_assign, audit_wizard
from foms.areas.drawing_wizard.routes.pending import saver_or_refusal
from foms.areas.drawing_wizard.routes.state import MSG_FORBIDDEN, MSG_NOT_FOUND
from foms.areas.drawing_wizard.service.assets import SheetLabel, put_pending, sheet_label
from foms.areas.drawing_wizard.service.common import (
    can_save_wizard,
    invalidate_after_auto_assign,
    load_structured_data,
    lock_active_order,
    write_structured,
)
from foms.areas.drawing_wizard.service.image_margin_trim import TrimResult, trim_uniform_margins
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.services.files.cpu_offload import run_cpu
from models import Order, User

logger = logging.getLogger(__name__)

_MAX_ASSET_BYTES = 10 * 1024 * 1024
_ALLOWED_ASSET_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.gif')

_ASSET_RAW_MIMETYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
}

#: 시트 그림 저장을 주문 변경 기록에 남길 때 쓰는 이름.
DRAWING_WIZARD_SHEET_PNG_POLICY_ID = 'DRAWING_WIZARD_SHEET_PNG'

#: 주소가 주는 답과 상태 번호.
Answer = tuple[Response, int]


def _refuse(message: str, status: int) -> Answer:
    """거절하는 답."""
    return jsonify({'success': False, 'message': message}), status


def _undo(db: Session | None, what: str) -> None:
    """저장하던 것을 되돌린다. 되돌리다 넘어져도 기록만 남긴다."""
    if db is None:
        return
    try:
        db.rollback()
    except Exception as rb_err:
        logger.warning("%s rollback failed: %s", what, rb_err, exc_info=True)


def _picked_file(allowed: tuple[str, ...], wrong_kind: str) -> tuple[Any, Answer | None]:
    """``(화면이 올린 파일, 거절 답)``. 파일이 있고 확장자와 크기가 맞으면 거절 답은 None 이다."""
    file = request.files.get('file')
    if not file or not file.filename:
        return None, _refuse('파일이 없습니다.', 400)
    if _extension(file.filename) not in allowed:
        return None, _refuse(wrong_kind, 400)
    # 브라우저가 적어 보낸 크기는 믿을 수 없어, 끝까지 가서 실제 크기를 잰다.
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if size > _MAX_ASSET_BYTES:
        return None, _refuse('이미지 용량이 너무 큽니다(최대 10MB).', 400)
    return file, None


def _extension(filename: str) -> str:
    """파일 이름의 확장자를 소문자로 준다(점 포함)."""
    return os.path.splitext(filename)[1].lower()


def _trimmed(file: FileStorage) -> TrimResult | None:
    """그림 둘레의 빈 여백을 자른다. 자르지 않았으면 None 이고, 그때는 올린 그림을 그대로 쓴다.

    마법사는 그림을 원본 크기의 상자로 놓는다. 여백이 남아 있으면 여백까지 눌리고 잡혀서,
    그림을 여러 장 놓았을 때 서로 겹쳐 잡힌다. ``trim=0`` 은 사람이 [자르기]로 고른 그림이라는 뜻이다.
    여기서 또 자르면 놓은 자리가 어긋나므로 그대로 둔다.
    """
    if request.form.get('trim') == '0':
        return None
    trimmed = run_cpu(partial(trim_uniform_margins, ext=_extension(file.filename)), file.read())
    file.seek(0)
    return trimmed


def _asset_data(key: str, filename: str) -> dict[str, Any]:
    """올린 그림을 화면이 시트에 놓을 때 쓰는 값."""
    return {'key': key, 'view_url': f"/api/files/view/{key}", 'filename': filename}


@login_required
def api_post_drawing_wizard_asset(order_id: int) -> Response | Answer:
    """시트에 놓을 그림을 저장소에 올리고 그 자리를 준다. 주문의 첨부 목록에는 넣지 않는다."""
    try:
        order = load_order(get_db(), order_id)
        _user, refused = saver_or_refusal(order)
        if refused:
            return refused
        file, refused = _picked_file(_ALLOWED_ASSET_EXTENSIONS, '이미지 파일만 업로드할 수 있습니다.')
        if refused:
            return refused

        trimmed = _trimmed(file)
        result = get_storage().upload_file(file if trimmed is None else io.BytesIO(trimmed.data), file.filename,
                                           f"orders/{order_id}/drawing_wizard/assets")
        if not result.get('success'):
            return _refuse('파일 업로드에 실패했습니다.', 500)

        key = result.get('key')
        audit_extra = {"filename": file.filename, "storage_key": key}
        data = {**_asset_data(key, file.filename), 'trimmed': trimmed is not None}
        if trimmed is not None:
            audit_extra["trimmed"] = (f"{trimmed.original_width}x{trimmed.original_height}"
                                      f"->{trimmed.width}x{trimmed.height}")
            data.update(width=trimmed.width, height=trimmed.height)
        audit_wizard(order, "DRAWING_WIZARD_ASSET_ADDED", note=file.filename,
                      extra=audit_extra, auto_commit=True)
        return jsonify({'success': True, 'data': data})
    except Exception as e:
        logger.error("drawing-wizard asset upload failed: %s", e, exc_info=True)
        return _refuse("그림을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


def _copy_measure_photo(db: Session, order_id: int) -> Response | Answer:
    """화면이 고른 실측 사진을 마법사 그림 폴더에 복사하고 답을 만든다."""
    data = request.get_json(silent=True) or {}
    key = data.get('key')
    if not isinstance(key, str) or not key:
        return _refuse('실측 사진 키가 없습니다.', 400)
    attachment = measure_photo(db, order_id, key)
    if attachment is None:
        return _refuse('해당 주문의 실측 사진이 아닙니다.', 400)

    storage = get_storage()
    raw = storage.read_file_bytes(key)
    if raw is None:
        return _refuse('실측 사진 원본을 찾을 수 없습니다.', 404)

    filename = attachment.filename or key.rsplit('/', 1)[-1]
    result = storage.upload_file(FileStorage(stream=io.BytesIO(raw), filename=filename), filename,
                                 f"orders/{order_id}/drawing_wizard/assets")
    if not result.get('success'):
        return _refuse('실측 사진 복사에 실패했습니다.', 500)
    return jsonify({'success': True, 'data': _asset_data(result.get('key'), filename)})


@login_required
def api_post_drawing_wizard_import_attachment(order_id: int) -> Response | Answer:
    """주문에 올려 둔 실측 사진을 마법사 그림 폴더로 복사하고 그 자리를 준다.

    마법사는 제 폴더(``orders/<id>/drawing_wizard/``) 안의 그림만 시트에 놓을 수 있어서 복사해 쓴다.
    실측 사진은 읽기만 하고, 복사한 그림은 주문의 첨부 목록에 넣지 않는다.
    """
    db = None
    try:
        db = get_db()
        _user, refused = saver_or_refusal(load_order(db, order_id))
        return refused or _copy_measure_photo(db, order_id)
    except Exception as e:
        _undo(db, "import-attachment")
        logger.error("drawing-wizard import-attachment failed: %s", e, exc_info=True)
        return _refuse("실측 사진을 가져오지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


def _delete_file(storage: Any, key: str, what: str) -> None:
    """저장소의 파일을 지운다. 못 지워도 답은 그대로이고 기록만 남긴다."""
    try:
        storage.delete_file(key)
    except Exception as del_err:
        logger.warning("sheet-png %s delete failed (%s): %s", what, key, del_err, exc_info=True)


def _write_sheet(db: Session, order: Order, user: User, sheet: SheetLabel, key: str,
                 filename: str) -> tuple[dict | None, list[str]]:
    """잠근 주문에 시트의 임시본을 적고 커밋한다. ``(자동으로 정한 담당, 지워도 되는 옛 그림의 자리)`` 를 준다."""
    sd = load_structured_data(order)
    stale = put_pending(db, order.id, sd, sheet, key, filename)
    # 담당이 없는 주문을 도면팀이 저장하면 그 사람을 담당으로 정한다. 임시본과 함께 저장된다.
    auto_assigned = maybe_auto_assign_wizard_saver(db, order.id, sd, user)
    write_structured(db, order.id, user.id, DRAWING_WIZARD_SHEET_PNG_POLICY_ID,
                      {'sheet_id': sheet.sheet_id, 'key': key}, sd)
    audit_wizard(order, "DRAWING_WIZARD_SHEET_SAVED", note=sheet.name,
                  extra={"sheet_name": sheet.name, "storage_key": key})
    audit_auto_assign(order, auto_assigned)
    db.commit()
    invalidate_after_auto_assign(auto_assigned)
    return auto_assigned, stale


def _save_sheet(db: Session, order_id: int, user: User, file: FileStorage, sheet: SheetLabel) -> Response | Answer:
    """시트 그림을 저장소에 올리고 임시본으로 적은 뒤 답을 만든다.

    올리는 일은 느려서 주문을 잠그기 전에 한다. 그 사이 주문이 지워지거나 담당이 바뀔 수 있어 잠근 뒤에
    다시 확인하고, 저장할 수 없게 됐으면 올린 그림을 지운다.
    """
    storage = get_storage()
    result = storage.upload_file(file, file.filename, f"orders/{order_id}/drawing_wizard/exports")
    if not result.get('success'):
        return _refuse('파일 업로드에 실패했습니다.', 500)
    key = result.get('key')

    order = lock_active_order(db, order_id)
    if order is None or not can_save_wizard(user, order):
        db.rollback()
        _delete_file(storage, key, "orphan upload")
        return _refuse(MSG_NOT_FOUND, 404) if order is None else _refuse(MSG_FORBIDDEN, 403)

    auto_assigned, stale = _write_sheet(db, order, user, sheet, key, file.filename)
    for stale_key in stale:
        _delete_file(storage, stale_key, "pending stale")
    return jsonify({'success': True, 'data': {'key': key, 'auto_assigned': auto_assigned}})


@login_required
def api_post_drawing_wizard_sheet_png(order_id: int) -> Response | Answer:
    """시트 한 장의 그림(PNG)을 보내기 전 임시본으로 저장한다.

    화면은 ``file`` · ``sheet_id`` 와, 있으면 ``sheet_name`` · ``sig``(그림 지문)를 보낸다. 담당자에게 보내는 것은
    따로 하므로 주문의 첨부 목록에는 넣지 않는다. 같은 시트를 다시 저장하면 새 그림으로 바꾸고 옛 그림은 지운다.
    도면의 저장한 때(``updated_at``)는 건드리지 않아, 그리던 도면을 저장할 때 서로 막지 않는다.
    """
    db = None
    try:
        db = get_db()
        order = load_order(db, order_id)
        user, refused = saver_or_refusal(order)
        if refused:
            return refused
        file, refused = _picked_file(('.png',), 'PNG 파일만 저장할 수 있습니다.')
        if refused:
            return refused
        sheet = sheet_label(*(request.form.get(name) for name in ('sheet_id', 'sheet_name', 'sig')))
        # 시공이 끝난 주문의 원래 도면은 저장하지 않는다.
        blocked = sheet_png_block_reason(order, load_structured_data(order), sheet.sheet_id)
        if blocked:
            return jsonify({'success': False, 'error': 'SHEET_LOCKED', 'message': blocked}), 409
        return _save_sheet(db, order_id, user, file, sheet)
    except Exception as e:
        _undo(db, "sheet-png")
        logger.error("drawing-wizard sheet-png failed: %s", e, exc_info=True)
        return _refuse("도면을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
def api_get_drawing_wizard_asset_raw(order_id: int) -> Response | Answer:
    """마법사에 놓은 그림의 내용을 우리 서버 주소로 그대로 준다.

    그림 보기 주소(``/api/files/view/``)는 저장소의 다른 주소로 넘어가서, 화면을 그림으로 내보낼 때
    브라우저가 그 그림을 빼 버린다. 그래서 내용을 서버가 직접 준다. 그 주문의 마법사 폴더 안에 있는 것만
    주며, 보기만 하는 사람도 그림을 봐야 하므로 저장 권한은 묻지 않는다.
    """
    key = request.args.get('key') or ''
    if not key:
        return _refuse('이미지 참조 키가 없습니다.', 400)
    if '..' in key or key.startswith('/'):
        return _refuse('비정상적인 경로입니다.', 400)
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return _refuse('이미지 참조 키 경로가 올바르지 않습니다.', 400)

    if not load_order(get_db(), order_id):
        return _refuse(MSG_NOT_FOUND, 404)
    data = get_storage().read_file_bytes(key)
    if data is None:
        return _refuse('파일을 찾을 수 없습니다.', 404)

    response = Response(data, mimetype=_ASSET_RAW_MIMETYPES.get(_extension(key), 'application/octet-stream'))
    response.headers['Cache-Control'] = 'private, max-age=3600'
    return response
