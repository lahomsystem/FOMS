"""생산 첫 화면을 연 사람 · 기기 · 주소를 읽어 무엇을 그릴지 정한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from flask import abort, g, request

from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.part_access import part_view_mode
from foms.areas.production_base.service.pc_view import production_screen_flags
from foms.areas.production_base.service.screen_lang import bind_production_lang
from foms.areas.production_floor.routes.home_flow import (
    flow_door,
    resolve_home_tab,
    tablet_part_surface,
)
from foms.core.db import get_db
from foms.services.common.partner_order_filter import (
    partner_filter_value,
    partner_query_value,
)

#: 날짜 한 장만 받는 주소 값(``?view=day&day=``). 날을 누르면 스크립트가 그 장만 받아 끼운다.
#: 탭 몸통 전체를 받는 ``view=fragment`` 와 다른 값이라 둘이 섞이지 않는다.
DAY_VIEW = 'day'

#: '남은 공정' 판 하나만 받는 주소 값(``?tab=steps&view=panel&step=&order=``). 줄을 누르면 스크립트가 그 판만 받아 끼운다.
PANEL_VIEW = 'panel'

#: 위 탭 숫자만 받는 주소 값(``?view=counts``). 도면 카드에서 저장한 뒤 숫자만 고칠 때 쓴다.
COUNTS_VIEW = 'counts'

#: 고른 날의 장을 그리는 탭.
DAY_TABS = ('date', 'parts')


@dataclass(frozen=True)
class HomeAsk:
    """첫 화면 요청 하나 — 누가, 어떤 기기로, 어느 탭의 무엇을 열었는지.

    ``surface`` 는 도면 카드를 그릴 수 있는 기기인지, ``door`` 는 태블릿에서만 여는 탭 이름(없으면 None)이다.
    """

    db: Any
    user: Any
    mode: str
    surface: bool
    door: Optional[str]
    tab: str
    view: Optional[str]
    day_view: bool
    flags: dict[str, Any]
    lang: str
    partner_org: str

    @property
    def pc_view(self) -> bool:
        """마우스로 쓰는 PC 화면인지."""
        return self.flags['pc_view']


def _require_home_user():
    """생산 첫 화면과 작업 시트를 볼 수 있는 사람을 돌려준다. 아니면 403."""
    user = getattr(g, 'current_user', None)
    if not can_view_production_home(user):
        abort(403)
    return user


def read_home_ask() -> HomeAsk:
    """요청을 읽는다. 볼 수 없는 사람이면 403.

    협력사 거르기 쿠키는 거르기 단추가 보이는 PC 에서만 읽는다. 태블릿에서는 남은 쿠키가 몰래 협력사 주문만 남기기 때문이다.
    """
    db = get_db()
    user = _require_home_user()
    mode = part_view_mode(user)
    surface = tablet_part_surface(user)
    door = flow_door(mode, surface)
    tab = resolve_home_tab(request.args.get('tab'), mode, surface, door)
    view = request.args.get('view')
    flags = production_screen_flags(user, request)
    lang = bind_production_lang(g, user)
    return HomeAsk(
        db=db, user=user, mode=mode, surface=surface, door=door, tab=tab, view=view,
        day_view=view == DAY_VIEW and tab in DAY_TABS, flags=flags, lang=lang,
        partner_org=partner_filter_value(request) if flags['pc_view'] else partner_query_value(request),
    )
