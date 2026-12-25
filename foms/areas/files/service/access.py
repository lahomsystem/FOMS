"""이 사람이 이 파일을 열어도 되는지 가리고, 열어 본 기록을 남긴다."""

from __future__ import annotations

import posixpath

from flask import g, request
from sqlalchemy import or_

from foms.core.db import get_db
from foms.services import audit_writer
from foms.services.attachment_visibility import include_deleted
from foms.services.files.list_thumb import LIST_THUMB_PREFIX, MID_THUMB_PREFIX
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order, OrderAttachment, ProductionInspectPhoto

_ACCESS_DENIED_MSG = "이 파일에 접근할 권한이 없습니다."
_FILE_NOT_FOUND_MSG = "파일을 찾을 수 없습니다."

#: ``access_logs.action`` 태그 (AUDIT-LOG T6). 조회 화면은 없다 — SQL 전용(스펙 §3-1).
ACTION_FILE_VIEW = "FILE_VIEW"
ACTION_FILE_DOWNLOAD = "FILE_DOWNLOAD"


def _user_id(user) -> int | None:
    try:
        return int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return None


def _deny_order_scope(user, order_id: int):
    """order_id 소유 order 를 read scope(:func:`user_can_read_order`)로 게이트."""
    order = get_db().query(Order).filter(Order.id == order_id).first()
    if not user_can_read_order(user, order):
        return 403, _ACCESS_DENIED_MSG
    return None


def _deny_draft_scope(user, owner_id: int):
    """``order-drafts/{user_id}/...`` 는 본인(또는 ADMIN/MANAGER)만 접근."""
    role = (getattr(user, "role", None) or "").strip().upper()
    if owner_id == _user_id(user) or role in ("ADMIN", "MANAGER"):
        return None
    return 403, _ACCESS_DENIED_MSG


def _deny_deleted_attachment(storage_key: str):
    """tombstone 된 첨부의 object key 면 404 로 막는다 (ATTACH-LIFE-01).

    canonical key 경로(``orders/<id>/...``)는 :func:`_deny_order_scope` 만 타고
    ``order_attachments`` 행을 **조회하지 않기 때문에**, 이 lookup 이 없으면 삭제된 첨부가
    blob purge 유예 기간 내내 그대로 열람된다. 전역 tombstone 필터는 살아있는 행만
    돌려주므로 여기서는 ``include_deleted`` opt-in 으로 삭제 행을 직접 찾는다.

    Args:
        storage_key: 요청된 object key 원문(본체 또는 썸네일 key).

    Returns:
        삭제된 첨부면 ``(404, message)``, 아니면 ``None``.
    """
    row = (
        include_deleted(
            get_db()
            .query(OrderAttachment.id)
            .filter(
                OrderAttachment.deleted_at.isnot(None),
                or_(OrderAttachment.storage_key == storage_key,
                    OrderAttachment.thumbnail_key == storage_key),
            )
        )
        .first()
    )
    if row is not None or _is_deleted_inspect_photo(storage_key):
        return 404, _FILE_NOT_FOUND_MSG
    return None


def _is_deleted_inspect_photo(storage_key: str) -> bool:
    """지운 최종 검수 사진(또는 그 작은 그림)의 key 인지 — 파일이 유예 기간에 남아 있어도 열리지 않게 한다."""
    folder, _, name = storage_key.rpartition("/")
    if not folder.endswith("/production"):
        return False  # 검수 사진은 이 폴더에만 있다 — 다른 파일은 쿼리를 더 하지 않는다
    keys = {storage_key}
    for prefix in (LIST_THUMB_PREFIX, MID_THUMB_PREFIX):
        if name.startswith(prefix):
            keys.add(f"{folder}/{name[len(prefix):].removesuffix('.jpg')}")
    return (get_db().query(ProductionInspectPhoto.id)
            .filter(ProductionInspectPhoto.storage_key.in_(keys), ProductionInspectPhoto.deleted_at.isnot(None))
            .first()) is not None


