"""확정 도면 문의 규칙."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.drawing_base.service.confirm_cleanup import resolve_final_drawing_files
from foms.areas.drawing_base.service.confirm_drawing_gate import (
    GateBlock,
    confirm_exit_block,
    effective_drawing_status,
    is_confirm_stage,
)
from foms.services.auth.partner_scope import awaiting_partner_approval
from foms.services.orders.state_axes import read_main_stage

__all__ = [
    "FINAL_DRAWING_PENDING",
    "FINAL_UPLOAD_FLAG",
    "final_drawing_block",
    "final_drawing_progress",
    "final_upload_keys",
    "handover_block",
    "is_final_upload",
    "is_final_upload_entry",
    "keep_current_files",
]

#: 게이트 오류 코드(``admin_override`` GATE_CODES · 화면 RETRYABLE_CODES 와 같은 글자).
FINAL_DRAWING_PENDING = "FINAL_DRAWING_PENDING"

#: 전달 이력 ``TRANSFER`` 줄에 남기는 최종 도면 올림 표시(파일 항목이 아니라 이력 줄에 단다).
FINAL_UPLOAD_FLAG = "final_upload"
_MESSAGE_SOME = "최종 도면을 아직 다 올리지 않았어요. 남은 {n}장을 올린 뒤에 넘겨 주세요."
_MESSAGE_NONE = "최종 도면을 아직 올리지 않았어요. 최종 도면을 올린 뒤에 넘겨 주세요."
_MESSAGE_PARTNER = "협력사가 아직 '이대로 만들어 주세요'를 누르지 않았어요. 협력사가 누른 뒤에 넘겨 주세요."
_KEEP_NOT_FINAL = "고객컨펌이 끝난 주문에서만 지금 도면을 그대로 최종으로 올릴 수 있어요."
_KEEP_NOTHING = "올릴 도면이 없어요. 도면을 먼저 보내 주세요."
_KEEP_ALREADY = "지금 도면은 이미 모두 최종으로 올라가 있어요."


def is_final_upload(order: Any, sd: Any, *, drawing_status: str, hotfix: bool) -> bool:
    """이번 전달이 최종 도면 올림인가 — 고객컨펌 단계이고 확정(CONFIRMED)한 뒤. 협력사 주문은 협력사가 제작을 요청한 뒤.

    Args:
        order: 잠가 읽은 주문 행(단계 · 협력사 판정).
        sd: 전달이 쓰는 ``structured_data`` 사본.
        drawing_status: 지금 도면 상태(``effective_drawing_status``).
        hotfix: 생산 · 시공 단계 바로 반영인지(그러면 최종 도면 올림이 아니다).
    """
    if hotfix or str(drawing_status or "").upper() != "CONFIRMED":
        return False
    if not is_confirm_stage(read_main_stage(order)):
        return False
    return not awaiting_partner_approval(order, sd)


def is_final_upload_entry(entry: Any) -> bool:
    """전달 이력 한 줄이 최종 도면 올림 ``TRANSFER`` 인가(바로 반영 줄은 아니다)."""
    return (
        isinstance(entry, dict)
        and entry.get("action") == "TRANSFER"
        and bool(entry.get(FINAL_UPLOAD_FLAG))
        and not entry.get("hotfix")
    )


def final_upload_keys(sd: Any) -> set[str]:
    """최종 도면 올림 줄들이 들여온 파일 key 합집합."""
    history = sd.get("drawing_transfer_history") if isinstance(sd, dict) else None
    keys: set[str] = set()
    for entry in history if isinstance(history, list) else []:
        if not is_final_upload_entry(entry):
            continue
        for f in entry.get("files") or []:
            key = str(f.get("key") or "").strip() if isinstance(f, dict) else ""
            if key:
                keys.add(key)
    return keys


def final_drawing_progress(sd: Any) -> dict[str, Any]:
    """지금 도면 가운데 최종 도면 올림으로 들어온 장 수.

    Returns:
        ``{"total": 지금 도면 장 수, "uploaded": 그 가운데 최종 도면 올림 장 수, "missing": 남은 장 수, "ready": 넘겨도 되는가}``.
        지금 도면이 없거나 한 장이라도 최종 도면 올림이 아니면 ``ready`` 는 False.
    """
    current = [str(f.get("key") or "").strip() for f in resolve_final_drawing_files(sd)]
    final = final_upload_keys(sd)
    uploaded = sum(1 for key in current if key in final)
    total = len(current)
    return {"total": total, "uploaded": uploaded, "missing": total - uploaded, "ready": total > 0 and uploaded == total}


def keep_current_files(sd: Any, *, final_upload: bool) -> tuple[list[dict[str, str]], Optional[tuple[str, str]]]:
    """최종 도면 올리기 '기존 유지' — 새 파일 없이 지금 도면을 그대로 최종으로 올릴 파일 목록.

    Args:
        sd: 전달이 쓰는 ``structured_data`` 사본.
        final_upload: 이번 전달이 최종 도면 올림인가(:func:`is_final_upload`).

    Returns:
        ``(파일 목록, 거절)`` — 파일은 지금 도면 차례 그대로 ``{key, filename[, sheet_id][, sig]}``. 거절은 ``(code, 글)``
        (최종 도면 올림이 아님 · 지금 도면이 없음 · 이미 모두 최종으로 올라감).
    """
    if not final_upload:
        return [], ("KEEP_CURRENT_NOT_FINAL", _KEEP_NOT_FINAL)
    current = resolve_final_drawing_files(sd)
    if not current:
        return [], ("KEEP_CURRENT_EMPTY", _KEEP_NOTHING)
    if final_drawing_progress(sd)["ready"]:
        return [], ("KEEP_CURRENT_ALREADY", _KEEP_ALREADY)
    sigs = {str(f.get("key") or "").strip(): str(f.get("sig") or "").strip()
            for f in sd.get("drawing_current_files") or [] if isinstance(f, dict)}
    out = []
    for f in current:
        row = {k: f[k] for k in ("key", "filename", "sheet_id") if f.get(k)}
        out.append({**row, "sig": sigs[f["key"]]} if sigs.get(f["key"]) else row)
    return out, None


def final_drawing_block(order: Any = None, *, sd: Any = None, stage: Any = None) -> Optional[GateBlock]:
    """고객컨펌 → 생산 넘기기가 최종 도면 때문에 막히는가 — 막히면 :class:`GateBlock`, 아니면 None.

    고객컨펌 단계가 아니면 막지 않는다. 협력사 주문은 협력사가 제작을 요청하기 전에도 막는다.

    Args:
        order: 주문 행(단계 · 협력사 판정에 쓴다). 없으면 ``sd`` 만 본다.
        sd: ``structured_data``(없으면 ``order.structured_data``).
        stage: 부른 쪽이 이미 아는 단계(영문 · 한글). 없으면 주문에서 읽는다.
    """
    if sd is None:
        sd = getattr(order, "structured_data", None)
    if stage is None:
        if order is not None:
            stage = read_main_stage(order)
        else:
            workflow = sd.get("workflow") if isinstance(sd, dict) else None
            stage = workflow.get("stage") if isinstance(workflow, dict) else None
    if not is_confirm_stage(stage):
        return None
    if awaiting_partner_approval(order, sd):
        return GateBlock(FINAL_DRAWING_PENDING, _MESSAGE_PARTNER, effective_drawing_status(sd))
    progress = final_drawing_progress(sd)
    if progress["ready"]:
        return None
    reason = _MESSAGE_SOME.format(n=progress["missing"]) if progress["missing"] else _MESSAGE_NONE
    return GateBlock(FINAL_DRAWING_PENDING, reason, effective_drawing_status(sd))


def handover_block(order: Any) -> Optional[GateBlock]:
    """전이 엔진 방어선이 보는 두 겹 — 먼저 도면 확정(DRAWING_STATUS), 그다음 최종 도면 올림(FINAL_DRAWING_PENDING)."""
    sd = getattr(order, "structured_data", None)
    return confirm_exit_block(sd) or final_drawing_block(order, sd=sd)
