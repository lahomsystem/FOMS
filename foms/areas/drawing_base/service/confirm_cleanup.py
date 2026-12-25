"""도면 확정 때 지난 요청 정리의 규칙."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from foms.areas.drawing_base.queries.confirm_cleanup import (
    count_superseded_rows,
    load_structured_data_by_order,
    read_drawing_rows,
    without_superseded_rows,
)
from foms.areas.drawing_base.service.key_safety import history_referenced_keys
from foms.areas.drawing_base.service.transfer import clean_sheet_id

#: 도면 교체를 판정할 전달 이력 항목과 그 안의 파일 목록 필드. 수정요청(REQUEST_REVISION)의
#: files 는 영업이 올린 참고사진이라 도면 교체와 무관하다 — 넣지 않는다.
_DRAWING_HISTORY_FIELDS: dict[str, tuple[str, ...]] = {
    "TRANSFER": ("files", "previous_current_files"),
    "CONFIRM_RECEIPT": ("files",),
}
_DRAWING_CATEGORY = "drawing"


def _file_key(entry: Any) -> str:
    """도면 파일 dict 의 storage key(없으면 빈 문자열)."""
    if not isinstance(entry, dict):
        return ""
    return str(entry.get("key") or "").strip()


def _normalize_file_entry(entry: dict[str, Any]) -> dict[str, str]:
    """structured_data 에 저장할 도면 파일 항목 모양으로 맞춘다."""
    key = _file_key(entry)
    filename = (entry.get("filename") or key.rsplit("/", 1)[-1]).strip()
    out = {
        "key": key,
        "filename": filename,
        # 저장 URL 은 믿지 않는다(검증 없이 저장된 옛 값). key 로만 만든다.
        "view_url": f"/api/files/view/{key}" if key else "",
        "download_url": f"/api/files/download/{key}" if key else "",
    }
    # 마법사 시트 신원은 확정 뒤에도 남긴다 — 확정 뒤 같은 시트 재전달이 옛 판을 찾는 축이다
    # (replace_same_sheet_files).
    sheet_id = clean_sheet_id(entry.get("sheet_id"))
    if sheet_id:
        out["sheet_id"] = sheet_id
    # 도면↔품목 연결도 남긴다 — 확정 뒤 품목 취소가 그 품목 도면을 찾는 축(DRAWING-PARTIAL-CONFIRM).
    item_uids = [u.strip() for u in (entry.get("item_uids") or []) if isinstance(u, str) and u.strip()]
    if item_uids:
        out["item_uids"] = item_uids
    return out


def resolve_final_drawing_files(structured_data: Any) -> list[dict[str, str]]:
    """확정본 도면 목록 — 전달 API 가 이미 계산해 둔 ``drawing_current_files`` 를 정규화만 한다.

    생산 작업 시트 썸네일(``foms/services/production_sheet_view.py``)도 이 함수를 쓴다. 확정 목록과 같은
    답이어야 생산이 영업이 확정한 도면을 본다.

    Args:
        structured_data: 주문 ``structured_data``(dict 가 아니면 빈 목록).

    Returns:
        key 가 있는 항목만, 저장 순서(=도면 번호) 그대로.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    return [
        _normalize_file_entry(f)
        for f in (sd.get("drawing_current_files") or [])
        if _file_key(f)
    ]


def _history_file_keys(item: dict[str, Any]) -> set[str]:
    """전달 이력 한 줄이 도면으로 가리킨 storage key 들(key 가 없는 파일은 빈 글자로 들어온다)."""
    fields = _DRAWING_HISTORY_FIELDS.get(str(item.get("action") or "").upper(), ())
    return {_file_key(entry) for field in fields for entry in item.get(field) or []}


