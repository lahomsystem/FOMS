"""제작 단계 주소를 한곳에 모은다."""

from foms.areas.production_steps.routes import hold, set_logistics_status

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {**hold.NEW_VIEWS, **set_logistics_status.NEW_VIEWS}
