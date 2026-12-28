"""도면 마법사의 저장과, 마법사 화면에 보일 제품 목록."""

import copy
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_as.service.drawing import apply_sheet_lock
from foms.areas.drawing_base.service.item_no_drawing import is_no_drawing
from foms.areas.drawing_handoff.service.assignee_write import maybe_auto_assign_wizard_saver
from foms.areas.drawing_wizard.queries.state import reload_order
from foms.areas.drawing_wizard.service.common import load_structured_data
from foms.services.install_checklist.publish import keep_unsent, publish
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _erp_coerce_item_price_krw
from foms.services.erp_product_items import build_product_items_for_order
from models import Order, User

#: 화면이 보낸 값 가운데 저장에 쓰는 칸. 나머지(pending · versions · updated_* 등)는 서버만 적으므로
#: 화면이 보내도 버린다.
_CLIENT_OWNED_STATE_KEYS = ('v', 'sheets')


def parse_item_index(raw) -> int | None:
    """주소의 ``?item=N`` 을 품목 번호로 읽는다. 없거나 0 이상의 정수가 아니면 None(모든 품목을 함께 본다)."""
    if raw is None:
        return None
    try:
        idx = int(raw)
    except (TypeError, ValueError):
        return None
    return idx if idx >= 0 else None


def _product_spec(item: dict) -> str:
    """제품 규격으로 보일 글. 폭 · 깊이 · 높이가 다 있으면 이어 붙이고, 아니면 ``spec`` 을 그대로 쓴다."""
    width = item.get('width')
    depth = item.get('depth')
    height = item.get('height')
    if width and depth and height:
        return f"{width}×{depth}×{height}"
    return str(item.get('spec') or '').strip()


def _product_price(item: dict) -> int | None:
    """제품 금액(원). 가격을 적지 않았으면 None."""
    raw = item.get('price')
    if raw is None or raw == '' or raw is False:
        return None
    return _erp_coerce_item_price_krw(item)


def build_products(db, order) -> list[dict]:
    """마법사 왼쪽에 보일 제품 목록 [{index, name, spec, price}] 을 만든다.

    "도면 없음" 품목에는 ``no_drawing: True`` 를 더한다(아닌 품목에는 이 칸이 없다).
    품목 번호(index)는 주문 품목 순서 그대로라 빼지 않고 표시만 한다.
    """
    products = []
    for idx, item in enumerate(build_product_items_for_order(db, order)):
        row = {
            'index': idx,
            'name': str(item.get('product_name') or '').strip(),
            'spec': _product_spec(item),
            'price': _product_price(item),
        }
        if is_no_drawing(item):
            row['no_drawing'] = True
        products.append(row)
    return products


class WizardStaleError(Exception):
    """화면이 보고 있던 도면이 서버의 도면과 달라 저장을 멈춘다.

    지금 서버에 저장된 때와 저장한 사람을 담아, 화면이 누구의 저장에 밀렸는지 알 수 있게 한다.
    ``reason`` 은 답의 ``conflict_reason`` 으로 그대로 나간다.

    * ``'stale'`` — 다른 사람이 먼저 저장했다. 서버의 도면은 남아 있어 화면이 이어서 할 수 있다.
    * ``'vanished'`` — 서버에 있어야 할 도면이 사라졌다. 이어받을 값이 없어 때와 사람이 None 이고,
      화면은 다시 불러와야 한다.
    """

    def __init__(self, server_updated_at: Optional[str], server_updated_by_name: Optional[str],
                 reason: str = 'stale'):
        super().__init__(f'drawing wizard state is {reason}')
        self.server_updated_at = server_updated_at
        self.server_updated_by_name = server_updated_by_name
        self.reason = reason


def _project_wizard_state(saved: Optional[dict], state: dict) -> dict:
    """저장돼 있던 값 위에 화면이 보낸 칸(``_CLIENT_OWNED_STATE_KEYS``)만 얹어 새로 저장할 값을 만든다.

    서버만 적는 칸은 ``saved`` 의 것을 그대로 둔다. 화면이 일부만 보내도 그 칸이 지워지지 않고,
    지어낸 값을 보내도 들어가지 않는다.

    :param saved: 지금 저장된 값. 처음 저장이면 ``None``.
    :param state: 검사를 통과한, 화면이 보낸 값.
    :returns: 저장할 값의 새 사본. 저장한 때와 사람은 부르는 쪽이 적는다.
    """
    projected = copy.deepcopy(saved) if isinstance(saved, dict) else {}
    for key in _CLIENT_OWNED_STATE_KEYS:
        if key in state:
            projected[key] = copy.deepcopy(state[key])
    return projected


