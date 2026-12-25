"""고객이 로그인 없이 여는 공유 화면과 내려받기 주소."""

from __future__ import annotations

import logging
import tempfile
import urllib.parse
import zipfile
from typing import Iterator

from flask import Response, render_template, request, url_for

from foms.areas.share.service.customer_target import (
    _MSG_NOT_FOUND,
    _MSG_UNAVAILABLE,
    _error_page,
    _is_kakao_inapp,
    _live_estimate_snapshot,
    _record_view_history,
    _release_db_before_storage,
    _resolve_share_target,
)
from foms.areas.share.service.drawing_files import (
    _PRESIGN_SECONDS,
    _attachment_disposition,
    _collect_drawing_files,
    _is_image,
    _safe_name_part,
)
from foms.areas.share.service.sheet import _build_sheet_png
from foms.areas.share.service.zip import (
    _MSG_ZIP_PARTIAL,
    _MSG_ZIP_TOO_LARGE,
    _ZIP_CHUNK_BYTES,
    _ZIP_KINDS,
    _ZIP_MAX_TOTAL_BYTES,
    _ZIP_SPOOL_MAX_BYTES,
    _zip_entry_name,
)
from foms.core.db import db_session
from foms.core.files import get_storage
from foms.services import order_share as share_service
from foms.services.audit_writer import record_file_access
from foms.services.orders.drawing_customer_send import share_round_label

logger = logging.getLogger("foms.api.share")


def _share_headers(response: Response) -> Response:
    """모든 응답(오류 포함)에 noindex·no-referrer 를 강제한다(스펙 §3.2).

    Args:
        response: Flask 응답.

    Returns:
        헤더 2종이 부착된 응답.
    """
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


