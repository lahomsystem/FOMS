"""주문 단계에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 단계의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun
from tools.qa.page_steps import click
from tools.qa.real_orders import QUEST_MADE_NOW, plan

TURNED_OFF = ("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED=0",)
#: 단계에는 제 화면이 없다. 강제 변경 창은 주문 고치기 · 현황판 · 실측 · 지방 화면에 실리는데, 여는 단추가 늘 있는 주문 고치기를 적는다.
PROFILE = AreaProfile(
    page="/edit/8", root="#erpEditShell", fixture="orders", tests="order_stage.txt", away="/erp/completion", new_mark=None,
    api=(
        ApiRun("write", "order_stage_write.txt"),
        ApiRun("write-pg", "order_stage_write.txt", pg=True),
        ApiRun("status", "order_stage_status.txt"),
        ApiRun("status-pg", "order_stage_status.txt", pg=True),
        ApiRun("bulk", "order_stage_bulk.txt"),
        ApiRun("bulk-pg", "order_stage_bulk.txt", pg=True),
        ApiRun("force", "order_stage_force.txt"),
        ApiRun("force-pg", "order_stage_force.txt", pg=True),
        ApiRun("complete", "order_stage_complete.txt"),
        ApiRun("complete-pg", "order_stage_complete.txt", pg=True),
        ApiRun("undo", "order_stage_undo.txt"),
        ApiRun("undo-pg", "order_stage_undo.txt", pg=True),
        ApiRun("undo-off", "order_stage_undo_off.txt", env=TURNED_OFF),
        ApiRun("undo-off-pg", "order_stage_undo_off.txt", pg=True, env=TURNED_OFF)),
    presses=(click("[data-erp-stage-override-open]"), click("#erp-stage-override-submit"), click("#erpStageOverrideModal .btn-close")),
    behave=(BehaveRun("window", "order_stage"),),
    without_text=(QUEST_MADE_NOW,),
    stage_addresses=plan(
        "/api/orders/{order}/structured", "/api/orders/{order}/detail-payload", "/api/orders/{order}/quest", most=50))
