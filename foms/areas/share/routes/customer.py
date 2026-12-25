"""고객이 로그인 없이 여는 공유 화면과 내려받기 주소."""

from __future__ import annotations

import logging
import urllib.parse
from collections.abc import Iterator
from typing import IO, Any, NamedTuple

from flask import Response, render_template, request, url_for

from foms.areas.share.queries.token import record_view
from foms.areas.share.routes.common import error_page
from foms.areas.share.service.customer_target import (
    MSG_NOT_FOUND,
    MSG_UNAVAILABLE,
    is_kakao_inapp,
    live_estimate_snapshot,
    record_view_history,
    release_db_before_storage,
    resolve_share_target,
)
from foms.areas.share.service.drawing_files import (
    attachment_disposition,
    collect_drawing_files,
    drawing_links,
    is_image,
    safe_name_part,
)
from foms.areas.share.service.sheet import build_sheet_png
from foms.areas.share.service.zip import ZIP_KINDS, pack_drawings
from foms.core.db import db_session
from foms.core.files import get_storage
from foms.services.audit_writer import record_file_access
from foms.services.orders.drawing_customer_send import share_round_label
from models import Order, OrderShareToken

logger = logging.getLogger("foms.api.share")

#: 묶음 파일을 고객에게 흘려보내는 한 토막의 크기.
_ZIP_CHUNK_BYTES = 64 * 1024


class _DrawingDownload(NamedTuple):
    """확인을 마친 내려받기 한 건. DB 연결을 돌려준 뒤에도 쓸 수 있는 평범한 값만 담는다."""

    storage: Any
    files: list[dict[str, str]]
    share_id: int
    order_id: int
    customer_name: Any


def _bucket(what: str, share_id: int) -> Any | None:
    """파일을 내줄 버킷 저장소를 준다. 서버 폴더에 저장하는 곳이면 경로가 드러나므로 ``None`` 으로 닫는다."""
    storage = get_storage()
    if storage.storage_type in ('r2', 's3'):
        return storage
    logger.error('%s fail-closed: storage_type=%s (r2/s3 아님, share_id=%s)', what, storage.storage_type, share_id)
    return None


def _log_customer_access(action: str, share_id: int, order_id: int) -> None:
    """고객이 열거나 받은 일을 파일 기록에 한 줄 남긴다. 링크 열쇠는 남기지 않는다."""
    record_file_access(
        action,
        storage_key=f'share/{share_id}',
        user_id=None,
        ip=request.remote_addr,
        user_agent=request.headers.get('User-Agent'),
        order_id=order_id,
    )


def _count_view(row: OrderShareToken, order: Order, snapshot: dict | None, source: str) -> None:
    """연 횟수와 그때 본 계약서를 남긴다. 계약서 기록이 먼저여야 그 실패가 횟수까지 되돌리지 않는다."""
    if snapshot is not None:
        record_view_history(row, snapshot, source)
    record_view(row)
    db_session.commit()
    _log_customer_access('FILE_VIEW', row.id, order.id)


def view_shared_order(token: str):
    """고객이 연 링크의 종류에 맞는 화면(계약서 · 도면 · 둘 다)을 그린다.

    Args:
        token: 주소에 든 링크 열쇠.

    Returns:
        200 화면, 404 없는 링크, 410 끝난 링크, 503 지금 보여 줄 수 없음.
    """
    row, order, failure = resolve_share_target(token)
    if failure is not None:
        return error_page(*failure)

    snapshot, source = None, ''
    if row.kind in ('estimate', 'bundle'):
        snapshot, source = live_estimate_snapshot(row, order)
        if not isinstance(snapshot, dict) or not snapshot:
            logger.error('%s 공유 렌더 데이터 부재: share_id=%s', row.kind, row.id)
            return error_page(MSG_UNAVAILABLE, 503)
    if row.kind == 'estimate':
        _count_view(row, order, snapshot, source)
        return render_template('orders/share_estimate_view.html', snap=snapshot)
    return _drawing_page(token, row, order, snapshot, source)


def _drawing_page(token: str, row: OrderShareToken, order: Order, snapshot: dict | None, source: str):
    """도면 화면을 그린다. 묶음 링크면 같은 도면 위에 계약서를 함께 싣는다."""
    storage = _bucket('공유 열람', row.id)
    if storage is None:
        return error_page(MSG_UNAVAILABLE, 503)
    files = collect_drawing_files(order)
    links = drawing_links(storage, files, row.id)
    if files and not links.cards and not links.extra_files:
        # 도면이 있는데 하나도 못 열면 빈 화면 대신 안내를 준다.
        logger.error('공유 열람 presign 전멸: share_id=%s (%d건)', row.id, len(files))
        return error_page(MSG_UNAVAILABLE, 503)

    _count_view(row, order, snapshot, source)
    return render_template(
        'orders/share_bundle_view.html' if row.kind == 'bundle' else 'orders/share_view.html',
        share_kind=row.kind,
        snap=snapshot,
        drawing_preview_cards=links.cards,
        share_extra_files=links.extra_files,
        share_download_files=links.download_files,
        # 한 번에 받기는 서버가 파일을 직접 읽으므로 주소를 못 만든 파일도 센다.
        share_drawing_count=len(files),
        share_image_count=sum(1 for entry in files if is_image(entry['filename'])),
        share_zip_url=url_for('share_view.download_shared_drawings_zip', token=token),
        share_sheet_url=url_for('share_view.download_shared_drawings_sheet', token=token),
        share_is_kakao_inapp=is_kakao_inapp(request.headers.get('User-Agent')),
        share_round_label=share_round_label(order.structured_data),
    )


