"""출고 설정 명단의 이름 · 한도 · 오류."""

from __future__ import annotations

import datetime

#: AUTH-01 정책 식별자(STAFF+SHIPMENT 또는 ADMIN/MANAGER). route manifest·UI 은닉·핸들러 공유.
SHIPMENT_REFERENCE_POLICY_ID = "SHIPMENT_REFERENCE"

#: reference collection 을 담는 SystemSetting.setting_key(기존 키 재사용 — 무손실 이관).
SHIPMENT_REFERENCE_SETTING_KEY = "erp_shipment_settings"

#: exact list schema 의 최상위 허용 필드(그 외 key 는 400).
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

#: AS 기사(이름만 — AS 는 자수를 세지 않는다. 설계서 2026-11-23-as-worker-blank-and-as-technicians §2.2).
_MAX_AS_TECHNICIANS = 100
_MAX_CONSTRUCTION_WORKERS = 100

#: 발주사 선택지(주문 화면 발주사 칸 · 태블릿 실측 발주사 칸 — 이름만).
_MAX_ORDERER_OPTIONS = 50
_MAX_WORKER_NAME_LEN = 200

#: 별도 시공(이름 + 종류 — 우리 시공팀이 안 가는 시공. 설계서 2026-12-03-separate-install-count §5).
_MAX_SEPARATE_INSTALLERS = 50

#: 시공자 목록과 별도 시공 상자에 같은 이름(사장님 2026-12-03 답 "저장할 때 막기", 글 그대로).
SEPARATE_OVERLAP_MESSAGE = "이미 시공자에 있는 이름이에요"

# idempotency replay window(커밋+24시간). purge 는 향후 retention CLI 소관.
IDEMPOTENCY_REPLAY_WINDOW = datetime.timedelta(hours=24)


# --------------------------------------------------------------------------- #
# 오류(각자 HTTP status·code 로 매핑)
# --------------------------------------------------------------------------- #
class ShipmentReferenceError(RuntimeError):
    """SHIPMENT-REFERENCE command 계약 위반의 베이스(호출부가 status_code 로 매핑)."""

    status_code = 400
    error_code = "SHIPMENT_REFERENCE_ERROR"


class ShipmentReferenceSchemaError(ShipmentReferenceError):
    """exact four-list schema 위반(임의 필드·타입·길이·개수·construction_workers). 400."""

    status_code = 400
    error_code = "SHIPMENT_REFERENCE_SCHEMA"


class ShipmentReferenceDuplicateError(ShipmentReferenceError):
    """중복 normalized entry. 422."""

    status_code = 422
    error_code = "SHIPMENT_REFERENCE_DUPLICATE"


class ShipmentReferencePreconditionError(ShipmentReferenceError):
    """If-Match(settings_version) 누락. 428."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"


class ShipmentReferenceConflictError(ShipmentReferenceError):
    """If-Match 불일치(stale). 409 + 현재 version 동봉."""

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_version: int) -> None:
        super().__init__(f"settings_version mismatch; current={current_version}")
        self.current_version = current_version


class ShipmentReferenceIdempotencyExpiredError(ShipmentReferenceError):
    """같은 idempotency key 가 24시간 replay window 를 넘김. 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_EXPIRED"


class ShipmentReferenceIdempotencyConflictError(ShipmentReferenceError):
    """같은 key 를 다른 request_hash 로 재사용(replay 아님). 409."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"


class ReferenceUpdateResult:
    """command 결과(호출부가 HTTP 응답으로 변환). ``replayed`` 면 business write 미수행."""

    def __init__(self, *, version: int, receipt_id: str, body: dict, replayed: bool) -> None:
        self.version = version
        self.receipt_id = receipt_id
        self.body = body
        self.replayed = replayed
