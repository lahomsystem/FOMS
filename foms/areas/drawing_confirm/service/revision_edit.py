"""수정 요청 고치기의 규칙."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any, NamedTuple

from foms.areas.drawing_base.service.fix import idents_for_keys
from foms.areas.drawing_confirm.service.revision_files import (
    MAX_REVISION_FILES,
    normalize_revision_files,
    revision_reference_display_rows,
)
from foms.areas.drawing_confirm.service.revision_source import (
    INVALID_REVISION_SOURCE,
    RECEIVED_VIA_LABELS,
    REVISION_SOURCES,
    SOURCE_CUSTOMER,
    SOURCE_SALES,
)

#: 고치기 전 내용으로 ``edits`` 에 남기는 칸. 출처는 적혀 있을 때만 남긴다.
_EDITABLE_FIELDS = (
    "note", "files", "files_count", "target_drawing_keys", "target_drawing_numbers",
    "target_drawing_key", "target_drawing_number",
)
_SOURCE_FIELDS = ("source", "received_via")


class EditError(NamedTuple):
    """고치기를 거절하는 까닭."""

    code: str
    message: str
    status: int


class RevisionEditRequest(NamedTuple):
    """검사를 통과한 본문. ``None`` 인 칸은 보내지 않은 것이라 그대로 둔다.

    ``source_fields`` 에는 요청 출처(``source``)와 받은 경로(``received_via``) 가운데 보낸 것만 담는다.
    빈 값으로 보낸 것도 보내지 않은 것으로 본다.
    """
    note: str | None
    files: list[dict] | None
    source_fields: dict[str, str] | None
    target_keys: list[str] | None


#: 바뀐 것이 하나도 없는 고치기. 저장하지 않고 알림도 보내지 않는다.
NOTHING_TO_EDIT = "NOTHING_TO_EDIT"


def editable_revision_request(sd: Any) -> tuple[int | None, dict | None]:
    """고칠 수 있는 마지막 수정 요청의 (이력에서의 자리, 요청). 없으면 ``(None, None)``."""
    if not isinstance(sd, Mapping) or str(sd.get("drawing_status") or "").upper() != "RETURNED":
        return None, None
    history = sd.get("drawing_transfer_history")
    if not isinstance(history, list):
        return None, None
    for idx in range(len(history) - 1, -1, -1):
        entry = history[idx]
        if isinstance(entry, dict) and entry.get("action") == "REQUEST_REVISION":
            review = entry.get("review_check") if isinstance(entry.get("review_check"), Mapping) else {}
            return (None, None) if bool(review.get("checked")) else (idx, entry)
    return None, None


def is_requester(user: Any, entry: Any) -> bool:
    """이 사용자가 그 수정요청을 낸 사람인가."""
    if user is None or not isinstance(entry, Mapping):
        return False
    try:
        return int(entry.get("by_user_id")) == int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return False


def can_edit_revision_request(user: Any, entry: Any, *, is_admin: bool, sales_side: bool) -> bool:
    """요청한 사람, 그 주문의 영업 담당자, 관리자만 고칠 수 있다."""
    if entry is None or user is None:
        return False
    return bool(is_admin or sales_side or is_requester(user, entry))


def parse_revision_edit_body(order_id: int, data: Any) -> tuple[RevisionEditRequest | None, EditError | None]:
    """주문을 잠그기 전에 본문을 거른다. 참고 파일과 출처는 수정 요청을 낼 때와 같은 규칙으로 본다."""
    body = data if isinstance(data, Mapping) else {}
    note = body.get("note")
    if note is not None and not isinstance(note, str):
        return None, EditError("INVALID_REVISION_NOTE", "요청 내용이 올바르지 않습니다.", 400)
    if isinstance(note, str) and not note.strip():
        # 수정 요청 창에서 메모를 꼭 적어야 하듯, 고칠 때도 빈칸으로 만들 수 없다.
        return None, EditError("INVALID_REVISION_NOTE", "요청 내용을 적어 주세요.", 400)
    files = None
    raw_files = body.get("files")
    if raw_files is not None:
        files, rejects = normalize_revision_files(order_id, raw_files)
        if rejects:
            too_many = isinstance(raw_files, list) and len(raw_files) > MAX_REVISION_FILES
            return None, EditError(
                "INVALID_REVISION_FILE",
                (f"참고 파일은 {MAX_REVISION_FILES}개까지 올릴 수 있습니다." if too_many
                 else "참고 파일 경로가 올바르지 않습니다. 파일을 다시 올려 주세요."),
                400,
            )
    source_fields, source_err = _parse_source_fields(body)
    if source_err:
        return None, source_err
    raw_targets = body.get("target_file_keys")
    if raw_targets is None:
        raw_targets = body.get("target_drawing_keys")
    target_keys = None
    if raw_targets is not None:
        if not isinstance(raw_targets, list) or not all(isinstance(k, str) and k.strip() for k in raw_targets):
            return None, EditError("INVALID_REVISION_TARGET", "수정 대상 도면이 올바르지 않습니다.", 400)
        target_keys = list(dict.fromkeys(k.strip() for k in raw_targets))
    return RevisionEditRequest(note=note, files=files, source_fields=source_fields,
                               target_keys=target_keys), None


def _parse_source_fields(body: Mapping[str, Any]) -> tuple[dict[str, str] | None, EditError | None]:
    """요청 출처와 받은 경로를 따로 읽는다. 보낸 것만 담고, 목록에 없는 값이면 거절한다."""
    fields: dict[str, str] = {}
    for key, allowed in (("source", REVISION_SOURCES), ("received_via", tuple(RECEIVED_VIA_LABELS))):
        value = body.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        if not isinstance(value, str) or value.strip() not in allowed:
            return None, EditError(INVALID_REVISION_SOURCE, "요청 출처 값이 올바르지 않습니다.", 400)
        fields[key] = value.strip()
    return (fields or None), None


def _apply_source_fields(target: dict, fields: Mapping[str, str]) -> None:
    """보낸 칸만 바꾼다. 받은 경로는 고객 요청에만 뜻이 있어, 영업 의견이거나 출처가 없는 옛 요청이면 버린다."""
    source = fields.get("source") or target.get("source")
    if source == SOURCE_SALES:
        target["source"] = SOURCE_SALES
        target.pop("received_via", None)
    elif source == SOURCE_CUSTOMER:
        target["source"] = SOURCE_CUSTOMER
        if fields.get("received_via"):
            target["received_via"] = fields["received_via"]


def _file_keys(files: Any) -> list[str]:
    """참고 파일의 key 목록."""
    return [str((f or {}).get("key") or "") for f in (files or []) if isinstance(f, Mapping)]


def _changed(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """실제로 바뀐 칸이 하나라도 있나. 참고 파일은 key 목록으로 견준다."""
    if _file_keys(before.get("files")) != _file_keys(after.get("files")):
        return True
    if list(before.get("target_drawing_keys") or []) != list(after.get("target_drawing_keys") or []):
        return True
    return any(before.get(k) != after.get(k) for k in ("note", *_SOURCE_FIELDS))


def _resolve_targets(current_files: list, keys: list[str]) -> tuple[list[str], list[int]] | EditError:
    """고칠 도면의 (key 목록, 번호 목록)."""
    by_key = {}
    for idx, f in enumerate(current_files):
        key = ((f or {}).get("key") or "").strip() if isinstance(f, Mapping) else ""
        if key and key not in by_key:
            by_key[key] = idx + 1
    if not keys and len(current_files) > 1:
        return EditError("INVALID_REVISION_TARGET", "수정 요청할 도면 번호를 선택해주세요.", 400)
    if not keys and len(by_key) == 1:
        keys = list(by_key)  # 한 장뿐이면 고르지 않아도 그 도면이다
    numbers = []
    for key in keys:
        if key not in by_key:
            return EditError("INVALID_REVISION_TARGET", f"선택한 수정 대상 도면을 찾을 수 없습니다: {key}", 400)
        numbers.append(by_key[key])
    return keys, numbers


def _entry_to_edit(
    sd: dict, history: list, *, user: Any, is_admin: bool, sales_side: bool,
) -> tuple[int, dict] | EditError:
    """고칠 요청의 (이력에서의 자리, 요청). 고칠 수 없으면 그 까닭."""
    if not any(isinstance(entry, dict) and entry.get("action") == "REQUEST_REVISION" for entry in history):
        return EditError("REVISION_NOT_EDITABLE", "고칠 수정 요청을 찾을 수 없습니다.", 409)
    idx, entry = editable_revision_request({**sd, "drawing_transfer_history": history})
    if idx is None or entry is None:
        return EditError("REVISION_ALREADY_CHECKED",
                         "도면팀이 이미 반영을 확인한 요청이라 고칠 수 없어요. 수정요청을 취소하고 다시 요청하세요.",
                         409)
    if not can_edit_revision_request(user, entry, is_admin=is_admin, sales_side=sales_side):
        return EditError("FORBIDDEN", "요청을 고칠 권한이 없습니다. (요청자·주문 담당자·관리자만 가능)", 403)
    return idx, entry


def _change_targets(sd: dict, target: dict, wanted: list[str]) -> EditError | None:
    """요청이 가리키는 도면을 바꾼다. 그런 도면이 없으면 거절하는 까닭을 돌려준다."""
    resolved = _resolve_targets(list(sd.get("drawing_current_files") or []), wanted)
    if isinstance(resolved, EditError):
        return resolved
    keys, numbers = resolved
    target["target_drawing_keys"] = keys or None
    target["target_drawing_numbers"] = numbers or None
    target["target_drawing_key"] = keys[0] if len(keys) == 1 else None
    target["target_drawing_number"] = numbers[0] if len(numbers) == 1 else None
    if "target_idents" in target:  # 이 칸이 없는 옛 요청에는 새로 만들지 않는다. 읽을 때 key 로 찾는다.
        target["target_idents"] = idents_for_keys(sd, keys) or None
    return None


def _change_contents(target: dict, req: RevisionEditRequest) -> None:
    """메모 · 참고 파일 · 출처 가운데 보낸 칸만 바꾼다."""
    if req.note is not None:
        target["note"] = req.note
    if req.files is not None:
        target["files"] = req.files
        target["files_count"] = len(req.files)
    if req.source_fields:
        _apply_source_fields(target, req.source_fields)


def _before_edit(entry: dict, user: Any, now_str: str) -> dict[str, Any]:
    """고치기 전 내용. 누가 언제 바꿨는지도 함께 남긴다."""
    snapshot = {k: copy.deepcopy(entry.get(k)) for k in _EDITABLE_FIELDS}
    snapshot.update({k: entry[k] for k in _SOURCE_FIELDS if k in entry})
    snapshot.update(replaced_at=now_str, replaced_by_user_id=getattr(user, "id", None),
                    replaced_by=getattr(user, "name", "") or "")
    return snapshot


def apply_revision_edit(
    sd: dict, req: RevisionEditRequest, *, user: Any, is_admin: bool, sales_side: bool, now_str: str,
) -> tuple[dict | None, EditError | None]:
    """주문 문서의 마지막 수정 요청을 고치고, 고친 요청을 돌려준다.

    ``sd`` 를 바로 고치므로, 잠근 주문의 문서를 베껴서 넘기고 저장은 부른 쪽이 한다.
    """
    if str(sd.get("drawing_status") or "").upper() != "RETURNED":
        return None, EditError("REVISION_NOT_EDITABLE", "도면팀이 수정 중인 요청만 고칠 수 있습니다.", 409)
    history = list(sd.get("drawing_transfer_history") or [])
    found = _entry_to_edit(sd, history, user=user, is_admin=is_admin, sales_side=sales_side)
    if isinstance(found, EditError):
        return None, found
    idx, entry = found
    target = copy.deepcopy(entry)
    if req.target_keys is not None and (wrong := _change_targets(sd, target, req.target_keys)):
        return None, wrong
    _change_contents(target, req)
    if not _changed(entry, target):
        return None, EditError(NOTHING_TO_EDIT, "바뀐 내용이 없어요.", 400)
    target["edits"] = [*list(entry.get("edits") or []), _before_edit(entry, user, now_str)]
    target["edited_at"] = now_str
    target["edited_by_user_id"] = getattr(user, "id", None)
    target["edited_by"] = getattr(user, "name", "") or ""
    history[idx] = target
    sd["drawing_transfer_history"] = history
    return target, None


def edit_revision_prefill(order_id: int, entry: Any) -> dict[str, Any]:
    """요청 고치기 창에 미리 채울 값. 고칠 요청이 없으면 빈 값."""
    if not isinstance(entry, Mapping):
        return {}
    files, hidden = revision_reference_display_rows(order_id, entry.get("files"))
    return {
        "request_at": str(entry.get("at") or entry.get("transferred_at") or "").strip(),
        "by_user_id": entry.get("by_user_id") or "",
        "note": str(entry.get("note") or ""),
        "source": str(entry.get("source") or ""),
        "received_via": str(entry.get("received_via") or ""),
        "target_drawing_keys": list(entry.get("target_drawing_keys") or []),
        "files": [{"key": f["key"], "filename": f["filename"], "view_url": f["view_url"],
                   "is_image": f["is_image"]} for f in files],
        "files_hidden_count": hidden,
        "edited": bool(entry.get("edited_at")),
    }


__all__ = [
    "NOTHING_TO_EDIT",
    "EditError",
    "RevisionEditRequest",
    "apply_revision_edit",
    "can_edit_revision_request",
    "edit_revision_prefill",
    "editable_revision_request",
    "is_requester",
    "parse_revision_edit_body",
]
