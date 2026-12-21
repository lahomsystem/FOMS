"""SHIPMENT-REFERENCE-01: 출고 reference 설정(SystemSetting) 정본 command.

출고 대시보드/실측/도면 표기가 참조하는 **다섯 개의 reference 리스트**를 하나의
SystemSetting collection(``erp_shipment_settings``)으로 관리한다. 이 모듈은 그 collection
을 갱신하는 유일 command(``UPDATE_SHIPMENT_REFERENCE_LISTS``)의 스키마 검증 + optimistic
lock(If-Match/version) + collection receipt/idempotency + audit(SecurityLog)를 한 곳에
모은다.

**exact list schema** (임의 필드 거부):

* ``construction_time``      — 최대 50개, trim string 1..50
* ``drawing_managers``       — 최대 100개, ``{name:1..100, english_name:0..100, phone:0..50(있을 때만)}``
* ``measurement_managers``   — 최대 100개, ``{name:1..100, phone:0..50, sort_order:int 0..9999}``
* ``site_extra``             — 최대 100개, trim string 1..500
* ``construction_workers``   — 최대 100개, ``{name:1..200, capacity:int>=0, off_dates:[str]}``
* ``separate_installers``    — 최대 50개, ``{name:1..200, kind:"partner"|"outsource"}`` (별도 시공 — key 가 있을 때만
  바꾼다. 시공자 목록과 같은 이름은 422 "이미 시공자에 있는 이름이에요")

중복 normalized entry 는 422. old ``drawing_manager``(문자열 리스트) + ``drawing_manager_en``
(dict)는 한 object array(``drawing_managers``)로 **safe backfill**(무손실).

``construction_workers``(시공자 마스터: 이름 + 자수 + 휴무일)는 한때 "CREW-00 이관 예정"으로
이 command 에서 제외됐으나 이관처가 만들어지지 않아 자수·휴무일을 **아무도 편집할 수 없는**
상태가 됐다(기존 값은 남아 화면은 정상으로 보이고 숫자만 얼어붙는다 → 휴가 중인 기사에게
배차). per-order 이름 배열을 되살린 ``397891a6`` 과 같은 이유로 이 command 소관으로 되돌린다.
저장 형태는 읽기 SSOT :func:`~foms.services.erp_shipment_settings.normalize_erp_shipment_workers`
가 그대로 소비하는 dict 형태다. request 에 key 가 **없으면** 기존 저장값을 보존한다(부분 저장
클라이언트가 마스터를 지우지 못하게 — 삭제는 빈 리스트를 명시해야 한다).

**경계**: 이 command 는 SystemSetting 만 쓴다. CREW-00 ``installation_workers`` 마스터도,
주문별 ``structured_data.shipment`` 도 쓰지 않는다(per-order write 혼합 금지).
"""
from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_shipment_settings import (
    DEFAULT_ERP_WORKER_CAPACITY,
    SEPARATE_INSTALLER_KINDS,
    normalize_erp_shipment_workers,
    normalize_separate_installers,
)
from foms.services.orders.structured_data_readers import strip_worker_name_digits
from models import SecurityLog, SystemSetting, SystemSettingReceipt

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


# --------------------------------------------------------------------------- #
# 정규화(safe backfill) — 마이그레이션·loader·command 가 공유
# --------------------------------------------------------------------------- #
def normalize_drawing_managers(raw: Any) -> list[dict[str, str]]:
    """old drawing 필드/신 스키마를 canonical ``[{name, english_name}]`` 로 정규화한다.

    허용 입력: 신 스키마 list ``[{name, english_name}]``, 또는 old 문자열 리스트
    ``["이름"]``(english_name 없음). 빈 name 항목·중복 name 은 첫 항목만 남긴다.

    Args:
        raw: 정규화 대상(list). 그 외 타입은 빈 list.

    Returns:
        ``{"name": str, "english_name": str}`` 리스트(name 기준 dedupe).
    """
    out: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return out
    seen: set[str] = set()
    for entry in raw:
        if isinstance(entry, dict):
            name = str(entry.get("name") or "").strip()
            english = str(entry.get("english_name") or entry.get("name_en") or "").strip()
            phone = str(entry.get("phone") or "").strip()
        else:
            name = str(entry).strip()
            english = phone = ""
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(_dm_entry(name, english, phone))
    return out


