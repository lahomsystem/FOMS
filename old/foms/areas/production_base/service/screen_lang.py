"""생산 화면 한 장의 언어와 [한 | EN] 단추를 요청 그릇에 묶는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.lang import bind_lang, enabled, user_lang

#: 단추를 그릴지 적어 두는 칸. 틀이 부르는 전역 함수가 같은 이름을 읽는다.
_TOGGLE_G = "foms_prod_lang_toggle"


def bind_production_lang(box: Any, user: Any) -> str:
    """이 요청의 생산 화면 언어를 묶고 돌려준다. 저장이 막힌 프리랜서에게는 언어 단추를 그리지 않는다.

    Args:
        box: 요청 그릇(flask ``g``).
        user: 로그인한 사용자.

    Returns:
        ``'en'`` 또는 ``'ko'``.
    """
    lang = bind_lang(box, user_lang(user))
    setattr(box, _TOGGLE_G, enabled() and not production_home_mine_only(user))
    return lang
