"""도면 마법사의 규칙."""

import copy
from typing import Optional

from foms.areas.drawing_base.service.item_no_drawing import is_no_drawing
from foms.services.erp_display import _erp_coerce_item_price_krw
from foms.services.erp_product_items import build_product_items_for_order

#: PUT 페이로드에서 클라이언트가 소유·갱신할 수 있는 wizard 상태 최상위 키(허용 목록).
#: 이 목록 밖 키(pending·versions·updated_* 등 서버 소유)는 클라가 덮거나 주입할 수 없다(P0-4).
_CLIENT_OWNED_STATE_KEYS = ('v', 'sheets')


def _parse_item_index(raw) -> int | None:
    """``?item=N`` 쿼리를 정수 인덱스로 파싱한다. 없거나 음수·비정수면 None(집계 모드)."""
    if raw is None:
        return None
    try:
        idx = int(raw)
    except (TypeError, ValueError):
        return None
    return idx if idx >= 0 else None


def _product_spec(item: dict) -> str:
    """제품 규격 표시값: width×depth×height(셋 다 있을 때), 아니면 ``spec`` 원문."""
    width = item.get('width')
    depth = item.get('depth')
    height = item.get('height')
    if width and depth and height:
        return f"{width}×{depth}×{height}"
    return str(item.get('spec') or '').strip()


def _product_price(item: dict) -> int | None:
    """제품 금액(원) 정수. 값이 없으면 None(가격 미입력)."""
    raw = item.get('price')
    if raw is None or raw == '' or raw is False:
        return None
    return _erp_coerce_item_price_krw(item)


def _build_products(db, order) -> list[dict]:
    """마법사 좌측 제품 리스트 소스 [{index, name, spec, price}] 를 구성한다.

    ``build_product_items_for_order`` 정규화 결과(이름/규격/가격)를 재사용한다.
    "도면 없음" 품목은 ``no_drawing: True`` 를 더한다(아닌 품목은 키 없음 — 설계서 2026-12-16 (B)).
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


class _WizardStaleError(Exception):
    """PUT 낙관적 잠금 충돌. FOR UPDATE 락 아래에서 감지한다.

    현재 서버 상태의 ``updated_at``/``updated_by_name`` 을 실어 클라이언트가 어떤 저장에
    밀렸는지 409 응답으로 알린다.

    ``reason`` 은 충돌의 종류이며 409 본문의 ``conflict_reason`` 으로 그대로 나간다.

    * ``'stale'`` — 다른 사용자가 먼저 저장했다(``base_updated_at`` 이 서버 최신과 다르다).
      서버 상태는 살아 있으므로 클라이언트는 ``server_updated_at`` 을 채택해 이어갈 수 있다.
    * ``'vanished'`` — 클라이언트가 기대한 서버 상태가 **사라졌다**(``drawing_wizard`` 키
      자체가 없다). 채택할 서버 값이 없어 ``server_updated_*`` 는 None 이고, 클라이언트는
      다시 불러와야 한다.
    """

    def __init__(self, server_updated_at: Optional[str], server_updated_by_name: Optional[str],
                 reason: str = 'stale'):
        super().__init__(f'drawing wizard state is {reason}')
        self.server_updated_at = server_updated_at
        self.server_updated_by_name = server_updated_by_name
        self.reason = reason


def _project_wizard_state(saved: Optional[dict], state: dict) -> dict:
    """클라 페이로드에서 허용 필드만 서버 보존 상태 위에 얹어 정본 wizard 상태를 만든다.

    서버 소유 필드(pending·versions·updated_* 등)는 ``saved`` 에서 그대로 보존하고,
    클라가 보낸 허용 목록(``_CLIENT_OWNED_STATE_KEYS``) 밖 키는 무시한다. 이렇게 해서
    부분 페이로드가 서버 필드를 비우거나(소실) 위조 값을 주입하는 P0-4 를 근본 차단한다.

    :param saved: 서버에 저장된 현재 wizard 상태 dict, 또는 최초 저장이면 ``None``.
    :param state: 검증을 통과한 클라이언트 페이로드(``v``·``sheets`` 등).
    :returns: 저장할 wizard 상태 dict(deepcopy 기반; 호출자가 updated_* 를 덧씌운다).
    """
    projected = copy.deepcopy(saved) if isinstance(saved, dict) else {}
    for key in _CLIENT_OWNED_STATE_KEYS:
        if key in state:
            projected[key] = copy.deepcopy(state[key])
    return projected