def _dm_entry(name: str, english: str, phone: str) -> dict[str, str]:
    """도면 담당 한 줄 — 전화번호(사장님 2026-12-21 '도면팀 설정에 전화 번호')는 있을 때만 칸을 둔다(옛 저장값 그대로)."""
    row = {"name": name, "english_name": english}
    if phone:
        row["phone"] = phone
    return row


def backfill_drawing_managers_from_legacy(
    drawing_manager: Any, drawing_manager_en: Any
) -> list[dict[str, str]]:
    """old ``drawing_manager``(list) + ``drawing_manager_en``(dict)를 한 object array 로 합친다.

    마이그레이션의 무손실 backfill 정본. 이름 순서는 ``drawing_manager`` 를 따르고 영문명은
    ``drawing_manager_en`` 매핑에서 채운다. ``drawing_manager`` 에 없지만 매핑에만 있는
    이름도 유실 없이 뒤에 덧붙인다.

    Args:
        drawing_manager: 한글 이름 문자열 리스트(old).
        drawing_manager_en: ``{한글명: 영문명}`` dict(old).

    Returns:
        canonical ``[{name, english_name}]``.
    """
    en_map = drawing_manager_en if isinstance(drawing_manager_en, dict) else {}
    names: list[str] = []
    if isinstance(drawing_manager, list):
        names = [str(n).strip() for n in drawing_manager if str(n).strip()]
    seen = set(names)
    for extra in en_map:
        key = str(extra).strip()
        if key and key not in seen:
            seen.add(key)
            names.append(key)
    return normalize_drawing_managers(
        [{"name": n, "english_name": str(en_map.get(n) or "").strip()} for n in names]
    )


# --------------------------------------------------------------------------- #
# exact four-list schema 검증
# --------------------------------------------------------------------------- #
def _trimmed_string_list(raw: Any, *, field: str, max_items: int, max_len: int) -> list[str]:
    """trim string 리스트를 검증한다(개수/길이/타입=400, 중복=422)."""
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError(f"{field}는 리스트여야 합니다.")
    if len(raw) > max_items:
        raise ShipmentReferenceSchemaError(f"{field}는 최대 {max_items}개입니다.")
    out: list[str] = []
    seen: set[str] = set()
    for value in raw:
        if isinstance(value, dict):  # site_extra 폼 왕복 호환({text}) 허용.
            value = value.get("text", "")
        text = str(value).strip()
        if not text:
            continue
        if len(text) > max_len:
            raise ShipmentReferenceSchemaError(f"{field} 항목은 {max_len}자 이하여야 합니다.")
        if text in seen:
            raise ShipmentReferenceDuplicateError(f"{field}에 중복 항목이 있습니다: {text}")
        seen.add(text)
        out.append(text)
    return out


def _validate_drawing_managers(raw: Any) -> list[dict[str, str]]:
    """drawing_managers 검증: 최대 100, ``{name:1..100, english_name:0..100}``, name 중복 422."""
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError("drawing_managers는 리스트여야 합니다.")
    if len(raw) > _MAX_DRAWING_MANAGERS:
        raise ShipmentReferenceSchemaError(f"drawing_managers는 최대 {_MAX_DRAWING_MANAGERS}개입니다.")
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in raw:
        if isinstance(entry, dict):
            name = str(entry.get("name") or "").strip()
            english = str(entry.get("english_name") or entry.get("name_en") or "").strip()
            phone = str(entry.get("phone") or "").strip()
        else:
            name = str(entry).strip()
            english = phone = ""
        if not name:
            continue
        if len(name) > 100 or len(english) > 100 or len(phone) > 50:
            raise ShipmentReferenceSchemaError("drawing manager 이름/영문명은 100자, 전화번호는 50자 이하여야 합니다.")
        if name in seen:
            raise ShipmentReferenceDuplicateError(f"drawing_managers에 중복 이름이 있습니다: {name}")
        seen.add(name)
        out.append(_dm_entry(name, english, phone))
    return out


