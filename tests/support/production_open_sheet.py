"""생산 작업 시트를 연다 — 주소와 기기 쿠키를 아는 곳은 여기 하나다. 시험은 "이 사람으로 이 주문의 시트를 연다"고만 말한다.

    html = open_sheet(client, lead(), order)
    html = open_sheet(client, admin, order, device=PC, edit=True)    # PC 에서 [고치기]를 누른 뒤의 시트
    assert get_sheet(client, None, order).status_code == 302          # 막히는지 볼 때
"""
from __future__ import annotations

import time
from typing import Any

from foms.services.production.pc_view import EDIT_COOKIE, EDIT_COOKIE_PATH
from tests.support.frame_paths import with_old_tags as frame_old_tags
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_part_claim_seed import Person, login

#: 작업 시트 주소. 뒤에 주문 번호가 붙는다.
SHEET = "/erp/production/sheet"


def press_edit(client) -> None:
    """PC 에서 [고치기]를 누른 뒤로 만든다 — 그 뒤에 여는 생산 화면은 모두 고칠 수 있는 꼴이다."""
    client.set_cookie(EDIT_COOKIE, str(int(time.time())), domain="localhost", path=EDIT_COOKIE_PATH)


def get_sheet(client, who: Person | None, order: Any, *, device: dict[str, str] | None = TABLET, edit: bool = False):
    """작업 시트를 열고 응답을 그대로 돌려준다(막히는지 · 머리글이 맞는지 볼 때). 인자는 :func:`open_sheet` 와 같다."""
    if who is not None:
        login(client, who)
    set_cookies(client, device or {})
    client.delete_cookie(EDIT_COOKIE, domain="localhost", path=EDIT_COOKIE_PATH)
    if edit:
        press_edit(client)
    return client.get(f"{SHEET}/{getattr(order, 'id', order)}")


def open_sheet(client, who: Person | None, order: Any, *, device: dict[str, str] | None = TABLET,
               edit: bool = False) -> str:
    """이 사람으로 작업 시트를 열고 화면 글(HTML)을 돌려준다. 열리지 않으면 주소와 상태를 알려 주며 실패한다.

    Args:
        client: Flask 시험 클라이언트.
        who: 로그인할 사람. ``None`` 이면 지금 로그인을 그대로 둔다.
        order: 주문 값이나 주문 번호.
        device: 기기 쿠키(``TABLET`` · ``PC``). ``None`` 이면 쿠키를 모두 지운다.
        edit: PC 에서 [고치기]를 눌러 둔 상태로 열지.
    """
    response = get_sheet(client, who, order, device=device, edit=edit)
    where = f"주소 {response.request.path} · 상태 {response.status_code}"
    assert response.status_code == 200, f"생산 작업 시트가 열리지 않았습니다. {where}"
    return with_old_tags(frame_old_tags(response.get_data(as_text=True)))
