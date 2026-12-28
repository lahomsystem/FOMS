"""AS 도면 차수에 올린 파일 — 검사 · 올리기 · 빼기(순수 계산, ``commit`` 없음).

설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md`` §3. 다른 프로그램으로 그린 도면을 AS 도면으로 보내는 길이다.

- 올린 파일은 차수의 ``drafts`` 에 두고, [AS 도면 보내기]를 눌러야 ``files`` 로 옮긴다. 그 전에는 다른 화면에 내보내지 않는다.
- 항목 모양과 보내기 때 옮기는 계산은 :mod:`foms.services.orders.as_drawing_drafts` 에 있다.

호출자가 잠근 행의 ``structured_data`` 사본을 넘기고, 쓰기 · ``flag_modified`` · commit 은 호출자가 한다.
"""
from __future__ import annotations

import os
import re
import uuid
from typing import Any, Mapping, Optional

from foms.services.orders.as_drawing import (
    AS_DRAWING_KEY,
    STATUS_IN_PROGRESS,
    STATUS_RETURNED,
    STATUS_TRANSFERRED,
    STATUS_WAITING,
    ASDrawingError,
    _history_append,
    _sync_flat_status,
    current_round,
    rounds,
)
from foms.services.orders.as_drawing_drafts import DRAFTS_KEY, round_drafts

#: 파일을 올릴 수 있는 차수 상태(열린 차수 전부).
UPLOAD_STATUSES = (STATUS_WAITING, STATUS_IN_PROGRESS, STATUS_RETURNED, STATUS_TRANSFERRED)
#: 기존 도면 올리기와 같은 크기(``request_limits`` legacy 50 MiB) · 한 번에 올리는 수.
MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_FILES_PER_UPLOAD = 20

_IMAGE_EXTS = frozenset({"png", "jpg", "jpeg", "gif", "webp"})
_MAX_NAME = 120


def file_kind(head: bytes) -> Optional[str]:
    """파일 앞부분 바이트로 본 실제 종류(``png`` · ``jpg`` · ``gif`` · ``webp`` · ``pdf``). 그 밖이면 None."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"%PDF-"):
        return "pdf"
    return None


def display_name(filename: Any) -> str:
    """화면 · 이력에 쓰는 파일 이름 — 폴더와 제어 문자를 떼고, 길면 확장자를 살려 줄인다."""
    name = re.sub(r"[\x00-\x1f\x7f]", "", str(filename or "").replace("\\", "/").rsplit("/", 1)[-1]).strip()
    if len(name) <= _MAX_NAME:
        return name
    stem, ext = os.path.splitext(name)
    return stem[: _MAX_NAME - len(ext[:10])] + ext[:10]


def check_file(filename: Any, head: bytes, size: int) -> str:
    """올려도 되는 파일이면 실제 종류를 돌려준다. 확장자와 내용을 함께 본다.

    그림끼리 확장자가 다른 것(PNG 를 ``.jpg`` 로 저장)은 흔한 일이라 받고, 저장할 때 실제 종류를 쓴다.

    Raises:
        ASDrawingError: 이름 없음 · 빈 파일 · 크기 초과 · 그림이나 PDF 가 아님.
    """
    name = display_name(filename)
    if not name:
        raise ASDrawingError("NO_FILE", "올릴 파일을 골라 주세요.", 400)
    if size <= 0:
        raise ASDrawingError("EMPTY_FILE", f"‘{name}’ 파일은 내용이 비어 있습니다.", 400)
    if size > MAX_FILE_BYTES:
        raise ASDrawingError("FILE_TOO_LARGE",
                             f"‘{name}’ 파일은 너무 큽니다. {MAX_FILE_BYTES // (1024 * 1024)}MB까지 올릴 수 있습니다.", 413)
    ext = os.path.splitext(name)[1].lstrip(".").lower()
    kind = file_kind(head)
    if kind is not None and (ext == "pdf" if kind == "pdf" else ext in _IMAGE_EXTS):
        return kind
    raise ASDrawingError("BAD_FILE_TYPE", f"‘{name}’ 파일은 올릴 수 없습니다. 그림과 PDF만 올려 주세요.", 400)


def require_uploadable(sd: Mapping[str, Any]) -> dict:
    """파일을 올릴 수 있는 열린 차수. 없으면 ``NO_OPEN_ROUND``(409)."""
    cur = current_round(sd)
    if cur is None or cur.get("status") not in UPLOAD_STATUSES:
        raise ASDrawingError("NO_OPEN_ROUND", "열린 AS 도면이 없습니다. [AS 도면 시작]을 먼저 눌러 주세요.")
    return cur


def add_drafts(sd: dict, files: list[dict], *, actor_id: Optional[int], actor_name: str, now_iso: str) -> dict:
    """저장소에 올린 파일을 열린 차수의 ``drafts`` 에 더한다. 접수(WAITING) 차수는 작업 중이 된다.

    Args:
        sd: 잠근 행의 structured_data 사본(이 함수가 고친다).
        files: ``{key, filename}`` 목록(검사 통과 · 저장소에 올린 것).
        actor_id / actor_name: 올린 사람.
        now_iso: UTC naive ISO 시각.

    Returns:
        ``{"round": 차수, "added": 더한 항목}``.
    """
    cur = require_uploadable(sd)
    added = []
    for item in files:
        name = display_name(item["filename"])
        added.append({"id": "asf_" + uuid.uuid4().hex[:12], "key": item["key"], "filename": name, "name": name,
                      "at": now_iso, "by": actor_id, "by_name": actor_name})
    cur[DRAFTS_KEY] = round_drafts(cur) + added
    if cur.get("status") == STATUS_WAITING:
        cur["status"] = STATUS_IN_PROGRESS
        _history_append(cur, {"action": "START", "at": now_iso, "by": actor_id, "by_name": actor_name,
                              "note": "도면 파일을 올렸어요"})
        _sync_flat_status(sd)
    return {"round": cur, "added": added}


def remove_draft(sd: dict, file_id: str) -> dict:
    """아직 보내지 않은 파일 하나를 뺀다. 이미 보냈거나 없는 파일이면 ``DRAFT_NOT_FOUND``(404).

    Returns:
        ``{"round": 차수, "removed": 뺀 항목}``. 저장소 파일은 호출자가 commit 뒤에 치운다.
    """
    cur = require_uploadable(sd)
    items = round_drafts(cur)
    found = next((d for d in items if d["id"] == file_id), None)
    if found is None:
        raise ASDrawingError("DRAFT_NOT_FOUND", "이미 보냈거나 뺀 파일입니다. 화면을 새로 고쳐 주세요.", 404)
    cur[DRAFTS_KEY] = [d for d in items if d["id"] != file_id]
    return {"round": cur, "removed": found}


def without_drafts(sd: Any) -> Any:
    """보내기 전 파일(``drafts``)을 뺀 structured_data — 주문 화면에 통째로 싣는 응답용(원본은 그대로)."""
    if not isinstance(sd, dict) or not any(DRAFTS_KEY in r for r in rounds(sd)):
        return sd
    block = dict(sd[AS_DRAWING_KEY])
    block["rounds"] = [{k: v for k, v in r.items() if k != DRAFTS_KEY} if isinstance(r, dict) else r
                       for r in block["rounds"]]
    return {**sd, AS_DRAWING_KEY: block}


__all__ = [
    "MAX_FILES_PER_UPLOAD", "MAX_FILE_BYTES", "UPLOAD_STATUSES", "add_drafts", "check_file", "display_name",
    "file_kind", "remove_draft", "require_uploadable", "without_drafts",
]
