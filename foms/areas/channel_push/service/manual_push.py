"""직원이 누른 보내기 한 번을 처음부터 끝까지 한다."""

import copy
import logging
import os
import traceback
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from foms.areas.channel_push.queries.push_slot import _try_claim_push_slot
from foms.areas.channel_push.schemas.limits import (
    _MAX_CHANGE_NOTE_LEN,
    _MAX_TEXT_LENGTH,
    _MIN_CHANGE_NOTE_LEN,
    _PUSH_SLOT_BUSY_MESSAGE,
    _RETIRED_GROUP_MESSAGE,
    _SERVER_COMPOSED_TEXT_KINDS,
    _SERVER_COMPOSED_WHEN_EMPTY_KINDS,
)
from foms.areas.channel_push.service.as_attachments import select_as_push_attachments
from foms.areas.channel_push.service.as_push_cycle import compose_as_push
from foms.areas.channel_push.service.dispatch import dispatch_order_event
from foms.areas.channel_push.service.draft_push import _infer_mime
from foms.areas.channel_push.service.drawing_attachments import (
    current_drawing_storage_keys,
    select_drawing_room_push_attachments,
)
from foms.areas.channel_push.service.drawing_room_message import build_drawing_room_push_text
from foms.areas.channel_push.service.manager_room import resolve_manager_room
from foms.areas.channel_push.service.measure_message import build_measure_push_text
from foms.areas.channel_push.service.policy import (
    ChannelGroupRetiredError,
    ChannelGroupUnconfiguredError,
    MAX_MANUAL_ATTACHMENTS,
    get_routing_group_id,
)
from foms.areas.channel_push.service.preview import _PREVIEW_CANDIDATE_MAX
from foms.areas.channel_push.service.push_record import _PUSH_KIND_CONFIG, _audit_channel_push, _record_push_metadata
from foms.core.channeltalk import is_configured
from foms.core.files import get_storage
from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from foms.services.orders.as_drawing_views import (
    ROOM_PUSH_HISTORY_KEY as AS_ROOM_PUSH_HISTORY_KEY,
    room_push_round,
    room_push_text as as_room_push_text,
)
from foms.services.orders.construction_type import partner_load_date
from models import Order, OrderAttachment

logger = logging.getLogger("foms.api.channel.channel_integration")
_FILENAME_FORBIDDEN = '\/:*?"<>|'


def _rename_drawing_room_files(files: list[dict], customer_name: str | None) -> list[dict]:
    """도면방 파일 이름을 '고객명+도면 번호'로 바꾼다. 한 장이어도 '고객명1', 여러 장이면
    '고객명1', '고객명2' … (확장자 유지). 번호는 현재 전달본 순서 = 도면 번호순."""
    base = ''.join(
        ch for ch in (customer_name or '').strip() if ch not in _FILENAME_FORBIDDEN and ch.isprintable()
    ).strip()
    if not base:
        return files
    renamed = []
    for idx, item in enumerate(files, start=1):
        original = item.get('fileName') or ''
        ext = os.path.splitext(original)[1]
        renamed.append({**item, 'fileName': f"{base}{idx}{ext}"})
    return renamed


def _attachment_disposition(filename: str) -> str:
    """한글 파일 이름도 깨지지 않는 Content-Disposition 값(RFC 6266 filename*)."""
    ext = os.path.splitext(filename)[1]
    ascii_fallback = (filename.encode('ascii', 'ignore').decode().strip() or 'drawing' + ext)
    ascii_fallback = ascii_fallback.replace('"', '')
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{quote(filename)}"


def _parse_attachment_ids(raw) -> tuple:
    """전송 확인창이 지정한 첨부 id 목록 파싱 → ``(ids | None, 오류문구 | None)``.

    ``None`` 반환은 "지정 없음"(서버 기본 선정 규칙 사용)이고, 빈 리스트는 "첨부 없이
    본문만 전송"이라는 명시적 선택이라 서로 구분한다.

    Args:
        raw: 요청 payload 의 ``attachment_ids`` 원값.

    Returns:
        (첨부 id 리스트 또는 None, 사용자 문구 또는 None).
    """
    if raw is None:
        return None, None
    if not isinstance(raw, list):
        return None, 'attachment_ids 는 배열이어야 합니다.'
    # 전송 상한(20)은 배열 **앞쪽**을 남기는 절단이다. 여기서 거절하면 확인창이
    # 21장을 골랐을 때 지정 순서가 아니라 요청 실패가 된다(AS-SORT-01).
    # 확인창 후보 상한 밖의 초대형 배열만 막는다.
    if len(raw) > _PREVIEW_CANDIDATE_MAX:
        return None, f'첨부는 한 번에 최대 {_PREVIEW_CANDIDATE_MAX}개까지 지정할 수 있습니다.'
    ids = []
    for item in raw:
        # bool 은 int 의 하위형이라 명시적으로 배제한다(True 가 1번 첨부로 통과하는 것 방지).
        if isinstance(item, bool) or not isinstance(item, int):
            return None, 'attachment_ids 는 첨부 id(정수) 배열이어야 합니다.'
        if item not in ids:
            ids.append(item)
    return ids, None


