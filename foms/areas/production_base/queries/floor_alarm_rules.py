"""한 번에 하나만 보내는 멈춤 알람의 종류."""

from __future__ import annotations

from foms.areas.production_base.queries import floor_alarm_text as T

#: 한 번의 ``flush`` 안에서 같은 주문 · 같은 사람에게 하나만 보내는 멈춤. 공장 옮김처럼 한 번 눌러 사건이 여럿 생겨도 한 번만 울린다.
_ONCE_TYPES = frozenset((T.STOP_DRAWING, T.STOP_REVISING, T.STOP_HOLD, T.STOP_CANCELLED, T.STOP_FACTORY, T.STOP_DATE))