def _validate_measurement_managers(raw: Any) -> list[dict[str, Any]]:
    """measurement_managers 검증: 최대 100, ``{name:1..100, phone:0..50, sort_order:0..9999}``."""
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError("measurement_managers는 리스트여야 합니다.")
    if len(raw) > _MAX_MEASUREMENT_MANAGERS:
        raise ShipmentReferenceSchemaError(
            f"measurement_managers는 최대 {_MAX_MEASUREMENT_MANAGERS}개입니다."
        )
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw:
        name = str((entry.get("name") if isinstance(entry, dict) else entry) or "").strip()
        if not name:
            continue
        phone = str((entry.get("phone") if isinstance(entry, dict) else "") or "").strip()
        sort_order = _coerce_sort_order(entry.get("sort_order") if isinstance(entry, dict) else None)
        if len(name) > 100 or len(phone) > 50:
            raise ShipmentReferenceSchemaError("measurement manager 이름/전화는 길이 제한을 넘습니다.")
        if name in seen:
            raise ShipmentReferenceDuplicateError(f"measurement_managers에 중복 이름이 있습니다: {name}")
        seen.add(name)
        out.append({"name": name, "phone": phone, "sort_order": sort_order})
    return out


def _validate_construction_workers(raw: Any) -> list[dict[str, Any]]:
    """시공자 마스터 검증: 최대 100, ``{name:1..200, capacity:int>=0, off_dates:[str]}``.

    저장 형태는 읽기 SSOT
    :func:`~foms.services.erp_shipment_settings.normalize_erp_shipment_workers` 가 그대로
    소비하는 dict 여야 한다(읽기-쓰기 왕복 무손실). 이름이 같은 항목은 읽기 경로가 이름으로만
    기사를 식별하므로 첫 항목만 남긴다(422 대신 순서 유지 dedupe).

    Args:
        raw: request 의 ``construction_workers`` 값. 항목은 dict
            ``{name, capacity, off_dates}`` 또는 이름 문자열(구 저장 형태 왕복 호환).

    Returns:
        canonical ``[{"name": str, "capacity": int, "off_dates": list[str]}]``.

    Raises:
        ShipmentReferenceSchemaError: list 아님·개수 초과·이름 길이 초과(400).
    """
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError("construction_workers는 리스트여야 합니다.")
    if len(raw) > _MAX_CONSTRUCTION_WORKERS:
        raise ShipmentReferenceSchemaError(
            f"construction_workers는 최대 {_MAX_CONSTRUCTION_WORKERS}개입니다."
        )
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw:
        is_dict = isinstance(entry, dict)
        name = strip_worker_name_digits(str((entry.get("name") if is_dict else entry) or "").strip())
        if not name:
            continue
        if len(name) > _MAX_WORKER_NAME_LEN:
            raise ShipmentReferenceSchemaError(
                f"시공자 이름은 {_MAX_WORKER_NAME_LEN}자 이하여야 합니다."
            )
        phone = str((entry.get("phone") if is_dict else "") or "").strip()
        if len(phone) > 50:
            raise ShipmentReferenceSchemaError("시공자 전화번호는 50자 이하여야 합니다.")
        if name in seen:
            continue
        seen.add(name)
        row: dict[str, Any] = {
            "name": name,
            "capacity": _coerce_worker_capacity(entry.get("capacity") if is_dict else None),
            "off_dates": _normalize_off_dates(entry.get("off_dates") if is_dict else None),
        }
        if phone:  # 시공자 전화(사장님 2026-12-21) — 있을 때만
            row["phone"] = phone
        out.append(row)
    return out


