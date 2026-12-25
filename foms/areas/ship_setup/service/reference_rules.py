"""출고 설정 명단(도면 담당 · 실측 담당 · 시공자 · 별도 시공)을 다듬고 검사한다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from foms.areas.ship_setup.schemas.reference import (
    _ALLOWED_FIELDS,
    _MAX_AS_TECHNICIANS,
    _MAX_CONSTRUCTION_TIME,
    _MAX_CONSTRUCTION_WORKERS,
    _MAX_DRAWING_MANAGERS,
    _MAX_MEASUREMENT_MANAGERS,
    _MAX_ORDERER_OPTIONS,
    _MAX_SEPARATE_INSTALLERS,
    _MAX_SITE_EXTRA,
    _MAX_WORKER_NAME_LEN,
    SEPARATE_OVERLAP_MESSAGE,
    ShipmentReferenceDuplicateError,
    ShipmentReferenceSchemaError,
)
from foms.services.erp_shipment_settings import (
    DEFAULT_ERP_WORKER_CAPACITY,
    SEPARATE_INSTALLER_KINDS,
    normalize_erp_shipment_workers,
    normalize_separate_installers,
)
from foms.services.orders.structured_data_readers import strip_worker_name_digits


def normalize_drawing_managers(raw: Any) -> list[dict[str, str]]:
    """도면 담당 목록을 ``[{name, english_name}]`` 꼴로 맞춘다.

    이름 글자만 든 옛 목록도 받는다. 이름이 빈 줄은 버리고, 같은 이름은 첫 줄만 남긴다.
    목록이 아니면 빈 목록이다.
    """
    out: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return out
    seen: set[str] = set()
    for entry in raw:
        name, english, phone = _read_drawing_manager(entry)
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(_dm_entry(name, english, phone))
    return out


def _read_drawing_manager(entry: Any) -> tuple[str, str, str]:
    """도면 담당 한 줄에서 이름 · 영문명 · 전화번호를 읽는다. 옛 저장 꼴(이름 글자만)도 받는다."""
    if not isinstance(entry, dict):
        return str(entry).strip(), "", ""
    name = str(entry.get("name") or "").strip()
    english = str(entry.get("english_name") or entry.get("name_en") or "").strip()
    return name, english, str(entry.get("phone") or "").strip()


def _dm_entry(name: str, english: str, phone: str) -> dict[str, str]:
    """도면 담당 한 줄 — 전화번호는 있을 때만 칸을 둔다(옛 저장값 그대로)."""
    row = {"name": name, "english_name": english}
    if phone:
        row["phone"] = phone
    return row


def backfill_drawing_managers_from_legacy(
    drawing_manager: Any, drawing_manager_en: Any
) -> list[dict[str, str]]:
    """옛 두 칸(이름 목록과 영문명 사전)을 한 목록으로 합친다.

    차례는 이름 목록을 따른다. 영문명 사전에만 있는 이름도 잃지 않게 뒤에 붙인다.

    Args:
        drawing_manager: 한글 이름 목록.
        drawing_manager_en: ``{한글 이름: 영문명}``.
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