def count_objects(sheets: list) -> int:
    """시트들에 놓인 객체의 수를 모두 더한다."""
    return sum(len(sheet.get('objects') or []) for sheet in sheets if isinstance(sheet, dict))


def _stop_if_changed(saved: Any, base_updated_at: Optional[str]) -> None:
    """화면이 불러온 뒤로 서버의 도면이 바뀌었거나 사라졌으면 :class:`WizardStaleError` 를 낸다."""
    if isinstance(saved, dict):
        if saved.get('updated_at') != (base_updated_at or None):
            raise WizardStaleError(saved.get('updated_at'), saved.get('updated_by_name'))
    elif base_updated_at:
        # 화면은 저장된 도면을 고치던 중인데 그 도면이 서버에 없다. 이대로 저장하면 빈 도면이 사라진 자리를
        # 덮을 수 있어 멈춘다. base_updated_at 이 없으면 정말 처음 저장하는 것이라 막지 않는다.
        raise WizardStaleError(None, None, reason='vanished')


def _keep_locked_sheets(order: Order, sd: dict, prev_sheets: list, projected: dict, user: User) -> Optional[dict]:
    """시공이 끝난 주문이면 원래 시트와 지난 차수의 시트를 저장된 그대로 두고, 새 시트에 차수를 적는다.

    막지 않고 서버의 값을 지킨다. 막으면 자동 저장이 자꾸 실패해 도면팀 화면이 멈춘다.

    :returns: 지키거나 표시한 시트의 기록. 하나도 없으면 ``None``.
    """
    locked_sheets, lock_report = apply_sheet_lock(
        order, sd, prev_sheets, projected.get('sheets'),
        actor_id=user.id, actor_name=user.name, now_iso=now_utc_naive().isoformat(),
    )
    touched = any(lock_report.values())
    if touched or locked_sheets != (projected.get('sheets') or []):
        projected['sheets'] = locked_sheets
    return lock_report if touched else None


def save_locked_state(db: Session, order: Order, data: dict, user: User) -> dict:
    """잠근 주문에 마법사 도면을 저장한다. 커밋은 부르는 쪽이 한다.

    :param data: 화면이 보낸 값. ``base_updated_at`` 은 화면이 불러왔을 때 서버에 적혀 있던 저장한 때다.
    :returns: 답과 감사 기록에 쓸 값(저장한 때 · 저장하기 전의 시트와 객체 수 · 자동으로 정한 담당 · 지킨 시트 ·
        체크리스트가 바뀐 시트).
    """
    reload_order(db, order)
    sd = load_structured_data(order)
    saved = sd.get('drawing_wizard')
    _stop_if_changed(saved, data.get('base_updated_at'))
    prev_sheets = (saved.get('sheets') or []) if isinstance(saved, dict) else []
    projected = _project_wizard_state(saved, data['state'])
    keep_unsent(prev_sheets, projected['sheets'])
    sheet_lock = _keep_locked_sheets(order, sd, prev_sheets, projected, user)
    projected['updated_at'] = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
    projected['updated_by'] = user.id
    projected['updated_by_name'] = user.name
    sd['drawing_wizard'] = projected
    # 쓰다 만 글이 기사님께 보이지 않게 [저장]을 눌렀을 때만 올린다.
    checklist_news = [] if data.get('auto') else publish(sd, data.get('sheet_sigs'))
    # 담당이 없는 주문을 도면팀이 저장하면 그 사람을 담당으로 정한다. 저장과 함께 남거나 함께 되돌아간다.
    auto_assigned = maybe_auto_assign_wizard_saver(db, order.id, sd, user)
    order.structured_data = sd
    flag_modified(order, 'structured_data')
    return {
        'updated_at': projected['updated_at'],
        'sheets_before': len(prev_sheets),
        'objects_before': count_objects(prev_sheets),
        'auto_assigned': auto_assigned,
        'sheet_lock': sheet_lock,
        'checklist_news': checklist_news,
    }
