"""이미 공장에 뜬 빈 도면 카드 치우기(설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md (A) 3).

도구 ``tools/ops/exclude_blank_drawing_sheets.py`` 가 부르는 판정 · 옮기기 · 되돌리기.

* 판정은 :mod:`foms.services.orders.drawing_blank_sheet` 하나로 한다(마법사 · 서버 거르기와 같은 규칙).
* 옮기기는 '확정 뒤 제품 취소'와 같은 길을 그대로 쓴다 — :func:`plan_partial_confirm` 으로 남길 장을 고르고
  이유만 ``blank_sheet`` 로 바꾼 뒤(:func:`plan_after_confirm_cancel` 과 같은 방법) :func:`apply_partial_confirm` 으로
  ``drawing_current_files`` → ``drawing_excluded_files``. 같은 사본에서 공정 칸을 맞추고(:func:`sync_steps_in_drawing_write`),
  빠진 장의 열린 '작업 중' 기록은 '작업 멈춤'으로 닫는다(:func:`stop_excluded_sheets`). 주문마다 한 거래 · 버전 올림은
  :func:`execute_single_order_write`.
* 되돌리기는 적용 직후 목록과 지금 목록이 같을 때만 옛 목록(차례 그대로)으로 되돌린다. 닫힌 '작업 멈춤' 기록은 되살리지 않는다.

손님 이름 · 전화 · 주소는 결과에 싣지 않는다(주문 번호 · 상태 · 시트 이름 · 파일 key 만).
"""
from __future__ import annotations

import copy
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_blank_sheet import is_blank_sheet
from foms.services.orders.drawing_confirm_partial import apply_partial_confirm, plan_partial_confirm
from foms.services.orders.drawing_remove_one import DRAWING_REMOVE_ONE_POLICY_ID
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.orders.status_constants import STATUS
from foms.services.production.item_cancel_stop import stop_excluded_sheets
from foms.services.production.part_steps_sync import sync_steps_in_drawing_write
from models import Order

#: ``drawing_excluded_files[].excluded_reason`` 값(화면 글은 drawing_confirm_partial_view ``_EXCLUDE_LABELS``).
EXCLUDE_REASON_BLANK_SHEET = "blank_sheet"
#: 같은 묶음으로 뺀 줄 표지 — 되돌리기가 이 값으로 찾는다.
BATCH_FIELD = "excluded_batch"
#: 공정 칸 이벤트 ``trigger``.
TRIGGER_BLANK_SHEET = "blank_sheet_cleanup"
#: 끝난 주문 — 건드리지 않는다.
logger = logging.getLogger(__name__)

FINISHED_STATUSES = frozenset({"COMPLETED", "AS_COMPLETED", "DELETED"})
assert FINISHED_STATUSES <= set(STATUS), "상태 이름이 status_constants.STATUS 와 달라졌다"

# 파일 · 주문 판정 표지(CSV ``verdict``)와 한글 까닭.
V_BLANK = "blank"
V_DRAWN = "drawn"
V_NO_SHEET_ID = "no_sheet_id"
V_SHEET_MISSING = "sheet_missing"
S_FINISHED = "order_finished"
S_ZERO_LEFT = "zero_left"
S_KEYLESS = "keyless_file"
NOTES = {
    V_BLANK: "그림 없는 장 - 뺄 대상",
    V_DRAWN: "그림 있는 장 - 그대로",
    V_NO_SHEET_ID: "시트 번호 없음(손으로 올린 파일) - 건너뜀",
    V_SHEET_MISSING: "시트를 못 찾음 - 건너뜀",
    S_FINISHED: "끝난 주문 - 건너뜀",
    S_ZERO_LEFT: "빼면 남는 도면이 0장 - 건너뜀",
    S_KEYLESS: "key 없는 도면 줄이 있음 - 건너뜀",
}


def _file_key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _as_dict(sd: Any) -> dict[str, Any]:
    if isinstance(sd, str):  # 옛 자료는 문자열로 들어 있다
        try:
            sd = json.loads(sd)
        except (ValueError, TypeError):
            return {}
    return sd if isinstance(sd, dict) else {}