def superseded_drawing_keys(structured_data: Any) -> frozenset[str]:
    """교체된 옛 도면의 storage key 집합.

    전달 이력 TRANSFER 의 ``files``·``previous_current_files`` 와 CONFIRM_RECEIPT 의 ``files``
    에 한 번이라도 올랐지만 지금 ``drawing_current_files`` 에 없는 key 다. 전달 취소된 전달은
    이력에서 빠지므로(``cancel-transfer``) 여기에도 안 잡힌다.

    Args:
        structured_data: 주문 ``structured_data``(dict 가 아니면 빈 집합).

    Returns:
        화면 목록에서 빼야 할 key 집합.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    current = {_file_key(f) for f in (sd.get("drawing_current_files") or [])}
    transferred: set[str] = set()
    for item in sd.get("drawing_transfer_history") or []:
        if isinstance(item, dict):
            transferred.update(_history_file_keys(item))
    return frozenset(transferred - current - {""})


def is_superseded_drawing_row(row: Any, keys: frozenset[str]) -> bool:
    """첨부 행이 교체된 옛 도면인가 — ``category='drawing'`` 이고 key 가 ``keys`` 에 있다."""
    category = str(getattr(row, "category", "") or "").strip().lower()
    storage_key = str(getattr(row, "storage_key", "") or "").strip()
    return category == _DRAWING_CATEGORY and storage_key in keys


def _superseded_keys_by_order(structured_data_by_order: Mapping[int, Any]) -> dict[int, list[str]]:
    """옛 key 가 있는 주문만 ``{order_id: [옛 key …]}`` 로 모은다."""
    keys_by_order = {int(oid): sorted(superseded_drawing_keys(sd)) for oid, sd in structured_data_by_order.items()}
    return {oid: keys for oid, keys in keys_by_order.items() if keys}


def exclude_superseded_drawing_rows(query: Any, structured_data_by_order: Mapping[int, Any]) -> Any:
    """``OrderAttachment`` 쿼리에서 교체된 옛 도면 행을 SQL 로 뺀다(개수·limit 이 정확하다).

    Args:
        query: ``OrderAttachment`` 컬럼을 거르는 쿼리.
        structured_data_by_order: ``{order_id: structured_data}`` — 쿼리에 걸린 주문들.

    Returns:
        뺄 행이 없으면 받은 쿼리 그대로, 있으면 ``NOT (도면 AND 주문별 옛 key)`` 를 건 쿼리.
    """
    keys_by_order = _superseded_keys_by_order(structured_data_by_order)
    return without_superseded_rows(query, keys_by_order) if keys_by_order else query


def superseded_drawing_row_counts(db: Any, structured_data_by_order: Mapping[int, Any]) -> dict[int, int]:
    """주문별로 살아 있는 교체된 옛 도면 행 수(R3 — 개수 쿼리가 목록과 같은 수를 내게).

    옛 key 가 있는 주문만 모아 ``GROUP BY order_id`` 쿼리 1회. 옛 key 가 없으면 쿼리 0회.
    ORM 조회라 전역 tombstone 필터(``deleted_at IS NULL``)를 받는다.

    Args:
        db: SQLAlchemy 세션.
        structured_data_by_order: ``{order_id: structured_data}``.

    Returns:
        ``{order_id: 옛 도면 행 수}`` — 0 인 주문은 빠진다.
    """
    keys_by_order = _superseded_keys_by_order(structured_data_by_order)
    return count_superseded_rows(db, keys_by_order) if keys_by_order else {}


def discount_superseded_drawing_rows(
    db: Any, counts: dict[int, int], structured_data_by_order: Mapping[int, Any]
) -> dict[int, int]:
    """전체 첨부 개수 ``counts`` 에서 옛 도면 행 수를 뺀다(제자리 수정 후 같은 dict 반환).

    생산·시공 raw SQL·주문 대시보드 ORM·모바일 단건 개수(R3 네 곳)가 기존 카운트 뒤에 부른다.
    0 이 되면 키를 지운다(원래 GROUP BY 결과처럼 "행 없음").
    """
    for oid, n in superseded_drawing_row_counts(db, structured_data_by_order).items():
        left = int(counts.get(oid, 0)) - n
        if left > 0:
            counts[oid] = left
        else:
            counts.pop(oid, None)
    return counts


def drop_superseded_drawing_rows(
    db: Any,
    rows: Iterable[Any],
    *,
    structured_data_by_order: Mapping[int, Any] | None = None,
) -> list[Any]:
    """이미 읽은 첨부 행 목록에서 교체된 옛 도면 행을 뺀다(순서 유지).

    도면 행이 있는 주문만 판정한다. ``structured_data_by_order`` 에 없는 주문의 structured_data
    는 :func:`load_structured_data_by_order` 로 한 번에 읽는다.

    Args:
        db: SQLAlchemy 세션(모자란 structured_data 를 읽을 때만 쓴다).
        rows: ``order_id``·``category``·``storage_key`` 를 가진 첨부 행.
        structured_data_by_order: 부르는 쪽이 이미 가진 ``{order_id: structured_data}``.

    Returns:
        옛 도면 행을 뺀 목록.
    """
    rows = list(rows)
    drawing_order_ids = {
        int(r.order_id) for r in rows
        if str(getattr(r, "category", "") or "").strip().lower() == _DRAWING_CATEGORY
    }
    if not drawing_order_ids:
        return rows
    known = dict(structured_data_by_order or {})
    missing = drawing_order_ids - set(known)
    if missing:
        known.update(load_structured_data_by_order(db, missing))
    keys_by_order = {oid: superseded_drawing_keys(known.get(oid)) for oid in drawing_order_ids}
    return [
        r for r in rows
        if not is_superseded_drawing_row(r, keys_by_order.get(int(r.order_id), frozenset()))
    ]


def stray_drawing_rows(db: Any, order_id: int, structured_data: Any) -> list[Any]:
    """도면 칸에 따로 올라온 파일 — 도면 작업실 사본 카드.

    살아 있는 ``category='drawing'`` 첨부 중 도면 기록(현재본·전달·확정·수정요청 참고사진)이
    한 번도 가리킨 적 없는 행이다. 주문 화면 '직접 업로드' 배지처럼 최종 도면이 있을 때만
    고른다(최종이 없으면 비교할 기준이 없다).

    Args:
        db: 활성 세션(전역 tombstone 필터로 지운 행은 빠진다).
        order_id: 대상 주문 id.
        structured_data: 주문 ``structured_data``.

    Returns:
        올린 시각 새것 먼저 ``OrderAttachment`` 목록.
    """
    if not resolve_final_drawing_files(structured_data):
        return []
    referenced = history_referenced_keys(structured_data)
    rows = read_drawing_rows(db, order_id)
    return [r for r in rows if str(r.storage_key or "").strip() not in referenced]


def finalize_drawing_files_on_confirm(
    db: Any,
    order_id: int,
    structured_data: dict[str, Any],
) -> tuple[list[dict[str, str]], int]:
    """고객컨펌 완료본을 ``structured_data['drawing_current_files']`` 에 쓴다. 아무것도 지우지 않는다.

    Args:
        db: 부르는 쪽의 꼴을 맞추려고 받는다(확정은 DB 행을 건드리지 않는다).
        order_id: 부르는 쪽의 꼴을 맞추려고 받는다.
        structured_data: 주문 ``structured_data``(제자리에서 고친다).

    Returns:
        ``(확정본, 0)``. 두 번째 값은 부르는 쪽(``erp_orders_draftsman.py`` 고객컨펌 완료 주소)이
        받아 두는 삭제 수다 — 확정은 더 이상 지우지 않으므로 늘 0 이다.
    """
    del db, order_id
    final_files = resolve_final_drawing_files(structured_data)
    structured_data["drawing_current_files"] = final_files
    return final_files, 0
