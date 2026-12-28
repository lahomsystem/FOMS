"""자재 통계를 읽을 때 쓰는 이름."""

from __future__ import annotations

from models import ProductionMaterialUse

#: 생산이 끝났다고 보는 이벤트.
DONE_EVENT = "PRODUCTION_COMPLETED"
U = ProductionMaterialUse
