"""단계를 넘기 전에 보는 문."""

from __future__ import annotations


def punch_or_return(blocked, code: str, override, punched: list):
    """막을 것인지에 관리자 넘기기를 함께 본다.

    막을 까닭이 없으면 None. 있는데 관리자 넘기기가 아니면 거절하는 답을 그대로 주고, 관리자 넘기기면 건너뛴 코드를
    ``punched`` 에 적고 None 을 준다.
    """
    if blocked is None:
        return None
    if override is None:
        return blocked
    punched.append(code)
    return None