def view_shared_order(token: str):
    """비로그인 공유 열람 — 검증 체인(해시→회수→만료→주문 활성) 후 도면 렌더.

    Args:
        token: URL 경로의 토큰 원문.

    Returns:
        200 열람 페이지, 404/410 wam_error, 503 fail-closed 안내.
    """
    row, order, failure = _resolve_share_target(token)
    if failure is not None:
        return failure

    if row.kind == 'estimate':
        # 라이브 반영 — 열람할 때마다 화이트리스트를 다시 태운다(사용자 결정 2026-09-01).
        snap, snap_source = _live_estimate_snapshot(row, order)
        if not isinstance(snap, dict) or not snap:
            # 라이브도 저장본도 없다 — 빈 계약서를 보여주지 않는다.
            logger.error('estimate 공유 렌더 데이터 부재: share_id=%s', row.id)
            return _error_page(_MSG_UNAVAILABLE, 503)
        _record_view_history(row, snap, snap_source)
        share_service.record_view(row)
        db_session.commit()
        record_file_access(
            'FILE_VIEW',
            storage_key=f'share/{row.id}',
            user_id=None,
            ip=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            order_id=order.id,
        )
        return render_template('orders/share_estimate_view.html', snap=snap)

    snapshot = None
    if row.kind == 'bundle':
        # 계약서 쪽은 estimate 와 같은 규칙 — 라이브 재구성.
        snapshot, snapshot_source = _live_estimate_snapshot(row, order)
        if not isinstance(snapshot, dict) or not snapshot:
            logger.error('bundle 공유 렌더 데이터 부재: share_id=%s', row.id)
            return _error_page(_MSG_UNAVAILABLE, 503)

    storage = get_storage()
    if storage.storage_type not in ('r2', 's3'):
        # fail-closed(스펙 §3.2): 로컬 경로 노출 금지 — 503 + 안내 + 로그 1건.
        logger.error('공유 열람 fail-closed: storage_type=%s (r2/s3 아님, share_id=%s)',
                     storage.storage_type, row.id)
        return _error_page(_MSG_UNAVAILABLE, 503)

    cards: list[dict[str, str]] = []
    extra_files: list[dict[str, str]] = []
    download_files: list[dict[str, str]] = []
    presign_failures = 0
    collected = _collect_drawing_files(order)
    for entry in collected:
        url = storage.get_download_url(entry['key'], expires_in=_PRESIGN_SECONDS)
        if not url:
            presign_failures += 1
            logger.warning('공유 열람 presign 실패: share_id=%s key=%s', row.id, entry['key'])
            continue
        # 고객 다운로드용 attachment presign — 열람 URL 과 별개(브라우저 저장 강제).
        dl_url = storage.get_download_url(
            entry['key'], expires_in=_PRESIGN_SECONDS,
            response_content_disposition=_attachment_disposition(entry['filename']))
        # 카드 저장 아이콘은 이 값을 그대로 쓴다 — 인덱스 짝짓기 대신 카드에 실어
        # 내려야 presign 실패로 목록 길이가 어긋나도 엉뚱한 파일을 가리키지 않는다.
        item = {'url': url, 'label': entry['filename'], 'download_url': dl_url or ''}
        (cards if _is_image(entry['filename']) else extra_files).append(item)
        if dl_url:
            download_files.append({'url': dl_url, 'label': entry['filename']})
    if collected and not cards and not extra_files:
        # 파일이 있는데 전부 presign 실패 — 조용한 빈 갤러리 금지, 명시 503.
        logger.error('공유 열람 presign 전멸: share_id=%s (%d건)', row.id, presign_failures)
        return _error_page(_MSG_UNAVAILABLE, 503)

    if row.kind == 'bundle' and isinstance(snapshot, dict):
        _record_view_history(row, snapshot, snapshot_source)
    share_service.record_view(row)
    db_session.commit()
    # 열람 감사(비로그인 user_id=None, PII 무). storage_key 는 공유 식별자로 기록 —
    # order_id 는 정수만 격납(audit_writer 비정수 fail-open 함정).
    record_file_access(
        'FILE_VIEW',
        storage_key=f'share/{row.id}',
        user_id=None,
        ip=request.remote_addr,
        user_agent=request.headers.get('User-Agent'),
        order_id=order.id,
    )
    # bundle 은 같은 도면 렌더 위에 동결 계약서를 얹는다(링크 하나로 둘 다 — 2026-08-25).
    template = ('orders/share_bundle_view.html' if row.kind == 'bundle'
                else 'orders/share_view.html')
    return render_template(
        template,
        share_kind=row.kind,
        snap=snapshot,
        drawing_preview_cards=cards,
        share_extra_files=extra_files,
        share_download_files=download_files,
        # 일괄 저장 버튼은 presign 성공 여부와 무관하다 — ZIP 라우트가 바이트를 직접 읽는다.
        share_drawing_count=len(collected),
        # 합본 사진은 이미지만 합친다(PDF 는 범위 밖) — 라벨·노출 판정은 이 수로 한다.
        share_image_count=sum(1 for e in collected if _is_image(e['filename'])),
        share_zip_url=url_for('share_view.download_shared_drawings_zip', token=token),
        share_sheet_url=url_for('share_view.download_shared_drawings_sheet', token=token),
        share_is_kakao_inapp=_is_kakao_inapp(request.headers.get('User-Agent')),
        # 제목 앞 회차("2차 도면 확인", 설계서 2026-09-29 Q3) — 스위치가 꺼졌거나 1차면 "".
        share_round_label=share_round_label(order.structured_data),
    )