def _sheets_by_id(sd: dict[str, Any]) -> dict[str, dict[str, Any]]:
    dw = sd.get("drawing_wizard")
    sheets = dw.get("sheets") if isinstance(dw, dict) else None
    if not isinstance(sheets, list):
        return {}
    return {str(s["id"]): s for s in sheets if isinstance(s, dict) and s.get("id") is not None}


def is_finished(order: Any) -> bool:
    """끝난 주문인가 — 옛 상태 · 본 흐름 단계 어느 쪽이든 끝이거나 지운 주문."""
    return (str(getattr(order, "status", "") or "") in FINISHED_STATUSES
            or str(getattr(order, "erp_stage_code", "") or "") in FINISHED_STATUSES
            or bool(getattr(order, "deleted_at", None)))


@dataclass
class OrderScan:
    """주문 한 건 판정. ``targets`` 는 뺄 key(지금 차례), ``skip`` 은 주문째 건너뛴 까닭(없으면 ``None``)."""

    order_id: int
    status: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    targets: list[str] = field(default_factory=list)
    skip: Optional[str] = None

    @property
    def will_apply(self) -> bool:
        return bool(self.targets) and self.skip is None


def scan_order(order: Any) -> OrderScan:
    """주문 한 건의 지금 도면을 훑는다(아무것도 바꾸지 않는다).

    CSV 줄: 빈 장 · 건너뛴 파일은 늘 싣고, 그림 있는 장은 빈 장이 있는 주문에서만 싣는다. 끝난 주문은 빈 장만 싣는다.
    """
    sd = _as_dict(getattr(order, "structured_data", None))
    status = str(getattr(order, "erp_stage_code", None) or getattr(order, "status", "") or "")
    scan = OrderScan(order_id=int(order.id), status=status)
    raw = sd.get("drawing_current_files")
    files = [f for f in raw if isinstance(f, dict)] if isinstance(raw, list) else []
    sheets = _sheets_by_id(sd)
    judged: list[tuple[dict[str, Any], str, str]] = []  # (줄, 판정, 시트 이름)
    for f in files:
        sid = str(f.get("sheet_id") or "").strip()
        sheet = sheets.get(sid) if sid else None
        if not sid:
            verdict = V_NO_SHEET_ID
        elif sheet is None:
            verdict = V_SHEET_MISSING
        else:
            verdict = V_BLANK if is_blank_sheet(sheet) else V_DRAWN
        name = str(sheet.get("name") or "") if isinstance(sheet, dict) else ""
        judged.append((f, verdict, name))

    blanks = [f for f, v, _ in judged if v == V_BLANK]
    finished = is_finished(order)
    if blanks:
        if finished:
            scan.skip = S_FINISHED
        elif any(not _file_key(f) for f in files):
            scan.skip = S_KEYLESS   # apply_partial_confirm 이 key 없는 줄을 떨어뜨리므로 손대지 않는다
        elif len(blanks) >= len(files):
            scan.skip = S_ZERO_LEFT
        else:
            scan.targets = [_file_key(f) for f in blanks]
    for f, verdict, name in judged:
        if verdict == V_DRAWN and not blanks:
            continue
        if finished and verdict != V_BLANK:
            continue
        note_key = scan.skip if (verdict == V_BLANK and scan.skip) else verdict
        scan.rows.append({
            "order_id": scan.order_id, "status": status, "sheet_id": str(f.get("sheet_id") or ""),
            "sheet_name": name, "key": _file_key(f),
            "verdict": note_key, "note": NOTES[note_key],
        })
    return scan


def _parse_ids(order_ids: Optional[Iterable[int]]) -> Optional[list[int]]:
    return None if order_ids is None else sorted({int(i) for i in order_ids})