def _trimmed_string_list(raw: Any, *, field: str, max_items: int, max_len: int) -> list[str]:
    """글자 목록을 검사하고 앞뒤 공백을 뺀다. 개수 · 길이 · 종류가 틀리면 400, 겹치면 422 다."""
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError(f"{field}는 리스트여야 합니다.")
    if len(raw) > max_items:
        raise ShipmentReferenceSchemaError(f"{field}는 최대 {max_items}개입니다.")
    out: list[str] = []
    seen: set[str] = set()
    for value in raw:
        if isinstance(value, dict):  # 화면이 받은 ``{text}`` 꼴을 그대로 돌려보내도 받는다.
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
    """도면 담당 목록을 검사한다. 100명까지이고, 이름이 겹치면 422 다."""
    if not isinstance(raw, list):
        raise ShipmentReferenceSchemaError("drawing_managers는 리스트여야 합니다.")
    if len(raw) > _MAX_DRAWING_MANAGERS:
        raise ShipmentReferenceSchemaError(f"drawing_managers는 최대 {_MAX_DRAWING_MANAGERS}개입니다.")
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in raw:
        name, english, phone = _read_drawing_manager(entry)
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
    """실측 담당 목록을 검사한다. 100명까지다."""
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
    """시공자 목록을 검사한다. 100명까지다.

    읽는 쪽이 시공자를 이름으로만 알아보므로, 이름이 겹치면 거절하지 않고 첫 줄만 남긴다.

    Args:
        raw: 요청의 시공자 목록. 한 줄은 ``{name, capacity, off_dates}`` 이거나 이름 글자(옛 꼴)다.

    Raises:
        ShipmentReferenceSchemaError: 목록이 아니거나, 너무 많거나, 이름이 너무 길다(400).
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
        if phone:  # 시공자 전화는 있을 때만 칸을 둔다
            row["phone"] = phone
        out.append(row)
    return out


def _validate_separate_installers(raw: Any) -> list[dict[str, str]]:
    """별도 시공 목록을 검사한다. 50곳까지다.

    이름이 빈 줄은 버린다. 이름은 출고 화면과 똑같이 앞뒤 공백을 빼고 소문자로 바꿔 견준다.

    Args:
        raw: 요청의 별도 시공 목록(``[{name, kind}]``). 종류는 ``partner`` 나 ``outsource`` 다.

    Raises:
        ShipmentReferenceSchemaError: 모양 · 개수 · 이름 길이 · 종류가 틀렸다(400).
        ShipmentReferenceDuplicateError: 이름이 겹친다(422).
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
    """시공자 목록과 별도 시공 목록에 같은 이름이 있으면 422 로 막는다.

    요청에 없는 쪽은 저장된 값과 견준다. 그래서 한쪽만 저장해도 막힌다. 두 쪽 다 요청에 없으면
    이 저장이 두 목록을 바꾸지 않으니 견주지 않는다.

    Args:
        stored: 잠근 설정의 값. 없으면 None 이다.
        canonical: :func:`validate_reference_payload` 의 결과.

    Raises:
        ShipmentReferenceDuplicateError: 겹치는 이름이 있다(422).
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
    """시공자 자수를 0 이상 정수로 바꾼다. 비었거나 숫자가 아니거나 음수면 기본 자수다."""
    try:
        capacity = int(value)
    except (TypeError, ValueError):
        return DEFAULT_ERP_WORKER_CAPACITY
    return capacity if capacity >= 0 else DEFAULT_ERP_WORKER_CAPACITY


def _normalize_off_dates(raw: Any) -> list[str]:
    """쉬는 날 목록에서 공백과 빈 값, 겹친 날을 빼고 차례는 그대로 둔다. 목록이 아니면 빈 목록이다."""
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
    """차례 번호를 0 부터 9999 까지의 정수로 바꾼다. 벗어나면 400 이다."""
    if value in (None, ""):
        return 999
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ShipmentReferenceSchemaError("sort_order는 정수여야 합니다.")
    if n < 0 or n > 9999:
        raise ShipmentReferenceSchemaError("sort_order는 0..9999 범위여야 합니다.")
    return n


def _validate_as_technicians(raw: Any) -> list[str]:
    return _trimmed_string_list(
        raw, field="as_technicians", max_items=_MAX_AS_TECHNICIANS, max_len=200
    )


def _validate_orderer_options(raw: Any) -> list[str]:
    return _trimmed_string_list(
        raw, field="orderer_options", max_items=_MAX_ORDERER_OPTIONS, max_len=40
    )


#: 요청에 있을 때만 저장하는 목록(차례대로 검사한다). 없으면 저장된 값을 그대로 두고, 비우려면 빈 목록을 보낸다.
_OPTIONAL_LISTS: dict[str, Callable[[Any], list[Any]]] = {
    "construction_workers": _validate_construction_workers,
    "as_technicians": _validate_as_technicians,
    "orderer_options": _validate_orderer_options,
    "separate_installers": _validate_separate_installers,
}


def validate_reference_payload(payload: Any) -> dict[str, Any]:
    """요청에 담긴 명단을 검사하고 저장할 꼴로 바꾼다.

    시공자 목록은 요청에 있을 때만 결과에 넣는다. 그 칸을 모르는 화면이 저장해도 시공자가 통째로
    지워지지 않는다. 다 지우려면 빈 목록을 보낸다.

    Args:
        payload: 요청 본문. 판 번호 같은 칸은 부르는 쪽이 미리 뺀다.

    Raises:
        ShipmentReferenceSchemaError: 모르는 칸이 있거나 종류 · 길이 · 개수가 틀렸다(400).
        ShipmentReferenceDuplicateError: 이름이 겹친다(422).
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
    canonical.update(
        {field: check(payload[field]) for field, check in _OPTIONAL_LISTS.items() if field in payload}
    )
    return canonical


def project_to_legacy_shape(raw: Any) -> dict[str, Any]:
    """저장된 명단을 화면들이 읽는 옛 꼴로 바꾼다.

    도면 · 견적 · 지도 같은 화면은 아직 ``drawing_manager`` 와 ``drawing_manager_en`` 을 읽는다.
    어느 꼴로 저장돼 있어도 답은 같다. 실측 담당과 시공자는 읽는 쪽이 다듬으므로 저장된 그대로 준다.

    Args:
        raw: 설정의 값. 비어 있어도 된다.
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