def download_shared_drawings_zip(token: str):
    """도면 전체를 zip 한 파일로 내려준다(비로그인 — 열람과 같은 검증 체인).

    카카오톡으로 받은 링크에서 도면을 한 장씩 길게 눌러 저장하던 것을 버튼 하나로
    바꾼다. 파일 수집은 :func:`_collect_drawing_files` 재사용이라 주문 격리
    allow-list 를 그대로 물려받는다.

    압축 방식은 ``ZIP_STORED``(무압축) 다 — 도면은 PNG/JPG 로 **이미 압축된**
    바이트라 DEFLATE 를 돌려도 크기는 거의 안 줄고 CPU 만 쓴다.

    바이트는 ``SpooledTemporaryFile`` 에 쌓아 :data:`_ZIP_SPOOL_MAX_BYTES` 를 넘으면
    디스크로 흘리고, 총합이 :data:`_ZIP_MAX_TOTAL_BYTES` 를 넘으면 만들다 말고 503 이다
    (메모리 무한 적재 금지). 완성된 스풀은 청크 단위로 스트리밍한다.

    Args:
        token: URL 경로의 토큰 원문.

    Returns:
        200 ``application/zip`` 스트림, 404(없는 토큰·estimate·도면 0건),
        410(회수·만료), 503(fail-closed·용량 초과·한 장이라도 읽기 실패).
    """
    row, order, failure = _resolve_share_target(token)
    if failure is not None:
        return failure

    if row.kind not in _ZIP_KINDS:
        # estimate 링크에는 도면이 없다 — 존재 자체를 숨긴다(404, 405 아님).
        return _error_page(_MSG_NOT_FOUND, 404)

    storage = get_storage()
    if storage.storage_type not in ('r2', 's3'):
        # fail-closed(스펙 §3.2): 로컬 경로 노출 금지 — 열람 라우트와 같은 규약.
        logger.error('공유 ZIP fail-closed: storage_type=%s (r2/s3 아님, share_id=%s)',
                     storage.storage_type, row.id)
        return _error_page(_MSG_UNAVAILABLE, 503)

    collected = _collect_drawing_files(order)
    if not collected:
        return _error_page(_MSG_NOT_FOUND, 404)

    share_id, order_id, customer_name = _release_db_before_storage(row, order)

    spool = tempfile.SpooledTemporaryFile(max_size=_ZIP_SPOOL_MAX_BYTES)
    used_names: set[str] = set()
    total_bytes = 0
    packed = 0
    too_large = False
    # 상한 초과에도 여기서 곧장 return 하지 않는다 — ZipFile.__exit__ 가 중앙 디렉토리를
    # 쓰려고 스풀에 seek 하므로, 블록 안에서 스풀을 닫으면 ValueError 로 500 이 난다.
    with zipfile.ZipFile(spool, 'w', zipfile.ZIP_STORED) as archive:
        for index, entry in enumerate(collected, start=1):
            blob = storage.read_file_bytes(entry['key'])
            if blob is None:
                # 한 장이라도 실패하면 아래에서 503 — 불완전한 zip 을 내보내지 않는다.
                logger.warning('공유 ZIP 원본 읽기 실패: share_id=%s key=%s',
                               share_id, entry['key'])
                continue
            total_bytes += len(blob)
            if total_bytes > _ZIP_MAX_TOTAL_BYTES:
                logger.error('공유 ZIP 용량 초과: share_id=%s bytes=%s limit=%s files=%s',
                             share_id, total_bytes, _ZIP_MAX_TOTAL_BYTES, len(collected))
                too_large = True
                break
            archive.writestr(_zip_entry_name(entry['filename'], index, used_names), blob)
            packed += 1
    if too_large:
        spool.close()
        return _error_page(_MSG_ZIP_TOO_LARGE, 503)
    if packed < len(collected):
        # 일부만 담긴 zip 을 200 으로 내보내면 고객은 전부 받았다고 믿는다 — 버튼 라벨이
        # "전체 저장 (N개)" 이라 더 그렇다. 하나라도 빠지면 내보내지 않고 개별 저장으로
        # 안내한다(조용한 실패 금지).
        logger.error('공유 ZIP 일부 누락: share_id=%s packed=%d/%d',
                     share_id, packed, len(collected))
        spool.close()
        return _error_page(_MSG_ZIP_PARTIAL if packed else _MSG_UNAVAILABLE, 503)

    zip_size = spool.tell()  # ZipFile.close 가 중앙 디렉토리까지 쓴 뒤의 위치 = 총 크기
    spool.seek(0)

    # 열람과 같은 규약의 감사 1건. 액션은 이미 라벨 맵에 있는 FILE_DOWNLOAD 재사용
    # (새 액션 문자열은 audit_message_display 등재가 없으면 CI red).
    record_file_access(
        'FILE_DOWNLOAD',
        storage_key=f'share/{share_id}',
        user_id=None,
        ip=request.remote_addr,
        user_agent=request.headers.get('User-Agent'),
        order_id=order_id,
    )

    filename = f'도면_{_safe_name_part(customer_name, "고객")}_{order_id}.zip'

    def _stream() -> Iterator[bytes]:
        """스풀을 청크로 흘리고 끝나면 반드시 닫는다(임시파일 누수 금지)."""
        try:
            while True:
                chunk = spool.read(_ZIP_CHUNK_BYTES)
                if not chunk:
                    break
                yield chunk
        finally:
            spool.close()

    response = Response(_stream(), mimetype='application/zip')
    response.headers['Content-Disposition'] = _attachment_disposition(filename)
    response.headers['Content-Length'] = str(zip_size)
    response.headers['Cache-Control'] = 'no-store'
    return response