def preview(session: Any, order_ids: Optional[Iterable[int]] = None) -> list[OrderScan]:
    """대상 주문을 훑어 판정만 돌려준다(쓰지 않는다). 도면이 있는 주문만 돌려준다."""
    stmt = select(Order).order_by(Order.id)
    ids = _parse_ids(order_ids)
    if ids is not None:
        stmt = stmt.where(Order.id.in_(ids))
    out: list[OrderScan] = []
    for order in session.scalars(stmt):
        scan = scan_order(order)
        if scan.rows:
            out.append(scan)
    return out


def summarize(scans: list[OrderScan]) -> dict[str, int]:
    """미리 보기 요약 건수."""
    rows = [r for s in scans for r in s.rows]
    return {
        "orders_with_blank": sum(1 for s in scans if any(r["verdict"] in (V_BLANK, S_FINISHED, S_ZERO_LEFT, S_KEYLESS)
                                                         for r in s.rows)),
        "orders_to_apply": sum(1 for s in scans if s.will_apply),
        "files_to_exclude": sum(len(s.targets) for s in scans if s.will_apply),
        "skip_finished_orders": sum(1 for s in scans if s.skip == S_FINISHED),
        "skip_zero_left_orders": sum(1 for s in scans if s.skip == S_ZERO_LEFT),
        "skip_keyless_orders": sum(1 for s in scans if s.skip == S_KEYLESS),
        "skip_no_sheet_id_files": sum(1 for r in rows if r["verdict"] == V_NO_SHEET_ID),
        "skip_sheet_missing_files": sum(1 for r in rows if r["verdict"] == V_SHEET_MISSING),
    }


def _exclude_blank(session: Any, order: Any, keys: list[str], user: Any, batch_id: str, at_iso: str) -> dict[str, Any]:
    """잠근 주문에서 ``keys`` 를 빼는 쓰기(execute_single_order_write 의 콜백 몸통)."""
    sd = copy.deepcopy(_as_dict(order.structured_data))
    before = copy.deepcopy(sd.get("drawing_current_files") or [])
    drop = set(keys)
    keep = [_file_key(f) for f in before if _file_key(f) not in drop]
    plan = plan_partial_confirm(sd, keep, None)
    for e in plan.excluded:   # plan_after_confirm_cancel 과 같은 방법으로 이유만 바꾼다
        e["reason"] = EXCLUDE_REASON_BLANK_SHEET
    apply_partial_confirm(sd, plan, actor_user_id=user.id, at_iso=at_iso)
    for e in sd.get("drawing_excluded_files") or []:
        if isinstance(e, dict) and e.get("excluded_at") == at_iso and _file_key(e) in drop \
                and e.get("excluded_reason") == EXCLUDE_REASON_BLANK_SHEET:
            e[BATCH_FIELD] = batch_id
    sync_steps_in_drawing_write(session, order, sd, actor_user_id=user.id, trigger=TRIGGER_BLANK_SHEET)
    stop_excluded_sheets(session, order, [e["key"] for e in plan.excluded], user)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    return {
        "order_id": int(order.id),
        "excluded_keys": [e["key"] for e in plan.excluded],
        "before_current_files": before,
        "after_current_files": copy.deepcopy(sd["drawing_current_files"]),
    }


