"""출고 일정판에서 하는 일들. 일정판의 옛 코드를 지울 때 `ship_board*.py` 를 함께 지운다.

    python -X utf8 tools/qa/same_actions.py ship_board --data shipment …      부르는 법은 same_actions.py 맨 위

RUNS 는 서버 하나를 이어서 쓴다. 앞 묶음이 저장한 것이 뒤 묶음에 남으므로 묶음마다 서로 다른 주문을 고친다.
일정판에 딸린 두 구역(이름판과 상차 · AS 추천)도 이 묶음을 함수 이름으로 골라 쓴다. 이름을 바꾸면 `ship_assign.py` 와 `ship_recommend.py` 도 고친다.
"""
from __future__ import annotations

from tools.qa.behave import ship_board_leave as leave
from tools.qa.behave import ship_board_names as names
from tools.qa.behave import ship_board_pc as pc
from tools.qa.behave import ship_board_phone as phone
from tools.qa.behave import ship_board_recommend as recommend
from tools.qa.behave import ship_board_tablet as tablet
from tools.qa.behave import ship_board_works as works
from tools.qa.behave.ship_board_wait import all_settled
from tools.qa.behave.tab import Look, Run
from tools.qa.page_text import Screen

PAGE = "/erp/shipment"
WINDOWS = (".foms-pc-ship-drawer", ".foms-tablet-sheet", ".foms-ship-names", ".ship-as-modal", ".prb-pop", "#shipmentAsRecommendModal",
           "#erp-shipment-mobile-edit-sheet")
#: 새 화면은 줄 안에 쓴 모양을 클래스로 옮긴다. 그래서 표시는 빼고 눈에 보이는 모양으로 견준다.
LOOK = Look(
    page=PAGE,
    screen=Screen(whole=(".erp-dashboard-shipment", *WINDOWS), texts=(".erp-dashboard-shipment",), history=True, styled=True,
                  unseen=("class", "style", "hidden")),
    # 틈날 때 보내는 추천 미리 데우기와 브라우저가 찾는 탭 그림은 보내는 때가 그때그때 달라 적지 않는다.
    quiet=("/as-recommendations/prewarm", "/favicon.ico"),
)

RUNS = all_settled([
    # 읽기만 하는 묶음을 먼저 둔다.
    Run("admin", "pc", pc.pc_days),
    Run("installer", "pc", pc.pc_days),
    Run("freelancer", "pc", pc.pc_days),
    Run("admin", "pc", pc.pc_find),
    Run("admin", "pc", pc.pc_export),
    Run("viewer", "pc", pc.pc_drawer),
    Run("admin", "tablet", tablet.tab_days),
    Run("admin", "tablet", tablet.tab_tools),
    Run("installer", "tablet", tablet.tab_days),
    Run("shipper", "phone", phone.phone_tabs),
    Run("shipper", "phone", phone.phone_days),
    Run("installer", "phone", phone.phone_mine),
    Run("freelancer", "phone", phone.phone_mine),
    Run("admin", "phone", phone.phone_detail),
    # 여기부터 저장한다.
    Run("admin", "pc", names.pc_names),
    Run("shipper", "pc", names.pc_items),
    Run("shipper", "pc", names.pc_load),
    Run("admin", "tablet", names.tab_names),
    Run("shipper", "tablet", names.tab_load),
    Run("admin", "pc", pc.pc_drawer),
    Run("shipper", "tablet", tablet.tab_sheet),
    Run("shipper", "phone", phone.phone_save),
    Run("shipper", "phone", phone.phone_edit),
    Run("admin", "pc", works.pc_ack),
    Run("admin", "pc", works.pc_note),
    Run("admin", "pc", works.pc_text),
    Run("admin", "pc", works.pc_remake),
    Run("admin", "pc", works.pc_partner),
    Run("admin", "tablet", works.tab_partner),
    Run("admin", "pc", recommend.rec_answers),
    Run("shipper", "tablet", recommend.rec_open),
    Run("shipper", "phone", recommend.rec_open),
    Run("admin", "pc", recommend.rec_apply),
    Run("admin", "pc", leave.leave_note),
    Run("shipper", "tablet", leave.leave_sheet),
    Run("admin", "pc", leave.leave_recommend),
])
