"""다른 구역이 가져다 쓰는 주문 문서 도구. 구역 밖에서는 `service` 만 부를 수 있어 여기 모아 둔다."""

from foms.areas.order_rules.schemas.document import ensure_dict

__all__ = ["ensure_dict"]
