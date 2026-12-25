"""remake_notice.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)
TYPE_REGISTERED = "REMAKE_REGISTERED"
TYPE_TO_FACTORY = "REMAKE_TO_FACTORY"
TYPE_MADE = "REMAKE_MADE"

#: 시공팀은 어떤 재시공 알림도 받지 않는다(사장님 지시).
EXCLUDED_TEAM = "CONSTRUCTION"
_SHIPMENT_TEAM = "SHIPMENT"
_DRAWING_TEAM = "DRAWING"
_ADMIN_ROLE = "ADMIN"
