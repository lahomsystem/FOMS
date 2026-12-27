"""시공 처리가 영수증 · 이력에 적는 이름과 안내 글."""

from foms.services.orders.construction_finish_service import POLICY_CONSTRUCTION_COMPLETE

#: 같은 요청이 두 번 왔는지 영수증에서 찾을 때 쓰는 이름.
POLICY_START = "STATE_CONSTRUCTION_START"
POLICY_COMPLETE = POLICY_CONSTRUCTION_COMPLETE
POLICY_REWORK = "STATE_CONSTRUCTION_REWORK"
CONSTRUCTION_STAGES = ("시공", "CONSTRUCTION")

#: 관리자가 검사를 건너뛴 기록에 남기는 주소 이름.
START_ROUTE = "erp_orders_construction.api_construction_start"
COMPLETE_ROUTE = "erp_orders_construction.api_construction_complete"

#: 시공 완료 성공 글(일반 · 나눠 시공 마지막 방문 같이 쓴다).
COMPLETE_SUCCESS_MESSAGE = "시공을 끝내고 주문을 완료했습니다."

REWORK_STAGE_MAP = {
    "drawing_error": "DRAWING",
    "measurement_error": "MEASURE",
    "product_defect": "PRODUCTION",
    "site_issue": "CONSTRUCTION",
}

REWORK_LABELS = {
    "drawing_error": "도면 오류",
    "measurement_error": "실측 오류",
    "product_defect": "제품 불량",
    "site_issue": "현장 문제",
}
