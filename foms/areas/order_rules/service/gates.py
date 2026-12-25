"""단계를 넘기 전에 보는 문."""

from __future__ import annotations


def punch_or_return(blocked, code: str, override, punched: list):
    """업무 게이트 판정을 관리자 강제 진행과 합친다.

    막히지 않았으면 None. 막혔는데 override 가 없으면 거부 응답을 그대로 돌려주고,
    override 가 있으면 건너뛴 게이트 코드를 ``punched`` 에 적고 None 을 돌려준다.
    """
    if blocked is None:
        return None
    if override is None:
        return blocked
    punched.append(code)
    return None