def _validate_separate_installers(raw: Any) -> list[dict[str, str]]:
    """별도 시공 상자 검증: 최대 50, ``{name:1..200, kind:"partner"|"outsource"}``, 정규화 이름 중복 422.

    저장 형태는 읽기 :func:`~foms.services.erp_shipment_settings.normalize_separate_installers` 가 그대로 받는 꼴이다.
    이름이 빈 줄은 버린다(다른 목록과 같은 관용). 이름 견주기는 출고 화면 시공자 견주기와 같다(앞뒤 공백 빼고 소문자).

    Args:
        raw: request 의 ``separate_installers`` 값(``[{name, kind}]``).

    Returns:
        canonical ``[{"name": str, "kind": str}]``(순서 유지, 이름은 앞뒤 공백만 뺀 글자 그대로).

    Raises:
        ShipmentReferenceSchemaError: 목록 아님 · 개수 초과 · 줄이 객체 아님 · 이름 길이 초과 · 종류가 둘 밖(400).
        ShipmentReferenceDuplicateError: 정규화 이름 중복(422).
    """
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError("별도 시공 목록을 읽지 못했어요. 화면을 새로 고친 뒤 다시 저장해 주세요.")
    if len(raw) > _MAX_SEPARATE_INSTALLERS:
        raise ShipmentReferenceSchemaError(
            f"별도 시공은 {_MAX_SEPARATE_INSTALLERS}개까지 넣을 수 있어요."
        )
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise ShipmentReferenceSchemaError("별도 시공 목록을 읽지 못했어요. 화면을 새로 고친 뒤 다시 저장해 주세요.")
        name = str(entry.get("name") or "").strip()
        if not name:
            continue
        if len(name) > _MAX_WORKER_NAME_LEN:
            raise ShipmentReferenceSchemaError(
                f"별도 시공 이름은 {_MAX_WORKER_NAME_LEN}자까지 쓸 수 있어요."
            )
        kind = entry.get("kind")
        if kind not in SEPARATE_INSTALLER_KINDS:
            raise ShipmentReferenceSchemaError("별도 시공 종류를 골라 주세요(협력사 지방 시공 · 외주 시공).")
        if name.lower() in seen:
            raise ShipmentReferenceDuplicateError(f"별도 시공에 같은 이름이 두 번 있어요: {name}")
        seen.add(name.lower())
        out.append({"name": name, "kind": kind})
    return out


def _check_separate_overlap(stored: Any, canonical: dict[str, Any]) -> None:
    """시공자 목록과 별도 시공 상자에 같은 정규화 이름이 있으면 422(사장님 2026-12-03 답 "저장할 때 막기").

    요청에 실린 쪽은 요청 값, 안 실린 쪽은 저장값과 견준다 — 별도 상자만 저장해도 · 시공자 목록만 저장해도 같은 글로
    막는다. 두 칸 다 요청에 없으면 견주지 않는다(이 저장이 두 목록을 안 바꾼다).

    Args:
        stored: 잠근 ``SystemSetting.setting_value``(없으면 None).
        canonical: :func:`validate_reference_payload` 결과.

    Raises:
        ShipmentReferenceDuplicateError: 겹치는 이름이 있음(422, 글 :data:`SEPARATE_OVERLAP_MESSAGE`).
    """
    if "construction_workers" not in canonical and "separate_installers" not in canonical:
        return
    saved = stored if isinstance(stored, dict) else {}
    workers = canonical.get("construction_workers")
    if workers is None:
        workers = normalize_erp_shipment_workers(saved.get("construction_workers", []))
    separates = canonical.get("separate_installers")
    if separates is None:
        separates = normalize_separate_installers(saved.get("separate_installers", []))
    worker_norms = {str(w.get("name") or "").strip().lower() for w in workers}
    if any(s["name"].strip().lower() in worker_norms for s in separates):
        raise ShipmentReferenceDuplicateError(SEPARATE_OVERLAP_MESSAGE)


def _coerce_worker_capacity(value: Any) -> int:
    """시공자 자수를 0 이상 정수로 강제한다(빈 값·비수·음수는 기본 자수).

    Args:
        value: 폼에서 온 자수(빈 입력은 ``None``, 문자열 숫자도 허용).

    Returns:
        0 이상 int. 변환 불가·음수면 ``DEFAULT_ERP_WORKER_CAPACITY``.
    """
    try:
        capacity = int(value)
    except (TypeError, ValueError):
        return DEFAULT_ERP_WORKER_CAPACITY
    return capacity if capacity >= 0 else DEFAULT_ERP_WORKER_CAPACITY


def _normalize_off_dates(raw: Any) -> list[str]:
    """휴무일 목록을 trim·빈값 제거·순서 유지 dedupe 한 문자열 리스트로 정규화한다.

    Args:
        raw: 휴무일 리스트(그 외 타입은 빈 리스트 — 읽기 SSOT 와 동일 관용).

    Returns:
        중복 없는 trim 문자열 리스트(입력 순서 유지). ``None`` 항목은 문자열 ``"None"`` 으로
        새지 않고 버려진다.
    """
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for value in raw:
        text = "" if value is None else str(value).strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _coerce_sort_order(value: Any) -> int:
    """sort_order 를 0..9999 정수로 강제한다(비수/범위밖은 400)."""
    if value in (None, ""):
        return 999
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ShipmentReferenceSchemaError("sort_order는 정수여야 합니다.")
    if n < 0 or n > 9999:
        raise ShipmentReferenceSchemaError("sort_order는 0..9999 범위여야 합니다.")
    return n


