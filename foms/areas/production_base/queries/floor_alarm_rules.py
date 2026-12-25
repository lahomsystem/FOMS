"""floor_alarm_rules.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from foms.areas.production_base.queries import floor_alarm_text as T

#: 한 번의 ``flush`` 안에서 같은 주문 · 같은 사람에게 한 번만 가는 멈춤(공장 옮김처럼 한 번 누름에 사건이 여럿 적혀도 하나만).
_ONCE_TYPES = frozenset((T.STOP_DRAWING, T.STOP_REVISING, T.STOP_HOLD, T.STOP_CANCELLED, T.STOP_FACTORY, T.STOP_DATE))
