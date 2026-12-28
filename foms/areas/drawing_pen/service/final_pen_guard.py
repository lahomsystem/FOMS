"""펜으로 적어 저장한 최종 도면이 다른 전달에 덮여 말없이 사라지지 않게 지킨다."""

from __future__ import annotations

import re
from typing import Any, Iterable

PEN_FINAL_LOST = "PEN_FINAL_LOST"
PEN_IDENT = "pen:"
_PEN_PICTURE_TAIL = "_final_pen.png"
# 저장소가 파일 이름 앞에 붙이는 올린 시각(UTC). 대기 도면과 펜 그림이 같은 꼴이라 글자로 견준다.
_STAMP_RE = re.compile(r"^\d{8}_\d{6}")


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _stamp(key: str) -> str:
    found = _STAMP_RE.match(key.rsplit("/", 1)[-1])
    return found.group(0) if found else ""


def is_pen_picture(entry: Any) -> bool:
    """펜 기록을 합쳐 저장한 최종 도면 줄인지."""
    return _key(entry).endswith(_PEN_PICTURE_TAIL)


def pen_lost_warnings(
    old_files: Iterable[Any], updated_files: Iterable[Any], new_files: list[Any],
) -> list[dict[str, Any]]:
    """이번 전달로 목록에서 빠지는 펜 최종 도면마다 ``{no, ident, text}``. 번호는 보내기 전 번호다.

    펜으로 다시 고쳐 저장하는 전달은 전에 쓴 기록을 이어받으므로 묻지 않는다.
    """
    if new_files and all(is_pen_picture(f) for f in new_files):
        return []
    kept = {_key(f) for f in updated_files}
    return [
        {"no": no, "ident": PEN_IDENT + _key(entry),
         "text": f"{no}번 도면은 펜으로 적어 저장한 최종 도면입니다. 지금 보내면 펜으로 적은 내용이 빠집니다."}
        for no, entry in enumerate(old_files, 1)
        if is_pen_picture(entry) and _key(entry) not in kept
    ]


def unasked_pen_loss(
    old_files: Iterable[Any], updated_files: Iterable[Any], new_files: list[Any], acked: set[str],
) -> list[dict[str, Any]]:
    """사라지는 펜 도면 가운데 아직 물어보지 않은 것. 하나라도 있으면 보내지 않고 되묻는다."""
    return [w for w in pen_lost_warnings(old_files, updated_files, new_files) if w["ident"] not in acked]


def mark_older_than_pen(pending: list[dict[str, Any]], current_files: Iterable[Any]) -> list[dict[str, Any]]:
    """대기 도면 가운데 같은 시트를 펜으로 최종 저장하기 전에 만든 것에 ``older_than_pen`` 을 단 새 목록.

    펜으로 저장한 뒤 마법사에서 다시 고친 대기 도면은 진짜 수정본이므로 달지 않는다.
    """
    pen_at = {
        str(f.get("sheet_id")): _stamp(_key(f)) for f in current_files if is_pen_picture(f) and f.get("sheet_id")
    }

    def is_older(item: dict[str, Any]) -> bool:
        saved_at, pen_saved_at = _stamp(_key(item)), pen_at.get(str(item.get("sheet_id") or ""), "")
        return bool(saved_at and pen_saved_at and saved_at < pen_saved_at)

    return [{**item, "older_than_pen": is_older(item)} for item in pending]
