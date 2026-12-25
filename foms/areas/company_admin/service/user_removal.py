"""계정을 끄거나 지우기 전에, 그 사람을 가리키는 자료를 정리한다.

정리할 칸은 아래 네 목록에 적는다. ``users.id`` 를 가리키는 칸이 모두 들어 있지는 않다. 목록에 없는 칸은
DB 가 알아서 비우거나 지우고, 그런 규칙도 없는 칸에 값이 있으면 줄을 지울 때 외래 키 오류로 막힌다.

- 누가 했는지 적은 기록: 계정을 끌 때는 그대로 둔다. 줄을 지울 때만 비운다.
- 지금 맡은 사람을 적은 칸: 끌 때도 지울 때도 비운다.
- 그 사람이 없으면 뜻이 없는 줄: 함께 지운다.
- 비울 수 없는 기록: 하나라도 있으면 줄을 지우지 못한다.
"""

from __future__ import annotations

import secrets
from typing import Any

from foms.services.common.table_version_counter import mark_tables_dirty
from foms.services.security.password_policy import set_strong_password
from models import (
    AccessLog,
    AddressLearningRequest,
    AuthRateKeyState,
    ChannelCreateFlag,
    ChannelInboundKeyState,
    ChannelManagerLink,
    FeatureCutoverMarker,
    InstallationWorker,
    Notification,
    NotificationEvent,
    NotificationPushSubscription,
    NotificationUserState,
    OpsApprovalRequest,
    OrderAssignment,
    OrderAttachment,
    OrderEstimate,
    OrderEvent,
    OrderInstallationAssignment,
    OrderMutationReceipt,
    OrderTask,
    SecurityLog,
    SecurityPrincipalVersion,
    SecuritySigningState,
    SystemSettingReceipt,
    UploadDraft,
    WDCLinkRuntimeState,
)

__all__ = [
    "anonymized_deactivated_username",
    "deactivate_user_preserving_audit",
    "detach_user_references_for_deactivate",
    "detach_user_references_for_delete",
]


class UserDeletionBlockedError(RuntimeError):
    """비울 수도 함께 지울 수도 없는 기록이 그 사람을 가리켜서 줄을 지우지 못한다.

    가입 신청을 거절해 줄을 지울 때만 난다. 계정을 끌 때는 줄이 남으므로 나지 않는다.
    """


#: 누가 했는지 적은 칸. 계정을 꺼도 비우지 않는다. 파일을 올린 사람도 여기에 든다.
_AUDIT_ACTOR_USER_REFERENCE_FIELDS: tuple[tuple[Any, str], ...] = (
    (SecurityLog, "user_id"),
    (OrderEvent, "created_by_user_id"),
    (AccessLog, "user_id"),
    (OrderAttachment, "user_id"),
)

#: 지금 맡은 사람이나 받을 사람을 적은 칸. 계정을 끄거나 지울 때 비운다.
_OPERATIONAL_USER_REFERENCE_FIELDS: tuple[tuple[Any, str], ...] = (
    (OrderTask, "owner_user_id"),
    (Notification, "created_by_user_id"),
    (Notification, "read_by_user_id"),
    (Notification, "target_user_id"),
    (OrderEstimate, "created_by_user_id"),
    (ChannelManagerLink, "user_id"),
    (ChannelManagerLink, "deactivated_by_user_id"),
    (NotificationEvent, "actor_user_id"),
    (NotificationEvent, "recipient_user_id"),
    (OpsApprovalRequest, "approved_by_user_id"),
    (OrderAssignment, "released_by_user_id"),
    (AddressLearningRequest, "requested_by_user_id"),
    (UploadDraft, "created_by_user_id"),
    # 하나뿐인 설정 줄이라 지우지 않고, 고친 사람만 비운다.
    (WDCLinkRuntimeState, "updated_by_admin_user_id"),
    (SecuritySigningState, "updated_by_admin_user_id"),
    (AuthRateKeyState, "updated_by_admin_user_id"),
    (ChannelInboundKeyState, "updated_by_admin_user_id"),
    (ChannelCreateFlag, "updated_by_admin_user_id"),
    # 시공자 줄은 계정이 없어져도 배정이 계속 가리키므로 남긴다.
    (InstallationWorker, "user_id"),
    (OrderInstallationAssignment, "assigned_by_user_id"),
    (OrderInstallationAssignment, "released_by_user_id"),
)

#: 줄을 지울 때 비우는 칸. 가리킬 사람이 없어지므로 누가 했는지 적은 칸까지 비운다.
_NULLABLE_USER_REFERENCE_FIELDS: tuple[tuple[Any, str], ...] = (
    _OPERATIONAL_USER_REFERENCE_FIELDS + _AUDIT_ACTOR_USER_REFERENCE_FIELDS
)