def _ensure_dispatch_sent(result: Any, push_kind: str) -> None:
    """
    Raise when ChannelTalk skipped the send without raising an error.

    ``dispatch_order_event(raise_on_error=True)`` 는 **예외만** 올린다. 전송 대상 그룹이
    비어 있으면 ``send_group_message`` 가 예외 없이 ``success=False`` 를 돌려주는데, 그때
    라우트가 그대로 200 을 내면 "보냈다고 나오는데 아무것도 안 간" 상태가 되고 push 이력에는
    ``message_id`` 없는 가짜 기록이 남는다 (CH-LATENT-01).

    Args:
        result: ``dispatch_order_event`` 반환 dict.
        push_kind: 로그에 남길 push 종류.

    Raises:
        RuntimeError: 전송이 수행되지 않았을 때. 라우트의 502 경로로 흐른다.
    """
    if isinstance(result, dict) and result.get('success'):
        return
    logger.error("[채널톡 %s푸쉬] 전송이 수행되지 않았다 (result=%s)", push_kind, result)
    raise RuntimeError('채널톡이 메시지를 보내지 않았습니다 (전송 대상 그룹 미지정 등).')


def _manager_room_stop_message(db, order) -> str | None:
    """도면방 PUSH 전에 확인받아야 할 담당자 문제가 있으면 안내 문구를, 없으면 ``None``.

    운영 실측(2026-10-20~30): 개인방을 놓친 건은 전부 "누른 순간 담당자가 비었거나 계정
    이름과 달랐던" 주문이었고, 담당자를 나중에 넣어도 다시 보내지 않으면 영업 개인방엔
    끝내 안 갔다. 그래서 도면팀이 담당자 칸만 고치면 풀리는 경우(비었음·계정 없는 이름)는
    보내기 전에 멈춘다. 방 미등록·겸직 충돌은 관리자 설정 문제라 막지 않는다.

    파라미터:
        db: 요청 스코프 세션.
        order: 대상 주문.
    반환: 화면 확인창에 띄울 한글 문구 또는 ``None``.
    """
    lookup = resolve_manager_room(db, order)
    if lookup.reason == 'no_manager':
        return '이 주문에 담당자가 비어 있어 영업 담당자 개인방으로는 도면이 가지 않습니다.'
    if lookup.missing_users:
        missing = ', '.join(lookup.missing_users)
        return (
            f"담당자 칸의 '{missing}' 와 이름이 같은 사용자 계정이 없어 "
            '그 사람 개인방으로는 도면이 가지 않습니다.'
        )
    return None


