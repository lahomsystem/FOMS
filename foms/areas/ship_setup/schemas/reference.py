"""출고 설정 명단의 이름 · 한도 · 오류."""

from __future__ import annotations

import datetime

#: 이 명단을 고치는 권한의 이름(관리자 · 매니저 · 출고팀 직원). 주소와 화면이 같은 이름으로 묻는다.
SHIPMENT_REFERENCE_POLICY_ID = "SHIPMENT_REFERENCE"

#: 명단이 든 설정 줄의 이름.
SHIPMENT_REFERENCE_SETTING_KEY = "erp_shipment_settings"

#: 요청에 넣을 수 있는 칸. 다른 칸이 있으면 400 이다.
_ALLOWED_FIELDS = frozenset(
    {
        "construction_time",
        "drawing_managers",
        "measurement_managers",
        "site_extra",
        "construction_workers",
        "as_technicians",
        "separate_installers",
        "orderer_options",
    }
)
_MAX_CONSTRUCTION_TIME = 50
_MAX_DRAWING_MANAGERS = 100
_MAX_MEASUREMENT_MANAGERS = 100
_MAX_SITE_EXTRA = 100

#: AS 기사(이름만 — AS 는 자수를 세지 않는다).
_MAX_AS_TECHNICIANS = 100
_MAX_CONSTRUCTION_WORKERS = 100

#: 발주사 선택지(주문 화면 발주사 칸 · 태블릿 실측 발주사 칸 — 이름만).
_MAX_ORDERER_OPTIONS = 50
_MAX_WORKER_NAME_LEN = 200

#: 별도 시공(이름 + 종류 — 우리 시공팀이 안 가는 시공).
_MAX_SEPARATE_INSTALLERS = 50

#: 시공자 목록과 별도 시공 상자에 같은 이름이 있을 때 화면에 그대로 보이는 글(저장할 때 막는다).
SEPARATE_OVERLAP_MESSAGE = "이미 시공자에 있는 이름이에요"

# 같은 요청을 다시 받았을 때 앞의 답을 돌려주는 동안.
IDEMPOTENCY_REPLAY_WINDOW = datetime.timedelta(hours=24)


class ShipmentReferenceError(RuntimeError):
    """명단을 저장하지 못한 까닭의 바탕. ``status_code`` 가 답의 상태 번호가 된다."""

    status_code = 400
    error_code = "SHIPMENT_REFERENCE_ERROR"


class ShipmentReferenceSchemaError(ShipmentReferenceError):
    """명단의 모양이 틀렸다(모르는 칸 · 종류 · 길이 · 개수). 400 이다."""

    status_code = 400
    error_code = "SHIPMENT_REFERENCE_SCHEMA"


class ShipmentReferenceDuplicateError(ShipmentReferenceError):
    """같은 이름이 겹친다. 422 다."""

    status_code = 422
    error_code = "SHIPMENT_REFERENCE_DUPLICATE"


class ShipmentReferencePreconditionError(ShipmentReferenceError):
    """화면이 읽어 간 판 번호를 보내지 않았다. 428 이다."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"


class ShipmentReferenceConflictError(ShipmentReferenceError):
    """그사이 다른 사람이 저장했다. 409 이고 지금 판 번호를 함께 준다."""

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_version: int) -> None:
        super().__init__(f"settings_version mismatch; current={current_version}")
        self.current_version = current_version


class ShipmentReferenceIdempotencyExpiredError(ShipmentReferenceError):
    """같은 요청이 24시간이 지나 다시 왔다. 409 다."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_EXPIRED"


class ShipmentReferenceIdempotencyConflictError(ShipmentReferenceError):
    """같은 열쇠로 다른 내용이 왔다. 409 다."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"


class ReferenceUpdateResult:
    """저장한 결과. ``replayed`` 면 앞에 저장한 답을 돌려준 것이고 이번에는 저장하지 않았다."""

    def __init__(self, *, version: int, receipt_id: str, body: dict, replayed: bool) -> None:
        self.version = version
        self.receipt_id = receipt_id
        self.body = body
        self.replayed = replayed