def validate_reference_payload(payload: Any) -> dict[str, Any]:
    """exact list schema 로 request payload 를 검증·정규화한다.

    ``construction_workers`` 는 key 가 있을 때만 canonical 에 실린다. 없으면 결과에서 빠져
    :func:`_write_canonical` 의 merge 가 기존 저장값을 보존한다(부분 저장 클라이언트가 시공자
    마스터를 통째로 지우는 사고 방지 — 삭제는 빈 리스트를 명시해야 한다).

    Args:
        payload: request JSON body(``settings_version`` 등 제어 필드는 호출부가 이미 분리).

    Returns:
        canonical dict ``{construction_time, drawing_managers, measurement_managers,
        site_extra}`` (+ payload 에 있었으면 ``construction_workers``).

    Raises:
        ShipmentReferenceSchemaError: 임의 필드·타입/길이/개수 위반(400).
        ShipmentReferenceDuplicateError: 중복 normalized entry(422).
    """
    if not isinstance(payload, dict):
        raise ShipmentReferenceSchemaError("payload는 객체여야 합니다.")
    unknown = set(payload) - _ALLOWED_FIELDS
    if unknown:
        raise ShipmentReferenceSchemaError(f"허용되지 않은 필드: {sorted(unknown)}")
    canonical: dict[str, Any] = {
        "construction_time": _trimmed_string_list(
            payload.get("construction_time", []),
            field="construction_time", max_items=_MAX_CONSTRUCTION_TIME, max_len=50,
        ),
        "drawing_managers": _validate_drawing_managers(payload.get("drawing_managers", [])),
        "measurement_managers": _validate_measurement_managers(
            payload.get("measurement_managers", [])
        ),
        "site_extra": _trimmed_string_list(
            payload.get("site_extra", []),
            field="site_extra", max_items=_MAX_SITE_EXTRA, max_len=500,
        ),
    }
    if "construction_workers" in payload:
        canonical["construction_workers"] = _validate_construction_workers(
            payload["construction_workers"]
        )
    # AS 기사도 시공자 마스터와 같은 규칙 — key 가 있을 때만 싣는다(없으면 기존 값 보존, 비우려면 빈 리스트).
    if "as_technicians" in payload:
        canonical["as_technicians"] = _trimmed_string_list(
            payload["as_technicians"],
            field="as_technicians", max_items=_MAX_AS_TECHNICIANS, max_len=200,
        )
    # 발주사 선택지도 같은 규칙 — key 가 있을 때만 싣는다(빈 목록이면 읽을 때 기본 선택지로 돌아간다).
    if "orderer_options" in payload:
        canonical["orderer_options"] = _trimmed_string_list(
            payload["orderer_options"],
            field="orderer_options", max_items=_MAX_ORDERER_OPTIONS, max_len=40,
        )
    # 별도 시공도 같은 규칙 — key 가 있을 때만 싣는다(없으면 기존 값 보존, 비우려면 빈 리스트).
    if "separate_installers" in payload:
        canonical["separate_installers"] = _validate_separate_installers(payload["separate_installers"])
    return canonical