def run_manual_push(db, payload: dict, actor, *, pushed_by_name: str | None = None) -> tuple[dict, int]:
    """수동 채널톡 PUSH 한 건(글 · 첨부 고르기 → 전송 → 이력 · 감사 기록). ERP 라우트와 협력사 API 가 같이 쓴다.

    권한(누가 이 주문을 보낼 수 있나)은 호출자가 먼저 판정한다 — 여기서는 주문 존재 · 설정 · 재전송 메모 ·
    동시 클릭만 본다(협력사 주문 화면 PUSH, 사용자 결정 2026-10-29).

    Args:
        db: 요청 세션(성공하면 이력 기록과 함께 commit 된다).
        payload: ``order_id`` · ``text`` · ``push_kind`` · ``change_note`` · (AS) ``attachment_ids`` ·
            (도면방) ``allow_without_manager_room`` — 담당자 개인방을 못 찾아도(담당자 비었음·계정 없음)
            공용방에만 보낸다. 없으면 409 ``manager_room_unresolved`` 로 멈춰 화면이 확인을 받는다.
        actor: 보내는 사용자(감사 · 이력 actor).
        pushed_by_name: 이력에 남길 보낸 사람 표시명(없으면 ``actor.name``).

    Returns:
        (응답 본문 dict, HTTP 상태).
    """
    try:
        order_id = payload.get('order_id')
        text = (payload.get('text') or '').strip()
        push_kind = payload.get('push_kind') or 'measurement'
        change_note = (payload.get('change_note') or '').strip()

        if push_kind not in _PUSH_KIND_CONFIG:
            return {'success': False, 'message': f'지원하지 않는 push_kind: {push_kind}'}, 400
        kind_config = _PUSH_KIND_CONFIG[push_kind]
        # 완료 주문 AS 도면 도면방 PUSH(설계서 2026-11-11-as-drawing-after-completion D4): 같은 도면방 길(공용방 ·
        # 담당자 개인방)로 보내되 본문 앞에 [AS], 첨부는 AS 차수 파일, 이력은 따로 둔다(원래 도면 이력과 안 섞는다).
        as_room = push_kind == 'drawing_room' and payload.get('as_drawing') is True
        if as_room:
            kind_config = {**kind_config, 'history_key': AS_ROOM_PUSH_HISTORY_KEY}

        if not order_id:
            return {'success': False, 'message': 'order_id가 없습니다.'}, 400
        # AS·도면방 본문은 서버가 저장된 주문으로 조립한다(SSOT). ERP 폼·AS 대시보드·
        # 도면 워크벤치·도면 마법사 어느 쪽에서 쏘든 같은 문구가 나가야 하므로 클라이언트가
        # 보낸 text 는 이 경로에서 신뢰하지 않는다.
        server_composes = push_kind in _SERVER_COMPOSED_TEXT_KINDS or (
            push_kind in _SERVER_COMPOSED_WHEN_EMPTY_KINDS and not text
        )
        if not server_composes:
            if not text:
                return {'success': False, 'message': '전송할 텍스트가 없습니다. 변환 버튼을 먼저 누르거나 내용을 입력해주세요.'}, 400
            if len(text) > _MAX_TEXT_LENGTH:
                return {'success': False, 'message': f'텍스트가 너무 깁니다 (최대 {_MAX_TEXT_LENGTH}자).'}, 400

        if not is_configured():
            msg = '채널톡 환경변수(CHANNEL_APP_SECRET, CHANNEL_ID)가 서버에 설정되지 않았습니다.'
            return {'success': False, 'message': msg, 'error': msg}, 503

        try:
            group_id = get_routing_group_id('manual', {'push_kind': push_kind})
        except ChannelGroupUnconfiguredError as exc:
            msg = f'{exc.env_name} 환경변수가 설정되지 않았습니다.'
            logger.warning("[채널톡 수동푸쉬] 방 번호 미설정 — 안 보냄 (env=%s, push_kind=%s)", exc.env_name, push_kind)
            return {'success': False, 'message': msg, 'error': msg}, 503
        except ChannelGroupRetiredError as exc:
            logger.info("[채널톡 수동푸쉬] retired group blocked (group_id=%s, push_kind=%s)", exc.group_id, push_kind)
            return {
                'success': False,
                'message': _RETIRED_GROUP_MESSAGE,
                'error': _RETIRED_GROUP_MESSAGE,
            }, 410
        if not group_id:
            env_name = kind_config['group_env']
            msg = f'{env_name} 환경변수가 설정되지 않았습니다.'
            return {'success': False, 'message': msg, 'error': msg}, 503

        order = db.query(Order).filter(Order.id == int(order_id), Order.active_filter()).first()
        if not order:
            return {'success': False, 'message': f'주문 #{order_id}을 찾을 수 없습니다.'}, 404

        if push_kind == 'drawing_room' and payload.get('allow_without_manager_room') is not True:
            stop_message = _manager_room_stop_message(db, order)
            if stop_message:
                return {
                    'success': False,
                    'message': stop_message,
                    'error': 'manager_room_unresolved',
                }, 409

        # 동시 클릭 직렬화: is_resend 판정 전에 (주문, push 종류) 슬롯을 잡는다.
        if not _try_claim_push_slot(db, order.id, push_kind):
            return {
                'success': False,
                'message': _PUSH_SLOT_BUSY_MESSAGE,
                'error': 'push_in_progress',
            }, 409

        # AS 는 본문과 "다시 보내기인가"를 한 함수로 정한다 — 미리 보기와 같은 글 · 같은 판정.
        as_verdict = None
        if push_kind == 'as':
            text, as_verdict = compose_as_push(order)
            if not text:
                return {
                    'success': False,
                    'message': 'AS 접수 내용이 없습니다. AS 접수를 먼저 등록한 뒤 다시 시도해주세요.',
                }, 400
            if len(text) > _MAX_TEXT_LENGTH:
                return {
                    'success': False,
                    'message': f'AS 접수 내용이 너무 깁니다 (최대 {_MAX_TEXT_LENGTH}자).',
                }, 400

        as_round = None
        if as_room:
            as_round = room_push_round(order.structured_data or {})
            if as_round is None:
                return {
                    'success': False,
                    'message': '도면방에 보낼 AS 도면이 없습니다. AS 도면을 먼저 보내 주세요.',
                }, 400
        if push_kind == 'drawing_room':
            text = build_drawing_room_push_text(order)
            if text and as_round is not None:
                text = as_room_push_text(text, order.structured_data or {}, as_round)
            if not text:
                return {
                    'success': False,
                    'message': '주문 정보가 비어 있어 도면방에 보낼 본문을 만들 수 없습니다.',
                }, 400
            if len(text) > _MAX_TEXT_LENGTH:
                return {
                    'success': False,
                    'message': f'도면방 본문이 너무 깁니다 (최대 {_MAX_TEXT_LENGTH}자).',
                }, 400

        if push_kind in _SERVER_COMPOSED_WHEN_EMPTY_KINDS and server_composes:
            text = build_measure_push_text(order.structured_data or {}, load_date=partner_load_date(order))
            if len(text) > _MAX_TEXT_LENGTH:
                return {
                    'success': False,
                    'message': f'실측 PUSH 본문이 너무 깁니다 (최대 {_MAX_TEXT_LENGTH}자).',
                }, 400

        # 이전 푸쉬 이력 확인 (push_kind별 분리)
        sd = copy.deepcopy(order.structured_data or {})
        prev_push = sd.get(kind_config['history_key']) or {}
        is_resend = bool(prev_push.get('pushed'))
        # AS 는 건(cycle)까지 본다 — 새 AS 건의 첫 PUSH 는 이력이 있어도 다시 보내기가 아니다.
        if as_verdict is not None:
            is_resend = as_verdict.resend

        if is_resend:
            if len(change_note) < _MIN_CHANGE_NOTE_LEN:
                return {
                    'success': False,
                    'message': f'재전송 시 변경 내용을 {_MIN_CHANGE_NOTE_LEN}자 이상 입력해주세요.',
                }, 400
        else:
            change_note = ''

        if change_note and len(change_note) > _MAX_CHANGE_NOTE_LEN:
            return {
                'success': False,
                'message': f'변경 내용은 최대 {_MAX_CHANGE_NOTE_LEN}자까지 입력할 수 있습니다.',
            }, 400

        # 해당 분류 첨부파일만. AS 기본 선정은 select_as_push_attachments 가
        # sort_order(없으면 id) 순으로 돌려준다. explicit ids 는 **배열 순서 그대로**.
        # 교체된 옛 도면 행은 뺀다 — 고객컨펌 완료가 지우지 않게 된 뒤(2026-09-29) 남는 행이라
        # 발주 PUSH(도면 첨부 전량)가 옛 도면을 발주방으로 보내게 된다.
        attachments = (
            exclude_superseded_drawing_rows(db.query(OrderAttachment), {order.id: sd})
            .filter(
                OrderAttachment.order_id == order.id,
                OrderAttachment.category == kind_config['category'],
            )
            .order_by(OrderAttachment.id.asc())
            .all()
        )
        if push_kind == 'drawing':
            # 발주방에는 우리 최종 도면만 — 협력사가 처음 올린 초안(partner_draft 폴더)은 뺀다(사용자 결정 2026-10-29).
            attachments = [a for a in attachments if '/partner_draft/' not in (a.storage_key or '')]

        # AS 는 "이번 건의 최신 첨부"만 보낸다(AS-FRESH-01). 전량 발사는 옛 사진 혼입 +
        # 상한 20장을 오래된 것부터 채우는 최신 탈락을 함께 일으켰다. 클라이언트가
        # attachment_ids 를 지정하면(전송 확인창) 그 선택이 우선하되, 소속은 서버가 재검증한다.
        if push_kind == 'as':
            explicit_ids, id_error = _parse_attachment_ids(payload.get('attachment_ids'))
            if id_error:
                return {'success': False, 'message': id_error}, 400
            if explicit_ids is not None:
                allowed = {att.id: att for att in attachments}
                unknown = [i for i in explicit_ids if i not in allowed]
                if unknown:
                    return {
                        'success': False,
                        'message': '이 주문의 AS 첨부가 아닌 파일이 포함됐습니다.',
                    }, 400
                # AS-SORT-01: 확인창이 보낸 배열 순서 = 채널톡 dto.files 순서.
                # id 로 다시 정렬하면 지정 순서가 사라진다.
                attachments = [allowed[i] for i in explicit_ids]
            else:
                attachments = select_as_push_attachments(
                    sd, attachments, sd.get(kind_config['history_key'])
                )
        elif as_round is not None:
            # AS 차수 파일은 첨부 행이 없다(R2 전용) — key 로 같은 모양의 보낼 거리를 만든다.
            attachments = [
                SimpleNamespace(id=0, storage_key=str(f.get('key') or ''), filename=f.get('filename') or 'AS.png',
                                file_type='image')
                for f in (as_round.get('files') or []) if isinstance(f, dict) and f.get('key')
            ][:MAX_MANUAL_ATTACHMENTS]
        elif push_kind == 'drawing_room':
            # 도면방은 category='drawing' 전량이 아니라 **현재 전달본**만 보낸다. 전달할
            # 때마다 category 가 'drawing' 으로 표시되므로 옛 전달본 첨부행이 남아 있다.
            current_keys = current_drawing_storage_keys(order)
            if not current_keys:
                return {
                    'success': False,
                    'message': '전달된 도면이 없습니다. 도면을 먼저 전달한 뒤 도면방 PUSH 를 눌러주세요.',
                }, 400
            attachments = select_drawing_room_push_attachments(order, attachments)
            if not attachments:
                # 옛 전달본은 첨부행이 지워졌을 수 있다 — "전달 안 함"과 다른 상황이므로
                # 문구도 다르게 안내한다(첫 문구를 쓰면 전달했는데 안 했다고 말하게 된다).
                logger.warning(
                    "[채널톡 도면방푸쉬] 전달본 key 는 있으나 첨부행 교집합 0 (order_id=%s)",
                    order.id,
                )
                return {
                    'success': False,
                    'message': '현재 전달본 도면을 첨부 목록에서 찾지 못했습니다. 도면을 다시 전달한 뒤 시도해주세요.',
                }, 400

        storage = get_storage()
        files = []
        sent_attachment_ids = []
        sent_attachment_keys = []
        for att in attachments:
            if not att.storage_key:
                continue
            url = storage.get_download_url(att.storage_key, expires_in=3600)
            if url:
                files.append({
                    'fileName': att.filename or 'file',
                    'url': url,
                    'mime': _infer_mime(att.filename or '', att.file_type or 'image'),
                })
                sent_attachment_ids.append(att.id)
                sent_attachment_keys.append(att.storage_key)
        # 지정 순서의 앞 20장만 전송(AS-SORT-01). provenance 와 files 를 같은 자리에서
        # 자른다 — dispatch 의 apply_attachment_policy 도 files[:20] 이지만, 여기까지
        # 21장을 넘기면 이력과 실제 전송이 어긋날 수 있다.
        files = files[:MAX_MANUAL_ATTACHMENTS]
        sent_attachment_ids = [] if as_round is not None else sent_attachment_ids[:MAX_MANUAL_ATTACHMENTS]
        sent_attachment_keys = sent_attachment_keys[:MAX_MANUAL_ATTACHMENTS]
        if push_kind == 'drawing_room':
            # 채널톡은 dto.fileName 이 아니라 내려받은 응답의 이름으로 저장한다 — 서명 URL 에
            # Content-Disposition 을 실어 R2 가 고객명 파일 이름으로 응답하게 한다.
            renamed = _rename_drawing_room_files(files, order.customer_name)
            if renamed is not files:
                for item, key in zip(renamed, sent_attachment_keys):
                    url = storage.get_download_url(
                        key,
                        expires_in=3600,
                        response_content_disposition=_attachment_disposition(item['fileName']),
                    )
                    if url:
                        item['url'] = url
            files = renamed

        current_user = actor
        pushed_by_name = pushed_by_name or (current_user.name if current_user else None)

        # DispatchService를 통해 전송 (CT-A-04)
        dispatch_data = {
            'order_id': order.id,
            'customer_name': order.customer_name,
            'text': text,
            'is_retry': is_resend,
            'change_note': change_note,
            'files': files,
            'push_kind': push_kind,
            'pushed_by_name': pushed_by_name,
        }

        result = dispatch_order_event(
            event_type='manual',
            data=dispatch_data,
            raise_on_error=True
        )
        _ensure_dispatch_sent(result, push_kind)

        # 도면방 PUSH 는 담당자 개인 도면방에도 같은 본문·같은 첨부로 함께 나간다.
        # 개인방을 못 찾거나 그쪽 전송이 실패해도 공용방 전송은 이미 끝났으므로
        # 되돌리지 않는다 — 무슨 일이 있었는지 응답으로 정직하게 알린다.
        manager_room_note = None
        manager_room_sent = False
        manager_room_group_id = None
        manager_room_group_ids: list[str] = []
        if push_kind == 'drawing_room':
            lookup = resolve_manager_room(db, order)
            manager_room_group_id = lookup.group_id
            # 담당자가 여럿이면 사람마다 개인방으로 보낸다. 한 방이 실패해도 나머지는 보낸다.
            failed_rooms: list[str] = []
            for room_group_id in lookup.group_ids:
                try:
                    room_result = dispatch_order_event(
                        event_type='manual',
                        data={**dispatch_data, 'group_id': room_group_id},
                        raise_on_error=True,
                    )
                    _ensure_dispatch_sent(room_result, push_kind)
                    manager_room_group_ids.append(room_group_id)
                except Exception as exc:  # noqa: BLE001 - 공용방은 이미 나갔다
                    logger.error(
                        "[채널톡 도면방] 담당자 개인방 전송 실패 (order=%s, manager=%s, group=%s): %s",
                        order.id, lookup.manager_name, room_group_id, exc, exc_info=True,
                    )
                    failed_rooms.append(room_group_id)
            # 일부만 찾은 경우(partial)는 찾은 방이 다 나갔어도 "전부 보냄" 이 아니다.
            manager_room_sent = bool(lookup.group_ids) and not failed_rooms and not lookup.message
            if failed_rooms:
                manager_room_note = (
                    f"도면방에는 보냈지만 담당자 '{lookup.manager_name}' 개인방 전송이 "
                    f"{len(failed_rooms)}곳 실패했습니다."
                )
            else:
                manager_room_note = lookup.message

        # 전송 성공 후 push 결과·metadata 를 typed command 로 원자 기록한다(push_kind별 분리):
        # structured_data 이력 + mutation_version bump + receipt + OrderEvent 1 + dedupe enqueue.
        outcome = _record_push_metadata(
            db,
            order=order,
            history_key=kind_config['history_key'],
            push_kind=push_kind,
            group_id=group_id,
            result=result,
            is_resend=is_resend,
            change_note=change_note,
            pushed_by_name=pushed_by_name,
            actor_user_id=current_user.id if current_user else None,
            attachment_ids=sent_attachment_ids,
            as_cycle_id=as_verdict.cycle_id if as_verdict is not None else None,
        )

        _audit_channel_push(order, push_kind, is_resend,
                            actor_user_id=current_user.id if current_user else None,
                            files_count=len(files),
                            manager_room_group_id=manager_room_group_id,
                            manager_room_group_ids=(manager_room_group_ids or None),
                            manager_room_sent=(manager_room_sent if push_kind == 'drawing_room' else None))
        response = {'success': True, 'files_count': len(files), **outcome.version_step()}
        if push_kind == 'drawing_room':
            response['manager_room_sent'] = manager_room_sent
            if manager_room_note:
                response['message'] = manager_room_note
        return response, 200

    except RuntimeError as e:
        # 채널톡 API 레벨 오류 (토큰 발급 실패, API 거부 등)
        err_msg = str(e)
        logger.error("[채널톡 수동푸쉬] RuntimeError: %s", err_msg)
        return {'success': False, 'message': f'채널톡 API 오류: {err_msg}', 'error': err_msg}, 502

    except Exception as e:
        err_msg = str(e)
        logger.error("[채널톡 수동푸쉬] 예외: %s\n%s", err_msg, traceback.format_exc())
        return {'success': False, 'message': f'서버 오류: {err_msg}', 'error': err_msg}, 500
