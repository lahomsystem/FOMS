"""생산 작업 시트의 [패킹] 단추."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm.util import identity_key

from foms.areas.packing.queries.packing_access import packing_factories
from foms.areas.packing.queries.packing_factory import factory_groups, stored_packing
from foms.areas.packing.service.packing_factory import packing_glance
from foms.areas.production_base.service.factory_constants import DEFAULT_FACTORY
from foms.core.db import get_db
from models import Order


def packing_prod_entry(order_id: Any, user: Any) -> Optional[dict[str, Any]]:
    """[패킹] 단추에 쓸 값. 패킹을 체크할 수 없거나 이 주문에 맡은 줄이 없으면 None.

    `{order_id, split, text, departed}` 를 돌려준다. `split` 은 공장마다 나눈 주문인지다. `text` 는 "3/6" 이나
    "2공장 2/3" 이고, 저장한 적이 없으면 비어 있다. 주문은 이 요청이 이미 읽은 것만 본다.
    """
    mine = packing_factories(user)
    try:
        oid = int(order_id)
    except (TypeError, ValueError):
        return None
    if not mine:
        return None
    order = get_db().identity_map.get(identity_key(Order, oid))
    if order is None:
        return None
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    packing = stored_packing(sd)
    departed = bool((packing or {}).get("departed_at"))
    glance = packing_glance(sd)
    if glance is None:
        if DEFAULT_FACTORY not in mine:
            return None
        items = [r for r in (packing or {}).get("items") or [] if isinstance(r, dict)]
        text = f"{sum(1 for r in items if r.get('checked'))}/{len(items)}" if items else ""
        return {"order_id": oid, "split": False, "text": text, "departed": departed}
    own = [grp for grp in factory_groups(sd) if grp["factory"] in mine]
    if not own:
        return None
    # 단추 칸이 좁아 맡은 공장만 적는다
    text = " · ".join(f"{grp['label']} {grp['checked']}/{grp['total']}" for grp in own) if glance["present"] else ""
    return {"order_id": oid, "split": True, "text": text, "departed": departed}
