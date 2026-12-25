"""materials_stats.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from models import ProductionMaterialUse

#: 생산이 끝났다고 보는 이벤트(§7-2).
DONE_EVENT = "PRODUCTION_COMPLETED"
U = ProductionMaterialUse
