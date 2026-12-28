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

#: 도면이 바뀌었는지 볼 전달 이력 항목과, 그 안에서 파일 목록을 담은 칸. 수정 요청(REQUEST_REVISION)의
#: files 는 영업이 올린 참고 사진이라 도면이 바뀐 것과 상관없으므로 넣지 않는다.
_DRAWING_HISTORY_FIELDS: dict[str, tuple[str, ...]] = {
    "TRANSFER": ("files", "previous_current_files"),
    "CONFIRM_RECEIPT": ("files",),
}
_DRAWING_CATEGORY = "drawing"


def _file_key(entry: Any) -> str:
    """도면 파일 dict 의 저장 key(없으면 빈 글자)."""
    if not isinstance(entry, dict):
        return ""
    return str(entry.get("key") or "").strip()


def _normalize_file_entry(entry: dict[str, Any]) -> dict[str, str]:
    """``structured_data`` 에 저장할 도면 파일 항목 꼴로 맞춘다."""
    key = _file_key(entry)
    filename = (entry.get("filename") or key.rsplit("/", 1)[-1]).strip()
    out = {
        "key": key,
        "filename": filename,
        # 저장된 주소는 믿지 않는다(확인 없이 저장된 옛 값이 있다). key 로만 만든다.
        "view_url": f"/api/files/view/{key}" if key else "",
        "download_url": f"/api/files/download/{key}" if key else "",
    }
    # 어느 마법사 시트인지는 확정 뒤에도 남긴다. 확정 뒤 같은 시트를 다시 전달할 때 옛 판을 이것으로 찾는다
    # (replace_same_sheet_files).
    sheet_id = clean_sheet_id(entry.get("sheet_id"))
    if sheet_id:
        out["sheet_id"] = sheet_id
    # 도면과 품목의 연결도 남긴다. 확정 뒤 품목을 취소할 때 그 품목의 도면을 이것으로 찾는다.
    item_uids = [u.strip() for u in (entry.get("item_uids") or []) if isinstance(u, str) and u.strip()]
    if item_uids:
        out["item_uids"] = item_uids
    # 펜으로 고친 도면은 처음 원본과 펜 기록이 어디 있는지도 남긴다. 이것이 빠지면 다시 열었을 때 손글씨가 그림에 굳어 지워지지 않는다.
    for name in ("pen_base_key", "pen_note_key"):
        if entry.get(name):
            out[name] = str(entry[name])
    return out


def resolve_final_drawing_files(structured_data: Any) -> list[dict[str, str]]:
    """확정본 도면 목록. 전달 API 가 이미 계산해 둔 ``drawing_current_files`` 의 꼴만 맞춘다.

    생산 작업 시트의 작은 그림(``foms/services/production_sheet_view.py``)도 이 함수를 쓴다. 확정 목록과 같은
    답이어야 생산이 영업이 확정한 도면을 본다.

    Args:
        structured_data: 주문 ``structured_data``(dict 가 아니면 빈 목록).

    Returns:
        key 가 있는 항목만, 저장된 차례(=도면 번호) 그대로.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    return [
        _normalize_file_entry(f)
        for f in (sd.get("drawing_current_files") or [])
        if _file_key(f)
    ]


def _history_file_keys(item: dict[str, Any]) -> set[str]:
    """전달 이력 한 줄이 도면으로 가리킨 저장 key 들(key 가 없는 파일은 빈 글자로 들어온다)."""
    fields = _DRAWING_HISTORY_FIELDS.get(str(item.get("action") or "").upper(), ())
    return {_file_key(entry) for field in fields for entry in item.get(field) or []}


def superseded_drawing_keys(structured_data: Any) -> frozenset[str]:
    """새 도면으로 바뀌어 밀려난 옛 도면의 저장 key 모음.

    전달 이력 TRANSFER 의 ``files`` · ``previous_current_files`` 와 CONFIRM_RECEIPT 의 ``files``
    에 한 번이라도 올랐지만 지금 ``drawing_current_files`` 에는 없는 key 다. 전달을 취소하면 이력에서
    빠지므로(``cancel-transfer``) 여기에도 잡히지 않는다.

    Args:
        structured_data: 주문 ``structured_data``(dict 가 아니면 빈 모음).

    Returns:
        화면 목록에서 빼야 할 key 모음.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    current = {_file_key(f) for f in (sd.get("drawing_current_files") or [])}
    transferred: set[str] = set()
    for item in sd.get("drawing_transfer_history") or []:
        if isinstance(item, dict):
            transferred.update(_history_file_keys(item))
    return frozenset(transferred - current - {""})


def is_superseded_drawing_row(row: Any, keys: frozenset[str]) -> bool:
    """첨부 줄이 밀려난 옛 도면인지 본다. ``category='drawing'`` 이고 key 가 ``keys`` 에 있어야 한다."""
    category = str(getattr(row, "category", "") or "").strip().lower()
    storage_key = str(getattr(row, "storage_key", "") or "").strip()
    return category == _DRAWING_CATEGORY and storage_key in keys