#: 그 사람이 없으면 뜻이 없는 줄. 계정을 끄거나 지울 때 함께 지운다.
_DELETE_USER_REFERENCE_FIELDS: tuple[tuple[Any, str], ...] = (
    (NotificationPushSubscription, "user_id"),  # 그 사람의 기기
    (SecurityPrincipalVersion, "user_id"),  # 사람마다 한 줄이고 비울 수 없는 칸이다
    # 같은 저장을 두 번 하지 않으려고 하루쯤 두는 줄이다. 그 사람이 다시 보낼 일이 없다.
    (SystemSettingReceipt, "actor_user_id"),
    (OrderMutationReceipt, "actor_user_id"),
)

#: 비울 수도 함께 지울 수도 없는 칸과, 화면에 보일 까닭.
_BLOCKING_USER_REFERENCE_FIELDS: tuple[tuple[Any, str, str], ...] = (
    # DB 가 고치거나 지우는 것을 막아 둔 줄이다.
    (FeatureCutoverMarker, "approved_by_admin_user_id", "되돌릴 수 없는 시스템 설정 승인 이력"),
    # 지우면 누가 맡은 주문인지가 사라진다.
    (OrderAssignment, "user_id", "주문 배정"),
    (OrderAssignment, "assigned_by_user_id", "주문 배정 실행 이력"),
)

#: 끈 계정의 아이디 앞에 붙이는 말. ``deleted_<번호>_<원래 아이디>`` 꼴이라 겹치지 않고, 원래 아이디는 바로 다시 쓸 수 있다.
_DEACTIVATED_USERNAME_PREFIX = "deleted"

#: 아이디의 최대 글자 수. 넘으면 뒤를 자른다.
_DEACTIVATED_USERNAME_MAX_LENGTH = 100

#: 목록과 기록 화면에 보일 이름.
_DEACTIVATED_NAME = "탈퇴 사용자"

#: 아무도 모르는 비밀번호를 만들 때 쓰는 난수의 바이트 수.
_UNRECOVERABLE_SECRET_BYTES = 48


def _assert_no_blocking_user_references(db: Any, user_id: int) -> None:
    """비울 수 없는 기록이 그 사람을 가리키는지 본다.

    Raises:
        UserDeletionBlockedError: 그런 기록이 하나라도 있다. 무엇이 남았는지 글에 담는다.
    """
    reasons = [
        reason
        for model, column_name, reason in _BLOCKING_USER_REFERENCE_FIELDS  # perf-ok
        if db.query(model).filter(getattr(model, column_name) == user_id).count()
    ]
    if reasons:
        raise UserDeletionBlockedError(
            f"이 사용자는 {', '.join(reasons)}이(가) 남아 있어 삭제할 수 없습니다. "
            "계정 비활성화를 사용하세요."
        )


def _detach_notification_user_states(db: Any, user_id: int) -> dict[str, int]:
    """그 사람의 알림 상태 줄을 지운다. 알림 기록은 남기고 상태를 가리키던 칸만 비운다.

    그 칸은 DB 가 알아서 비워 주지 않는다. 먼저 비우지 않으면 상태 줄을 지울 때 막힌다.

    Returns:
        ``{"테이블.칸": 고친 줄 수}``. 상태 줄이 없으면 비어 있다.
    """
    state_ids = [
        state_id
        for (state_id,) in db.query(NotificationUserState.id)
        .filter(NotificationUserState.user_id == user_id)
        .all()
    ]  # perf-ok: single-user notification state ids
    if not state_ids:
        return {}

    unlinked = (
        db.query(NotificationEvent)
        .filter(NotificationEvent.user_state_id.in_(state_ids))
        .update({NotificationEvent.user_state_id: None}, synchronize_session=False)
    )
    deleted = (
        db.query(NotificationUserState)
        .filter(NotificationUserState.id.in_(state_ids))
        .delete(synchronize_session=False)
    )
    return {
        "notification_events.user_state_id": unlinked or 0,
        "notification_user_states.user_id": deleted or 0,
    }


def _nullify_references(
    db: Any,
    fields: tuple[tuple[Any, str], ...],
    user_id: int,
    summary: dict[str, int],
) -> None:
    """``fields`` 에 적힌 칸 가운데 그 사람을 가리키는 것을 비우고, 고친 줄 수를 ``summary`` 에 더한다."""
    for model, column_name in fields:  # perf-ok
        column = getattr(model, column_name)
        # 한꺼번에 고치는 update() 는 바뀐 표를 저절로 알리지 않으므로 여기서 알린다.
        mark_tables_dirty(db, model.__tablename__)
        count = (
            db.query(model)
            .filter(column == user_id)
            .update({column: None}, synchronize_session=False)
        )
        summary[f"{model.__tablename__}.{column_name}"] = count or 0


