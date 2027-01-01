"""새로 쓴 구역을 앱에 단다. 스위치를 켜기 전까지는 옛 코드가 답한다."""

from __future__ import annotations

from flask import Flask

from foms.areas.completion import routes as completion
from foms.areas.drawing_item_pick import routes as drawing_item_pick
from foms.areas.install_checklist import routes as install_checklist
from foms.areas.my_tasks import routes as my_tasks
from foms.areas.order_extras import routes as order_extras
from foms.areas.order_hold import routes as order_hold
from foms.areas.settlement import routes as settlement
from foms.areas.split_install import routes as split_install
from foms.platform import area_switch

__all__ = ["install_new_areas"]


def install_new_areas(app: Flask) -> None:
    """구역마다 새 view 를 옛 주소에 나란히 단다. 옛 주소를 모두 등록한 뒤에 부른다.

    Raises:
        KeyError: 새 view 표에 없는 endpoint 를 적었다. 앱이 켜지지 않는다.
    """
    area_switch.install(app, "settlement", "정산", settlement.NEW_VIEWS)
    area_switch.install(app, "completion", "완료", completion.NEW_VIEWS)
    app.register_blueprint(my_tasks.my_tasks_bp)  # 옛 주소가 없는 새 구역이라 나란히 달 것이 없다
    app.register_blueprint(order_extras.order_extras_bp)
    app.register_blueprint(install_checklist.install_checklist_bp)
    app.register_blueprint(order_hold.order_hold_bp)
    app.register_blueprint(drawing_item_pick.drawing_item_pick_bp)
    app.register_blueprint(split_install.split_install_bp)
