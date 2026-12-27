"""제작 단계 주소를 한곳에 모은다."""

from foms.areas.production_steps.routes import (
    as_done,
    cancel,
    change_ack,
    complete,
    date_done,
    defect,
    defects,
    factory_done,
    hold,
    rework,
    set_logistics_status,
    start,
    steps,
    uncomplete,
)

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    **as_done.NEW_VIEWS,
    **cancel.NEW_VIEWS,
    **change_ack.NEW_VIEWS,
    **complete.NEW_VIEWS,
    **date_done.NEW_VIEWS,
    **defect.NEW_VIEWS,
    **defects.NEW_VIEWS,
    **factory_done.NEW_VIEWS,
    **hold.NEW_VIEWS,
    **rework.NEW_VIEWS,
    **set_logistics_status.NEW_VIEWS,
    **start.NEW_VIEWS,
    **steps.NEW_VIEWS,
    **uncomplete.NEW_VIEWS,
}