def download_shared_drawings_sheet(token: str):
    """도면 이미지 전체를 **세로로 이어 붙인 사진 1장**으로 내려준다(비로그인).

    ZIP 은 폰에서 풀 수단이 없어 카톡으로 링크를 받은 고객에게는 죽은 버튼이다.
    이 라우트는 같은 도면을 PNG 한 장으로 합쳐 **inline** 으로 내보낸다 — 화면에
    떠 있어야 길게 눌러 사진첩에 저장할 수 있다. ``?download=1`` 이면 attachment.

    검증 체인·주문 격리·fail-closed 규약은 :func:`download_shared_drawings_zip` 와
    같다. 파일 수집도 :func:`_collect_drawing_files` 재사용이라 allow-list 를
    그대로 물려받는다. PDF 등 비이미지는 합치지 않고 무시한다(개별 저장 목록 몫).
    R2 를 읽기 전에 트랜잭션을 끝내 DB 연결을 돌려준다(:func:`_release_db_before_storage`).
    요청 한도는 토큰 · 손님 주소 기준으로 센다(``foms/services/rate_limit.py``).

    Args:
        token: URL 경로의 토큰 원문.

    Returns:
        200 ``image/png``, 404(없는 토큰·estimate·이미지 도면 0장),
        410(회수·만료), 503(fail-closed·한 장이라도 읽기/디코드 실패·축소 불가·
        원본 용량 초과·줄 대기 초과).
    """
    row, order, failure = _resolve_share_target(token)
    if failure is not None:
        return failure

    if row.kind not in _ZIP_KINDS:
        # estimate 링크에는 도면이 없다 — 존재 자체를 숨긴다(404, 405 아님).
        return _error_page(_MSG_NOT_FOUND, 404)

    storage = get_storage()
    if storage.storage_type not in ('r2', 's3'):
        # fail-closed(스펙 §3.2): 로컬 경로 노출 금지 — 열람·ZIP 과 같은 규약.
        logger.error('공유 합본 사진 fail-closed: storage_type=%s (r2/s3 아님, share_id=%s)',
                     storage.storage_type, row.id)
        return _error_page(_MSG_UNAVAILABLE, 503)

    images = [entry for entry in _collect_drawing_files(order)
              if _is_image(entry['filename'])]
    if not images:
        return _error_page(_MSG_NOT_FOUND, 404)

    share_id, order_id, customer_name = _release_db_before_storage(row, order)

    png, message = _build_sheet_png(storage, images, share_id)
    if png is None:
        return _error_page(message or _MSG_UNAVAILABLE, 503)

    # ZIP 라우트와 같은 감사 1건(액션은 라벨 맵에 이미 있는 FILE_DOWNLOAD 재사용).
    # record_view 는 부르지 않는다 — 저장은 열람이 아니다(view_count 부풀림 방지).
    record_file_access(
        'FILE_DOWNLOAD',
        storage_key=f'share/{share_id}',
        user_id=None,
        ip=request.remote_addr,
        user_agent=request.headers.get('User-Agent'),
        order_id=order_id,
    )

    filename = f'도면_{_safe_name_part(customer_name, "고객")}_{order_id}.png'
    response = Response(png, mimetype='image/png')
    if request.args.get('download') == '1':
        response.headers['Content-Disposition'] = _attachment_disposition(filename)
    else:
        # 기본은 inline — 길게 눌러 저장하려면 화면에 떠 있어야 한다.
        quoted = urllib.parse.quote(filename, safe='')
        response.headers['Content-Disposition'] = f"inline; filename*=UTF-8''{quoted}"
    response.headers['Content-Length'] = str(len(png))
    response.headers['Cache-Control'] = 'no-store'
    return response


NEW_VIEWS = {
    "share_view.view_shared_order": view_shared_order,
    "share_view.download_shared_drawings_zip": download_shared_drawings_zip,
    "share_view.download_shared_drawings_sheet": download_shared_drawings_sheet,
}