def apply(session: Any, user: Any, order_ids: Optional[Iterable[int]] = None,
          batch_id: Optional[str] = None) -> dict[str, Any]:
    """빈 장을 주문마다 한 거래로 뺀다. 잠근 뒤 다시 판정한다(미리 보기 뒤에 바뀐 주문 대비).

    Returns:
        되돌리기 문서 ``{batch_id, reason, applied_at, actor_user_id, orders: [...], skipped: [...], failed: [...]}``.
    """
    batch_id = batch_id or f"blank-{uuid.uuid4().hex[:12]}"
    at_iso = now_utc_naive().isoformat()
    doc: dict[str, Any] = {"batch_id": batch_id, "reason": EXCLUDE_REASON_BLANK_SHEET, "applied_at": at_iso,
                           "actor_user_id": int(user.id), "orders": [], "skipped": [], "failed": []}
    candidates = [s.order_id for s in preview(session, order_ids) if s.will_apply]
    session.rollback()   # 훑기 거래를 닫고 주문마다 새로 연다
    for oid in candidates:
        try:
            order = lock_order_row(session, oid)
            scan = scan_order(order) if order is not None else None
            if scan is None or not scan.will_apply:
                session.rollback()
                doc["skipped"].append({"order_id": oid, "why": (scan.skip if scan else "not_found") or "no_target"})
                continue
            captured: dict[str, Any] = {}

            def _write(locked: Any, keys: list[str] = scan.targets) -> None:
                captured.update(_exclude_blank(session, locked, keys, user, batch_id, at_iso))

            execute_single_order_write(session, order_id=oid, actor_user_id=int(user.id),
                                       policy_id=DRAWING_REMOVE_ONE_POLICY_ID,
                                       payload={"batch": batch_id, "keys": scan.targets}, write=_write)
            session.commit()
            doc["orders"].append(captured)
        except Exception as exc:  # noqa: BLE001 - 한 건이 막혀도 나머지는 이어 간다(그 건은 되감김)
            session.rollback()
            logger.warning("빈 도면 치우기 실패 order=%s", oid, exc_info=True)
            doc["failed"].append({"order_id": oid, "error": type(exc).__name__})
    return doc


def revert(session: Any, user: Any, doc: dict[str, Any]) -> dict[str, list[int]]:
    """``apply`` 가 남긴 문서로 되돌린다. 적용 직후와 지금 목록이 다르면 그 주문은 건너뛴다.

    Returns:
        ``{reverted, changed, failed}`` 주문 번호 목록.
    """
    batch_id = str(doc.get("batch_id") or "")
    out: dict[str, list[int]] = {"reverted": [], "changed": [], "failed": []}
    for entry in doc.get("orders") or []:
        oid = int(entry["order_id"])
        try:
            order = lock_order_row(session, oid)
            sd_now = _as_dict(order.structured_data) if order is not None else {}
            if order is None or (sd_now.get("drawing_current_files") or []) != entry["after_current_files"]:
                session.rollback()
                out["changed"].append(oid)
                continue
            keys = set(entry.get("excluded_keys") or [])

            def _write(locked: Any, entry: dict[str, Any] = entry, keys: set[str] = keys) -> None:
                sd = copy.deepcopy(_as_dict(locked.structured_data))
                sd["drawing_current_files"] = copy.deepcopy(entry["before_current_files"])
                excluded = [e for e in sd.get("drawing_excluded_files") or []
                            if not (isinstance(e, dict) and e.get(BATCH_FIELD) == batch_id and _file_key(e) in keys)]
                if excluded:
                    sd["drawing_excluded_files"] = excluded
                else:
                    sd.pop("drawing_excluded_files", None)
                sync_steps_in_drawing_write(session, locked, sd, actor_user_id=user.id, trigger=TRIGGER_BLANK_SHEET)
                locked.structured_data = sd
                flag_modified(locked, "structured_data")

            execute_single_order_write(session, order_id=oid, actor_user_id=int(user.id),
                                       policy_id=DRAWING_REMOVE_ONE_POLICY_ID,
                                       payload={"revert": batch_id, "keys": sorted(keys)}, write=_write)
            session.commit()
            out["reverted"].append(oid)
        except Exception:  # noqa: BLE001 - 한 건이 막혀도 나머지는 이어 간다
            session.rollback()
            logger.warning("빈 도면 되돌리기 실패 order=%s", oid, exc_info=True)
            out["failed"].append(oid)
    return out


CSV_FIELDS = ("order_id", "status", "sheet_id", "sheet_name", "key", "verdict", "note")

__all__ = [
    "BATCH_FIELD", "CSV_FIELDS", "EXCLUDE_REASON_BLANK_SHEET", "FINISHED_STATUSES", "OrderScan",
    "apply", "is_finished", "preview", "revert", "scan_order", "summarize",
]