def _deny_file_access(storage_key: str):
    """view/thumb/download 공용 권한 게이트 (FILE-01).

    요청 key 의 소유 order 를 canonical key path 또는 attachment row 로 resolve 한 뒤
    order read scope 를 적용한다. resolve 되지 않는 raw/비정규 key 는 거부한다(arbitrary
    object 접근 차단). ``ponytail: order read scope 는 현재 order-무관 전역 read 이나
    per-order 확장 시 자동 적용되도록 chokepoint 로 order 를 load 한다``.

    Args:
        storage_key: 요청된 object key(``<path:storage_key>``).

    Returns:
        거부면 ``(status, message)``, 허용이면 ``None``.
    """
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return 403, _ACCESS_DENIED_MSG

    raw = (storage_key or "").strip()
    norm = posixpath.normpath(raw) if raw else ""
    canonical = bool(raw) and norm == raw and not norm.startswith(("..", "/"))
    if canonical:
        parts = norm.split("/")
        if len(parts) >= 2 and parts[1].isdigit():
            if parts[0] == "orders":
                denied = _deny_order_scope(user, int(parts[1]))
                if denied:
                    return denied
                # canonical 분기는 attachment row 를 안 보므로 tombstone 을 직접 판정한다.
                # read scope 통과 뒤에 두어 비인가 사용자에게 "삭제됨"을 알리지 않는다.
                return _deny_deleted_attachment(raw)
            if parts[0] == "order-drafts":
                return _deny_draft_scope(user, int(parts[1]))

    # legacy coverage gate: 비정규/미지원 namespace 는 attachment row 가 cover 해야 허용.
    # 이 조회는 전역 tombstone 필터를 그대로 받는다 — 삭제된 첨부는 여기서 안 잡히고
    # ``att is None`` 으로 떨어져 403 이 된다(별도 분기 불필요).
    att = (
        get_db()
        .query(OrderAttachment)
        .filter(or_(OrderAttachment.storage_key == raw,
                    OrderAttachment.thumbnail_key == raw))
        .first()
    )
    if att is None:
        return 403, _ACCESS_DENIED_MSG
    return _deny_order_scope(user, att.order_id)


def _order_id_from_key(storage_key: str) -> int | None:
    """canonical ``orders/<id>/...`` key 에서 주문 id 를 뽑는다.

    ``order-drafts/<user_id>/...`` 는 주문 id 가 아니므로 제외한다. 파싱 실패는 감사
    보조 정보 부재일 뿐이라 조용히 ``None`` 이다.

    Args:
        storage_key: 요청된 object key 원문.

    Returns:
        주문 id, 또는 canonical order key 가 아니면 ``None``.
    """
    parts = (storage_key or "").split("/")
    if len(parts) >= 2 and parts[0] == "orders" and parts[1].isdigit():
        return int(parts[1])
    return None


def _record_file_access(
    action: str, storage_key: str, *, dedupe_window_seconds: float | None = None
) -> None:
    """파일 접근 1건을 ``access_logs`` 에 독립 커밋한다 (AUDIT-LOG T6).

    파일 라우트는 GET 이라 본 트랜잭션 commit 이 없다 — 동승 기록은 teardown 에서 소실되므로
    전용 감사 engine 으로 즉시 커밋한다(:mod:`foms.services.audit_writer`). 기록 실패는
    writer 안에서 로그 후 흡수되며 파일 응답에 **절대** 영향을 주지 않는다.

    ``StorageAdapter.get_download_url`` 메서드 내부가 아니라 **라우트 호출부**에만 둔다 —
    그 메서드는 채널·WAM·admin 헬스체크 등 14곳이 호출하므로 내부 계측은 감사 테이블을
    비-사용자 트래픽으로 오염시킨다(스펙 §4 T6).

    Args:
        action: ``FILE_VIEW``/``FILE_DOWNLOAD``.
        storage_key: 접근 대상 object key.
        dedupe_window_seconds: dedupe 창(초). ``None`` 이면 매 건 기록.
    """
    user = getattr(g, "current_user", None)
    audit_writer.record_file_access(
        action,
        storage_key=storage_key,
        user_id=_user_id(user) if user is not None else None,
        ip=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
        order_id=_order_id_from_key(storage_key),
        dedupe_window_seconds=dedupe_window_seconds,
    )