# --------------------------------------------------------------------------- #
# legacy projection(read 소비처 무회귀) — loader 가 사용
# --------------------------------------------------------------------------- #
def project_to_legacy_shape(raw: Any) -> dict[str, Any]:
    """저장된 collection(신/구 어느 형태든)을 legacy loader 출력 스키마로 투영한다.

    read 소비처(도면 마법사·견적·지도·대시보드 등)는 ``drawing_manager``(list)+
    ``drawing_manager_en``(dict)+``measurement_manager``+``construction_workers`` 를 읽는다.
    canonical 저장은 ``drawing_managers``/``measurement_managers`` 이므로 여기서 legacy 로
    되돌린다(저장 형태에 무관하게 동일 출력 → 소비처 무회귀).

    Args:
        raw: ``SystemSetting.setting_value``(dict) 또는 falsy.

    Returns:
        ``{construction_time, drawing_manager, drawing_manager_en, measurement_managers 원본,
        construction_workers 원본, site_extra}`` — measurement/worker 정규화는 loader 가 수행.
    """
    data = raw if isinstance(raw, dict) else {}
    if isinstance(data.get("drawing_managers"), list):
        managers = normalize_drawing_managers(data["drawing_managers"])
    else:
        managers = backfill_drawing_managers_from_legacy(
            data.get("drawing_manager"), data.get("drawing_manager_en")
        )
    drawing_manager = [m["name"] for m in managers]
    drawing_manager_en = {m["name"]: m["english_name"] for m in managers if m["english_name"]}
    drawing_manager_phone = {m["name"]: m["phone"] for m in managers if m.get("phone")}
    measurement = data.get("measurement_managers")
    if not isinstance(measurement, list):
        measurement = data.get("measurement_manager", [])
    return {
        "construction_time": data.get("construction_time", []),
        "drawing_manager": drawing_manager,
        "drawing_manager_en": drawing_manager_en,
        "drawing_manager_phone": drawing_manager_phone,
        "measurement_manager": measurement,
        "construction_workers": data.get("construction_workers", []),
        "as_technicians": data.get("as_technicians", []),
        "separate_installers": data.get("separate_installers", []),
        "orderer_options": data.get("orderer_options", []),
        "site_extra": data.get("site_extra", []),
    }


