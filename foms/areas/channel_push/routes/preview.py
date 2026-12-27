"""보내기 전 미리 보기 주소."""

from flask import jsonify, request

from foms.areas.channel_push.service.as_attachments import select_as_push_attachments
from foms.areas.channel_push.service.as_push_cycle import compose_as_push
from foms.areas.channel_push.service.preview import (
    _PREVIEW_CANDIDATE_MAX,
    _as_log_labels,
    _drawing_room_preview_payload,
)
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.core.files import get_storage, list_thumb_url
from foms.services.attachment_sort import attachment_sort_key
from models import Order, OrderAttachment


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_channel_push_preview():
    """AS PUSH 전송 확인창 미리보기 — 나갈 본문 + 첨부 후보(기본 선정 표시).

    전송 직전에 "무엇이 나가는지"를 사람이 눈으로 확인하는 표면이다. 기본 선정은
    ``select_as_push_attachments`` 와 **같은 함수**를 쓴다 — 미리보기와 실제 전송이 다른
    규칙을 쓰면 확인창이 오히려 오해를 만든다.

    도면방 PUSH(``drawing_room``)도 같은 이유로 여기를 쓰되, 응답은 AS 경로에 들어가기
    전에 별도 헬퍼가 만든다 — AS 응답 모양을 한 글자도 건드리지 않기 위해서다.

    Query Args:
        order_id: 대상 주문 PK.
        push_kind: ``as`` / ``drawing_room`` 만 지원(다른 값은 400).

    Returns:
        200 ``{success, text, resend, files:[{id, filename, url, is_image, selected, source}]}`` /
        400 잘못된 인자 / 404 주문 없음. ``resend`` 는 같은 AS 건을 다시 보내는가(전송이 바뀐 내용을 요구한다).
    """
    db = get_db()
    push_kind = (request.args.get('push_kind') or 'as').strip()
    if push_kind not in ('as', 'drawing_room'):
        return jsonify({'success': False, 'message': 'AS·도면방 PUSH 만 미리보기를 지원합니다.'}), 400
    try:
        order_id = int(request.args.get('order_id') or 0)
    except (TypeError, ValueError):
        order_id = 0
    if order_id <= 0:
        return jsonify({'success': False, 'message': 'order_id 가 없습니다.'}), 400

    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({'success': False, 'message': f'주문 #{order_id}을 찾을 수 없습니다.'}), 404

    if push_kind == 'drawing_room':
        drawing_attachments = (
            db.query(OrderAttachment)
            .filter(
                OrderAttachment.order_id == order.id,
                OrderAttachment.category == 'drawing',
            )
            .order_by(OrderAttachment.id.asc())
            .all()
        )
        return jsonify(
            _drawing_room_preview_payload(order, drawing_attachments, get_storage(), db)
        )

    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    attachments = (
        db.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order.id, OrderAttachment.category == 'as')
        .order_by(OrderAttachment.id.asc())
        .all()
    )
    selected = select_as_push_attachments(sd, attachments, sd.get('channeltalk_push_as'))
    selected_ids = {att.id for att in selected}

    # 후보 = 최신 _PREVIEW_CANDIDATE_MAX 장 + 기본 선정분(회차 결합으로 더 오래된 것이
    # 뽑혔을 수 있다). 사용자가 옛 파일을 되살릴 수 있어야 하므로 미선택분도 함께 내린다.
    pool = {att.id: att for att in attachments[-_PREVIEW_CANDIDATE_MAX:]}
    pool.update({att.id: att for att in selected})

    labels = _as_log_labels(sd)
    storage = get_storage()
    # 선택분 = 전송 기본 순서(select 결과). 미선택은 그 아래(정렬 키).
    ordered = []
    seen = set()
    for att in selected:
        if att.id in pool and att.id not in seen:
            ordered.append(att)
            seen.add(att.id)
    rest = [att for att in pool.values() if att.id not in seen]
    rest.sort(key=attachment_sort_key)
    ordered.extend(rest)

    files = []
    for att in ordered:
        if not att.storage_key:
            continue
        preview_key = att.thumbnail_key or att.storage_key
        files.append({
            'id': att.id,
            'filename': att.filename or 'file',
            # 확인 창 칸(높이 78px) <img src> 전용. 그림이면 앱 작은 그림 길(320px · 30일 캐시 · 원본과 같은 문지기,
            # SPEC 2026-11-19), 아니면 지금처럼 서명 주소. 전송은 id 로 원본을 다시 읽는다 — 이 주소는 화면용뿐.
            'url': list_thumb_url(att.storage_key) or storage.get_download_url(preview_key, expires_in=3600),
            'is_image': (att.file_type or 'image') == 'image',
            'selected': att.id in selected_ids,
            'source': labels.get(str(getattr(att, 'as_log_id', None) or ''), '이전 첨부'),
        })

    # 전송과 같은 함수 — 새 AS 건 머리말("새 AS 접수 (N번째 AS)")까지 확인 창에 그대로 보인다.
    text, verdict = compose_as_push(order)
    return jsonify({
        'success': True,
        'text': text,
        'resend': verdict.resend,
        'files': files,
    })