def _open_download(token: str, what: str, *, images_only: bool = False):
    """내려받기 두 주소가 함께 쓰는 확인. 다 통과하면 DB 연결을 돌려준다.

    Args:
        token: 주소에 든 링크 열쇠.
        what: 로그에 적을 하던 일.
        images_only: 사진만 고를지.

    Returns:
        ``(내려받기, None)`` 또는 ``(None, 고객에게 줄 안내 화면)``.
    """
    row, order, failure = resolve_share_target(token)
    if failure is not None:
        return None, error_page(*failure)
    if row.kind not in ZIP_KINDS:
        return None, error_page(MSG_NOT_FOUND, 404)
    storage = _bucket(what, row.id)
    if storage is None:
        return None, error_page(MSG_UNAVAILABLE, 503)
    files = collect_drawing_files(order)
    if images_only:
        files = [entry for entry in files if is_image(entry['filename'])]
    if not files:
        return None, error_page(MSG_NOT_FOUND, 404)
    return _DrawingDownload(storage, files, *release_db_before_storage(row, order)), None


def _file_response(body: Any, size: int, mimetype: str, disposition: str) -> Response:
    """내려받는 파일 답. 다음에 열 때 새로 받게 브라우저에 남기지 않는다."""
    response = Response(body, mimetype=mimetype)
    response.headers['Content-Disposition'] = disposition
    response.headers['Content-Length'] = str(size)
    response.headers['Cache-Control'] = 'no-store'
    return response


def _download_name(download: _DrawingDownload, extension: str) -> str:
    """고객이 받는 파일 이름."""
    return f'도면_{safe_name_part(download.customer_name, "고객")}_{download.order_id}.{extension}'


def _stream_and_close(spool: IO[bytes]) -> Iterator[bytes]:
    """임시 파일을 토막 내어 흘리고, 고객이 중간에 끊어도 꼭 닫는다."""
    try:
        while chunk := spool.read(_ZIP_CHUNK_BYTES):
            yield chunk
    finally:
        spool.close()


def download_shared_drawings_zip(token: str):
    """도면 전체를 묶음 파일(zip) 하나로 내려준다.

    Args:
        token: 주소에 든 링크 열쇠.

    Returns:
        200 묶음 파일, 404 없는 링크 · 도면 없음, 410 끝난 링크, 503 하나라도 못 읽음 · 너무 큼.
    """
    download, failure = _open_download(token, '공유 ZIP')
    if download is None:
        return failure
    spool, message = pack_drawings(download.storage, download.files, download.share_id)
    if spool is None:
        return error_page(message, 503)
    size = spool.tell()
    spool.seek(0)
    _log_customer_access('FILE_DOWNLOAD', download.share_id, download.order_id)
    return _file_response(_stream_and_close(spool), size, 'application/zip',
                          attachment_disposition(_download_name(download, 'zip')))


def download_shared_drawings_sheet(token: str):
    """도면 사진을 세로로 이어 붙인 사진 한 장으로 내려준다.

    휴대폰에서는 묶음 파일을 풀기 어려워, 화면에 띄워 길게 눌러 저장할 수 있게 한다.
    ``?download=1`` 이면 바로 저장한다. 저장은 연 횟수에 넣지 않는다.

    Args:
        token: 주소에 든 링크 열쇠.

    Returns:
        200 사진, 404 없는 링크 · 사진 도면 없음, 410 끝난 링크, 503 하나라도 못 읽음 · 너무 큼 · 줄이 김.
    """
    download, failure = _open_download(token, '공유 합본 사진', images_only=True)
    if download is None:
        return failure
    png, message = build_sheet_png(download.storage, download.files, download.share_id)
    if png is None:
        return error_page(message or MSG_UNAVAILABLE, 503)
    _log_customer_access('FILE_DOWNLOAD', download.share_id, download.order_id)
    filename = _download_name(download, 'png')
    if request.args.get('download') == '1':
        disposition = attachment_disposition(filename)
    else:
        disposition = f"inline; filename*=UTF-8''{urllib.parse.quote(filename, safe='')}"
    return _file_response(png, len(png), 'image/png', disposition)


NEW_VIEWS = {
    "share_view.view_shared_order": view_shared_order,
    "share_view.download_shared_drawings_zip": download_shared_drawings_zip,
    "share_view.download_shared_drawings_sheet": download_shared_drawings_sheet,
}