# --------------------------------------------------------------------------- #
# command: version(If-Match) + receipt/idempotency + audit 를 한 transaction 에
# --------------------------------------------------------------------------- #
def request_hash_for(payload: Any) -> str:
    """canonical payload 의 sha256 hex(same-key/different-hash 감지·receipt 저장용)."""
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _lookup_receipt(
    session: Session, actor_user_id: int, idempotency_key: str
) -> Optional[SystemSettingReceipt]:
    return (
        session.query(SystemSettingReceipt)
        .filter(
            SystemSettingReceipt.actor_user_id == actor_user_id,
            SystemSettingReceipt.policy_id == SHIPMENT_REFERENCE_POLICY_ID,
            SystemSettingReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


class ReferenceUpdateResult:
    """command 결과(호출부가 HTTP 응답으로 변환). ``replayed`` 면 business write 미수행."""

    def __init__(self, *, version: int, receipt_id: str, body: dict, replayed: bool) -> None:
        self.version = version
        self.receipt_id = receipt_id
        self.body = body
        self.replayed = replayed


def update_shipment_reference_lists(
    session: Session,
    *,
    actor_user_id: int,
    payload: Any,
    if_match_version: Optional[int],
    idempotency_key: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
) -> ReferenceUpdateResult:
    """reference 리스트를 optimistic lock + receipt + audit 로 원자 갱신한다.

    호출부가 ``session.commit()`` 을 소유한다. 순서: schema 검증 → SystemSetting row
    ``FOR UPDATE`` 잠금 → idempotency 조회(replay) → If-Match(version) 검증 → canonical
    저장(payload 에 없는 key 는 기존 값 보존) → version bump → receipt/SecurityLog 기록.

    Args:
        session: business transaction 세션(커밋 미수행).
        actor_user_id: 요청 actor(receipt 소유자·audit 주체).
        payload: request body(제어 필드 제외한 reference 리스트).
        if_match_version: client 가 보낸 현재 version(None 이면 428).
        idempotency_key: UUID 문자열(≤64자) 또는 None(dedupe 안 함).
        now: 테스트용 시각 주입(기본 now_utc_naive()).

    Returns:
        ReferenceUpdateResult(version/receipt_id/body/replayed).

    Raises:
        ShipmentReferenceSchemaError/DuplicateError: 스키마/중복 위반(400/422).
        ShipmentReferencePreconditionError: If-Match 누락(428).
        ShipmentReferenceConflictError: If-Match 불일치(409, 현재 version 동봉).
        ShipmentReferenceIdempotency*Error: replay window 초과/hash 불일치(409).
    """
    canonical = validate_reference_payload(payload)  # 400/422 먼저(잠금 전).
    req_hash = request_hash_for(canonical)
    now = now or now_utc_naive()

    setting = (
        session.query(SystemSetting)
        .filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY)
        .with_for_update()
        .one_or_none()
    )
    current_version = setting.version if setting is not None else 0

    if idempotency_key is not None:
        existing = _lookup_receipt(session, actor_user_id, idempotency_key)
        if existing is not None:
            if now > existing.expires_at:
                raise ShipmentReferenceIdempotencyExpiredError("idempotency key expired.")
            if existing.request_hash != req_hash:
                raise ShipmentReferenceIdempotencyConflictError("idempotency key reused.")
            return ReferenceUpdateResult(
                version=existing.resulting_version,
                receipt_id=str(existing.read_receipt_id),
                body=existing.response_body,
                replayed=True,
            )

    if if_match_version is None:
        raise ShipmentReferencePreconditionError("If-Match(settings_version)가 필요합니다.")
    if if_match_version != current_version:
        raise ShipmentReferenceConflictError(current_version)
    # 시공자 ↔ 별도 시공 겹침은 잠근 저장값과 견준다(요청에 한쪽만 실려도 막는다).
    _check_separate_overlap(setting.setting_value if setting is not None else None, canonical)

    setting = _write_canonical(session, setting, canonical)
    setting.version = current_version + 1

    receipt_id = str(uuid.uuid4())
    body = {"success": True, "data": {"version": setting.version, "settings": canonical}}
    receipt = SystemSettingReceipt(
        read_receipt_id=receipt_id,
        actor_user_id=actor_user_id,
        setting_key=SHIPMENT_REFERENCE_SETTING_KEY,
        policy_id=SHIPMENT_REFERENCE_POLICY_ID,
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        response_status=200,
        response_body=body,
        resulting_version=setting.version,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    )
    session.add(receipt)
    session.add(SecurityLog(
        user_id=actor_user_id,
        message=f"SHIPMENT_REFERENCE_UPDATE key={SHIPMENT_REFERENCE_SETTING_KEY} version={setting.version}",
    ))
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        if idempotency_key is None:
            raise
        winner = _lookup_receipt(session, actor_user_id, idempotency_key)
        if winner is None:
            raise
        return ReferenceUpdateResult(
            version=winner.resulting_version, receipt_id=str(winner.read_receipt_id),
            body=winner.response_body, replayed=True,
        )
    return ReferenceUpdateResult(
        version=setting.version, receipt_id=receipt_id, body=body, replayed=False,
    )


def _write_canonical(
    session: Session, setting: Optional[SystemSetting], canonical: dict[str, Any]
) -> SystemSetting:
    """canonical 리스트를 setting_value 에 병합 저장한다(canonical 에 없는 key 는 보존).

    기존 row 가 없으면 생성한다(version=0 baseline → 호출부가 1 로 bump). merge 이므로
    payload 가 보내지 않은 key(예: ``construction_workers``)의 기존 값은 유실되지 않는다.
    """
    import copy

    from sqlalchemy.orm.attributes import flag_modified

    if setting is None:
        setting = SystemSetting(
            setting_key=SHIPMENT_REFERENCE_SETTING_KEY, version=0,
            description="ERP 출고 reference 리스트(SHIPMENT-REFERENCE-01)",
        )
        session.add(setting)
        session.flush()  # FOR UPDATE 이후 신규 row 를 즉시 물화(version bump 대상 확보).
    value = copy.deepcopy(setting.setting_value if isinstance(setting.setting_value, dict) else {})
    value.update(canonical)
    value.pop("drawing_manager", None)  # old drawing 필드는 canonical 로 대체(중복 제거).
    value.pop("drawing_manager_en", None)
    value.pop("measurement_manager", None)
    setting.setting_value = value
    flag_modified(setting, "setting_value")
    return setting


__all__ = [
    "SHIPMENT_REFERENCE_POLICY_ID",
    "SHIPMENT_REFERENCE_SETTING_KEY",
    "SEPARATE_OVERLAP_MESSAGE",
    "ShipmentReferenceError",
    "ShipmentReferenceSchemaError",
    "ShipmentReferenceDuplicateError",
    "ShipmentReferencePreconditionError",
    "ShipmentReferenceConflictError",
    "ShipmentReferenceIdempotencyExpiredError",
    "ShipmentReferenceIdempotencyConflictError",
    "ReferenceUpdateResult",
    "normalize_drawing_managers",
    "backfill_drawing_managers_from_legacy",
    "validate_reference_payload",
    "project_to_legacy_shape",
    "request_hash_for",
    "update_shipment_reference_lists",
]