def _delete_references(
    db: Any,
    fields: tuple[tuple[Any, str], ...],
    user_id: int,
    summary: dict[str, int],
) -> None:
    """``fields`` 에 적힌 칸이 그 사람을 가리키는 줄을 지우고, 지운 줄 수를 ``summary`` 에 더한다."""
    for model, column_name in fields:  # perf-ok
        column = getattr(model, column_name)
        # 한꺼번에 지우는 delete() 도 바뀐 표를 저절로 알리지 않는다.
        mark_tables_dirty(db, model.__tablename__)
        count = (
            db.query(model)
            .filter(column == user_id)
            .delete(synchronize_session=False)
        )
        summary[f"{model.__tablename__}.{column_name}"] = count or 0


def detach_user_references_for_delete(db: Any, user_id: int) -> dict[str, int]:
    """사용자 줄을 지우기 바로 전에, 그 사람을 가리키는 것을 모두 비우거나 지운다. 저장은 부른 쪽이 한다.

    가입 신청을 거절할 때만 부른다. 누가 했는지 적은 칸까지 비우기 때문이다. 관리자가 계정을 '삭제'하면 줄을
    지우지 않고 :func:`detach_user_references_for_deactivate` 와 :func:`deactivate_user_preserving_audit` 로 끈다.

    Returns:
        ``{"테이블.칸": 고친 줄 수}``.

    Raises:
        UserDeletionBlockedError: 비울 수 없는 기록이 남아 있다. 이때는 아무것도 고치지 않는다.
    """
    _assert_no_blocking_user_references(db, user_id)

    summary: dict[str, int] = {}
    summary.update(_detach_notification_user_states(db, user_id))
    _nullify_references(db, _NULLABLE_USER_REFERENCE_FIELDS, user_id, summary)
    _delete_references(db, _DELETE_USER_REFERENCE_FIELDS, user_id, summary)
    return summary


def detach_user_references_for_deactivate(db: Any, user_id: int) -> dict[str, int]:
    """계정을 끄기 전에, 지금 맡은 사람을 적은 칸만 비운다. 저장은 부른 쪽이 한다.

    사용자 줄이 남으므로 누가 했는지 적은 칸과 알림 상태는 그대로 둔다. 비울 수 없는 기록이 있어도 막지 않는다.

    Returns:
        ``{"테이블.칸": 고친 줄 수}``.
    """
    summary: dict[str, int] = {}
    _nullify_references(db, _OPERATIONAL_USER_REFERENCE_FIELDS, user_id, summary)
    _delete_references(db, _DELETE_USER_REFERENCE_FIELDS, user_id, summary)
    return summary


def anonymized_deactivated_username(user_id: int, username: str | None) -> str:
    """끈 계정에 붙일 아이디 ``deleted_<번호>_<원래 아이디>`` 를 만든다.

    원래 아이디를 다른 사람이 바로 쓸 수 있게 비우면서, 기록 화면에서는 누구였는지 알아볼 수 있게 한다.
    """
    prefix = f"{_DEACTIVATED_USERNAME_PREFIX}_{user_id}_"
    room = max(_DEACTIVATED_USERNAME_MAX_LENGTH - len(prefix), 0)
    return f"{prefix}{(username or '')[:room]}"


def deactivate_user_preserving_audit(user: Any) -> dict[str, Any]:
    """계정을 끄고 이름과 아이디를 가린다. 저장은 부른 쪽이 기록과 함께 한다.

    사용자 줄을 남기므로 누가 했는지 적은 기록이 끊기지 않는다. 아무도 모르는 비밀번호로 바꿔 두어서,
    나중에 실수로 다시 켜도 그 계정으로는 들어올 수 없다. 이미 끈 계정에 다시 불러도 아이디가 더 길어지지 않는다.

    Returns:
        보안 기록에 남길 값. 끄기 전과 뒤의 아이디, 끄기 전의 이름, 켜져 있었는지.
    """
    username_before = user.username
    name_before = user.name
    was_active = bool(user.is_active)

    prefix = f"{_DEACTIVATED_USERNAME_PREFIX}_{user.id}_"
    if not (username_before or "").startswith(prefix):
        user.username = anonymized_deactivated_username(user.id, username_before)
    user.name = _DEACTIVATED_NAME
    user.is_active = False
    set_strong_password(user, f"a1{secrets.token_urlsafe(_UNRECOVERABLE_SECRET_BYTES)}")

    return {
        "user_id": user.id,
        "username_before": username_before,
        "username_after": user.username,
        "name_before": name_before,
        "was_active": was_active,
    }
