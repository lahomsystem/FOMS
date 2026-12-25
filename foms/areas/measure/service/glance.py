"""휴대폰 한눈 목록을 담당마다 묶고, 현장 메모 한 줄을 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.measure.schemas.color_slots import MANAGER_COLOR_SLOT_COUNT, manager_color_key, manager_color_slot
from foms.areas.measure.schemas.visit_marks import UNASSIGNED_MANAGER_LABEL
from foms.areas.measure.schemas.visit_time import measurement_glance_time_key


def _manager_key(name: Any) -> str:
    """담당자를 묶을 때 쓰는 이름. 앞뒤 빈칸을 떼고 소문자로 바꾸며 '-' 는 빈 글자로 본다.

    PC 이미지 저장의 ``normalizeExportManagerKey`` 와 규칙이 같아야 한다.
    """
    return manager_color_key(name)


def _manager_label(name: Any) -> str:
    text = name.strip() if isinstance(name, str) else ""
    return text if text and text != "-" else UNASSIGNED_MANAGER_LABEL


def _phone_present(phone: Any) -> bool:
    text = phone.strip() if isinstance(phone, str) else ""
    return bool(text) and text != "-"


def _row_visit_time(row: Any) -> Any:
    """템플릿 시간 칩(``_t``)과 같은 원천: ``structured_data.schedule.measurement.time``."""
    sd = row.get("structured_data") if isinstance(row, dict) else None
    schedule = sd.get("schedule") if isinstance(sd, dict) else None
    measurement = schedule.get("measurement") if isinstance(schedule, dict) else None
    return measurement.get("time") if isinstance(measurement, dict) else None


def build_measurement_glance_groups(rows: list, color_slots: Optional[dict] = None) -> list:
    """행 순서 그대로 같은 담당자의 **연속 구간**을 묶고, 묶음 안 행만 방문 시각 이른 순으로 정렬한다.

    묶음 자체의 순서·경계는 입력(PC 표) 순서 그대로다. 묶음 안 정렬 키는
    ``measurement_glance_time_key`` (숫자 시각 → '오전' → '오후' → 종일 → 미상, 같은 키는 원래 순서).
    방문 시각은 **전날 17시에 확정한 계획값**이다 — 당일 바뀌어도 ERP 에 들어오지 않으므로
    이 정렬은 계획의 표시 순서일 뿐 실제 방문 순서를 보장하지 않는다.

    원소: ``{key, manager_name, manager_phone, rows, done, total, color_slot, order_no}``.
    ``manager_phone`` 은 묶음 안에서 처음 나온 비어 있지 않은 값(번호 정규화는 템플릿이 한다).
    ``done`` 은 ``measurement_visit_done`` 수.

    ``color_slot`` 은 담당 색 칸(1~8, 담당 없음 0 — :mod:`foms.services.measurement.manager_color`,
    ``color_slots`` 는 :func:`~foms.services.measurement.manager_color.load_manager_color_slots` 결과).
    ``order_no`` 는 오늘 목록에서 그 담당이 처음 나온 순서(1, 2, 3 …, 담당 없음 0) — 탭과 띠의
    번호 칸(색이 안 갈리는 사람을 위한 두 번째 단서). 같은 담당이 두 묶음으로 갈려도 같은 번호다.
    """
    groups = _runs_of_manager(rows or [])
    slot_by_key = _slots_by_manager(groups, color_slots)
    order_by_key: dict = {}
    for grp in groups:
        grp["color_slot"] = slot_by_key.get(grp["key"], 0)
        if grp["key"] and grp["key"] not in order_by_key:
            order_by_key[grp["key"]] = len(order_by_key) + 1
        grp["order_no"] = order_by_key.get(grp["key"], 0)
        # sorted 는 안정 정렬 — 같은 시각 키는 PC 표 순서를 지킨다.
        grp["rows"] = sorted(grp["rows"], key=lambda r: measurement_glance_time_key(_row_visit_time(r)))
    return groups


def _runs_of_manager(rows: list) -> list:
    """같은 담당이 잇달아 나오는 줄끼리 묶는다. 줄 순서는 그대로다."""
    groups: list = []
    for row in rows:
        key = _manager_key(row.get("manager_name"))
        if not groups or groups[-1]["key"] != key:
            groups.append({
                "key": key,
                "manager_name": _manager_label(row.get("manager_name")),
                "manager_phone": row.get("manager_phone"),
                "rows": [],
                "done": 0,
                "total": 0,
            })
        grp = groups[-1]
        # 첫 행에 번호가 없어도 묶음 안 다른 행의 번호로 전화 링크를 살린다(같은 담당자).
        if not _phone_present(grp["manager_phone"]) and _phone_present(row.get("manager_phone")):
            grp["manager_phone"] = row.get("manager_phone")
        grp["rows"].append(row)
        grp["total"] += 1
        if row.get("measurement_visit_done"):
            grp["done"] += 1
    return groups


def _slots_by_manager(groups: list, color_slots: Optional[dict]) -> dict:
    """담당마다 색 칸 번호.

    영업팀 명부 담당은 고정 칸이고, 명부 밖 이름(외주 등)은 그날 비어 있는 칸을 받는다.
    해시로 정하는 예비 칸은 명부 담당과 같은 색이 될 수 있어 빈 칸이 없을 때만 쓴다.
    """
    keys = [grp["key"] for grp in groups if grp["key"]]
    slots = {key: manager_color_slot(key, color_slots) for key in keys if color_slots and key in color_slots}
    for key in keys:
        if key not in slots:
            used = set(slots.values())
            free = [s for s in range(1, MANAGER_COLOR_SLOT_COUNT + 1) if s not in used]
            slots[key] = free[0] if free else manager_color_slot(key, color_slots)
    return slots


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def build_site_memo(order: Any) -> dict[str, Any]:
    """카드 행에 합칠 키: ``site_memo``(5종 문자열) 와 ``site_memo_count``(빈 칸 제외 개수)."""
    sd = getattr(order, "structured_data", None) or {}
    notes = sd.get("notes") if isinstance(sd, dict) else None
    notes = notes if isinstance(notes, dict) else {}
    naver = sd.get("naver") if isinstance(sd, dict) else None
    naver = naver if isinstance(naver, dict) else {}
    memo = {
        "address": _text(notes.get("address_note")),
        "phone": _text(notes.get("phone_note")),
        "measure": _text(notes.get("measurement_note")),
        "notes": _text(getattr(order, "notes", None)),
        "request": _text(naver.get("shipping_memo")),
    }
    return {"site_memo": memo, "site_memo_count": sum(1 for v in memo.values() if v)}
