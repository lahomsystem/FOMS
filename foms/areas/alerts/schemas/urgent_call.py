"""급한 호출 창에서 고른 사람과 적은 까닭을 검사한다."""

from __future__ import annotations

from typing import Any

#: 한 번에 부를 수 있는 사람 수
MAX_TARGETS = 500
#: 까닭 글자 수
MAX_MESSAGE_LENGTH = 500


def read_call(data: dict[str, Any], sender_id: int) -> tuple[list[int], str]:
    """부를 사람 번호(고른 차례대로, 겹친 것은 한 번만)와 까닭. 잘못 적었으면 화면에 보일 글로 ``ValueError`` 를 낸다."""
    if "target_user_ids" in data and "target_user_id" in data:
        raise ValueError("호출 대상은 한 가지 형식으로 보내주세요.")
    raw = data.get("target_user_ids") if "target_user_ids" in data else [data.get("target_user_id")]
    if not isinstance(raw, list) or not raw or len(raw) > MAX_TARGETS:
        raise ValueError("호출 대상은 1명 이상 500명 이하로 선택해주세요.")
    ids = list(dict.fromkeys(_target_id(value, sender_id) for value in raw))
    return ids, _reason(data.get("message", ""))


def _target_id(value: Any, sender_id: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError("올바르지 않은 사용자입니다.")
    if isinstance(value, str) and (not value.isascii() or not value.isdecimal() or len(value) > 19):
        raise ValueError("올바르지 않은 사용자입니다.")
    uid = int(value)
    if not 0 < uid <= 2**63 - 1:
        raise ValueError("올바르지 않은 사용자입니다.")
    if uid == sender_id:
        raise ValueError("자기 자신은 호출할 수 없습니다.")
    return uid


def _reason(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("호출 사유를 입력해주세요.")
    text = value.strip()
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ValueError("메시지는 500자 이내여야 합니다.")
    return text
