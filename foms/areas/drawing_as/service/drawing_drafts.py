"""AS 도면 임시본의 규칙."""

from __future__ import annotations

from typing import Any, Mapping, Optional

DRAFTS_KEY = "drafts"


def round_drafts(rnd: Optional[Mapping[str, Any]]) -> list[dict]:
    """이 차수에 올려 두고 아직 보내지 않은 파일(올린 순서). ``id`` 와 ``key`` 가 있는 것만."""
    items = rnd.get(DRAFTS_KEY) if isinstance(rnd, Mapping) else None
    return [d for d in (items if isinstance(items, list) else [])
            if isinstance(d, dict) and d.get("id") and str(d.get("key") or "").strip()]


def draft_send_items(rnd: Mapping[str, Any], now_iso: str) -> list[dict]:
    """``drafts`` 를 보낼 항목(``files`` 모양)으로 바꾼다."""
    return [{"key": str(d["key"]).strip(), "filename": d.get("filename") or d.get("name") or "",
             "name": d.get("name") or d.get("filename") or "", "upload_id": d["id"], "at": now_iso}
            for d in round_drafts(rnd)]


def merge_uploads(files: list[dict], uploads: list[dict]) -> list[str]:
    """올린 파일을 보낸 목록에 합친다(``files`` 를 고친다). 이름이 같은 **전에 보낸** 올린 파일만 바꾼다.

    ERP 에서 그린 도면(``sheet_id`` 있음)은 이름이 같아도 그대로 둔다. 함께 보내는 두 파일의 이름이 같으면
    (휴대폰 사진 ``image.jpg``) 서로 바꾸지 않고 둘 다 남긴다.

    Returns:
        바뀐 옛 파일의 ``upload_id`` 목록.
    """
    slots = [i for i, old in enumerate(files) if not old.get("sheet_id")]
    replaced: list[str] = []
    for item in uploads:
        slot = next((i for i in slots if files[i].get("name") == item["name"]), None)
        if slot is None:
            files.append(item)
            continue
        slots.remove(slot)
        replaced.append(str(files[slot].get("upload_id") or ""))
        files[slot] = item
    return replaced


__all__ = ["DRAFTS_KEY", "draft_send_items", "merge_uploads", "round_drafts"]
