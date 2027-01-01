"""채널톡으로 보내다 실패했을 때의 답."""

from typing import Any

from foms.services.channel_client import may_have_been_sent

_PUSH_FAILED = "채널톡으로 보내지 못했습니다. 잠시 뒤 다시 해 주세요."
# 글은 들어갔는데 우리 기록만 실패했을 수 있다. 바로 다시 누르면 같은 글이 두 번 나간다.
_PUSH_UNSURE = "채널톡에 글이 올라갔는지 확인하지 못했습니다. 채널톡 방을 먼저 확인해 주세요."


def push_failure(exc: Exception, *, delivered: bool) -> tuple[dict[str, Any], int]:
    """보내다 실패했을 때의 답. 채널톡이 거절한 까닭은 그대로 알리고(502), 그 밖의 오류 글은 기록에만 남긴다(500).

    Args:
        exc: 보내다 난 예외.
        delivered: 글이 방에 들어간 것을 확인했는가.

    Returns:
        (응답 본문, HTTP 상태). 글이 이미 들어갔을 수 있으면(기록만 실패했거나 답을 못 받았다) 본문에
        ``maybe_sent: True`` 를 싣고 방부터 확인하라고 한다. 그 답은 늘 502 로 보낸다. 500 이면 공통 처리
        (``foms.platform.http``)가 본문을 바꿔 이 글이 사라진다.
    """
    if delivered or may_have_been_sent(exc):
        return {'success': False, 'message': _PUSH_UNSURE, 'error': _PUSH_UNSURE, 'maybe_sent': True}, 502
    if isinstance(exc, RuntimeError):
        reason = str(exc)
        return {'success': False, 'message': f'채널톡 API 오류: {reason}', 'error': reason}, 502
    return {'success': False, 'message': _PUSH_FAILED, 'error': _PUSH_FAILED}, 500