def _superseded_keys_by_order(structured_data_by_order: Mapping[int, Any]) -> dict[int, list[str]]:
    """옛 key 가 있는 주문만 ``{order_id: [옛 key …]}`` 로 모은다."""
    keys_by_order = {int(oid): sorted(superseded_drawing_keys(sd)) for oid, sd in structured_data_by_order.items()}
    return {oid: keys for oid, keys in keys_by_order.items() if keys}


def exclude_superseded_drawing_rows(query: Any, structured_data_by_order: Mapping[int, Any]) -> Any:
    """``OrderAttachment`` 쿼리에서 밀려난 옛 도면 줄을 SQL 로 뺀다(그래야 개수와 limit 이 정확하다).

    Args:
        query: ``OrderAttachment`` 칸을 거르는 쿼리.
        structured_data_by_order: ``{order_id: structured_data}``. 쿼리에 걸린 주문들이다.

    Returns:
        뺄 줄이 없으면 받은 쿼리 그대로, 있으면 ``NOT (도면 AND 주문마다의 옛 key)`` 를 건 쿼리.
    """
    keys_by_order = _superseded_keys_by_order(structured_data_by_order)
    return without_superseded_rows(query, keys_by_order) if keys_by_order else query


def superseded_drawing_row_counts(db: Any, structured_data_by_order: Mapping[int, Any]) -> dict[int, int]:
    """주문마다 남아 있는 밀려난 옛 도면 줄 수를 센다(개수 쿼리가 목록과 같은 수를 내게 한다).

    옛 key 가 있는 주문만 모아 ``GROUP BY order_id`` 쿼리를 한 번 돌린다. 옛 key 가 없으면 쿼리를 돌리지
    않는다. ORM 조회라 지운 줄을 빼는 공통 거름(``deleted_at IS NULL``)이 함께 걸린다.

    Args:
        db: SQLAlchemy 세션.
        structured_data_by_order: ``{order_id: structured_data}``.

    Returns:
        ``{order_id: 옛 도면 줄 수}``. 0 인 주문은 빠진다.
    """
    keys_by_order = _superseded_keys_by_order(structured_data_by_order)
    return count_superseded_rows(db, keys_by_order) if keys_by_order else {}


def discount_superseded_drawing_rows(
    db: Any, counts: dict[int, int], structured_data_by_order: Mapping[int, Any]
) -> dict[int, int]:
    """전체 첨부 개수 ``counts`` 에서 옛 도면 줄 수를 뺀다(받은 dict 를 고쳐 그대로 돌려준다).

    생산 · 시공의 직접 SQL, 주문 현황판의 ORM, 모바일의 한 건 개수 네 곳이 원래 개수를 센 뒤에 부른다.
    0 이 되면 칸을 없앤다(원래 GROUP BY 결과처럼 "줄 없음"이 되게 한다).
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
    """이미 읽은 첨부 줄 목록에서 밀려난 옛 도면 줄을 뺀다(차례는 그대로).

    도면 줄이 있는 주문만 가린다. ``structured_data_by_order`` 에 없는 주문의 ``structured_data``
    는 :func:`load_structured_data_by_order` 로 한 번에 읽는다.

    Args:
        db: SQLAlchemy 세션(모자란 ``structured_data`` 를 읽을 때만 쓴다).
        rows: ``order_id`` · ``category`` · ``storage_key`` 를 가진 첨부 줄.
        structured_data_by_order: 부르는 쪽이 이미 가진 ``{order_id: structured_data}``.

    Returns:
        옛 도면 줄을 뺀 목록.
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
    """도면 칸에 따로 올라온 파일. 도면 작업실의 사본 카드에 쓴다.

    지우지 않은 ``category='drawing'`` 첨부 가운데 도면 기록(지금 도면 · 전달 · 확정 · 수정 요청 참고 사진)이
    한 번도 가리킨 적 없는 줄이다. 주문 화면의 '직접 업로드' 표시처럼 최종 도면이 있을 때만
    고른다(최종 도면이 없으면 견줄 기준이 없다).

    Args:
        db: 쓰고 있는 세션(공통 거름으로 지운 줄은 빠진다).
        order_id: 대상 주문 id.
        structured_data: 주문 ``structured_data``.

    Returns:
        올린 시각이 새것부터인 ``OrderAttachment`` 목록.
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
    """고객 컨펌을 마친 판을 ``structured_data['drawing_current_files']`` 에 쓴다. 아무것도 지우지 않는다.

    Args:
        db: 부르는 쪽의 꼴을 맞추려고 받는다(확정은 DB 줄을 건드리지 않는다).
        order_id: 부르는 쪽의 꼴을 맞추려고 받는다.
        structured_data: 주문 ``structured_data``(제자리에서 고친다).

    Returns:
        ``(확정본, 0)``. 두 번째 값은 부르는 쪽(``erp_orders_draftsman.py`` 의 고객 컨펌 완료 주소)이
        받아 두는 지운 수다. 확정은 이제 지우지 않으므로 늘 0 이다.
    """
    del db, order_id
    final_files = resolve_final_drawing_files(structured_data)
    structured_data["drawing_current_files"] = final_files
    return final_files, 0
