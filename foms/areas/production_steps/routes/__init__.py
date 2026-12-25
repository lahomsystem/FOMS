"""제작 단계 주소를 한곳에 모은다."""

from foms.areas.production_steps.routes import (
    hold,
    rework,
    set_logistics_status,
    start,
    steps,
    uncomplete,
)

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {**hold.NEW_VIEWS, **rework.NEW_VIEWS, **set_logistics_status.NEW_VIEWS, **start.NEW_VIEWS, **steps.NEW_VIEWS,
             **uncomplete.NEW_VIEWS}
