"""펜으로 적어 저장한 최종 도면이 다른 도면 전달에 덮여 사라지지 않게 지킨다(2026-12-28 운영 주문 6669).

도면팀이 펜으로 최종 저장한 바로 뒤 [도면 전달]을 눌렀는데, 전달 창에 예전 마법사 대기 도면이 저절로 골라져 있어서
펜으로 적은 그림이 조용히 빠졌다. 그래서 둘을 한다.

* 서버 — 전달 뒤 목록에서 펜 최종 도면이 빠지면 409 ``PEN_FINAL_LOST`` 로 한 번 되묻는다. 물어본 도면 열쇠(``pen:<key>``)가
  모두 ``ack_worked`` 에 있을 때만 지나간다(작업된 도면 확인과 같은 통로).
* 전달 창 — 펜으로 저장하기 **전에** 만든 대기 도면은 골라 두지 않는다(:func:`mark_older_than_pen`).
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from foms.services.orders.drawing_fix_transfer import ack_idents, refusal

PEN_FINAL_LOST = "PEN_FINAL_LOST"
#: 화면이 [그래도 보내기] 뒤 ``ack_worked`` 로 돌려보내는 열쇠의 머리말.
PEN_IDENT = "pen:"
_PEN_PICTURE_TAIL = "_final_pen.png"
#: 저장소가 파일 이름 앞에 붙이는 올린 시각(UTC ``YYYYMMDD_HHMMSS``) — 대기 도면과 펜 그림이 같은 꼴이라 글자로 견준다.
_STAMP_RE = re.compile(r"^\d{8}_\d{6}")


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _stamp(key: str) -> str:
    found = _STAMP_RE.match(key.rsplit("/", 1)[-1])
    return found.group(0) if found else ""


def is_pen_picture(entry: Any) -> bool:
    """펜 기록을 합쳐 저장한 최종 도면 줄인가."""
    return _key(entry).endswith(_PEN_PICTURE_TAIL)


def pen_lost_warnings(old_files: Iterable[Any], updated_files: Iterable[Any], new_files: Iterable[Any]) -> list[dict[str, Any]]:
    """이번 전달로 목록에서 빠지는 펜 최종 도면마다 ``{no, ident, text}``(옛 번호 순).

    펜으로 다시 고쳐 저장하는 전달(새 파일이 모두 펜 그림)은 전에 쓴 기록을 이어받으므로 묻지 않는다.
    """
    new_files = list(new_files)
    if new_files and all(is_pen_picture(f) for f in new_files):
        return []
    kept = {_key(f) for f in updated_files}
    return [
        {"no": no, "ident": PEN_IDENT + _key(entry),
         "text": f"{no}번 도면은 펜으로 적어 저장한 최종 도면입니다. 지금 보내면 펜으로 적은 내용이 빠집니다."}
        for no, entry in enumerate(old_files, 1)
        if is_pen_picture(entry) and _key(entry) not in kept
    ]


def unasked_pen_loss(old_files: Iterable[Any], updated_files: Iterable[Any], new_files: Iterable[Any],
                     acked: set[str]) -> list[dict[str, Any]]:
    """:func:`pen_lost_warnings` 가운데 아직 물어보지 않은 것. 하나라도 있으면 보내지 않고 되묻는다."""
    return [w for w in pen_lost_warnings(old_files, updated_files, new_files) if w["ident"] not in acked]


def pen_loss_refusal(old_files: Iterable[Any], updated_files: Iterable[Any], new_files: Iterable[Any], ack_worked: Any) -> Any:
    """아직 물어보지 않은 펜 최종 도면이 빠지면 409 답, 아니면 ``None``."""
    lost = unasked_pen_loss(old_files, updated_files, new_files, ack_idents(ack_worked))
    return refusal(409, PEN_FINAL_LOST, " ".join(w["text"] for w in lost), warnings=lost) if lost else None


def mark_older_than_pen(pending: list[dict[str, Any]], current_files: Optional[Iterable[Any]]) -> list[dict[str, Any]]:
    """대기 도면 가운데 같은 시트를 펜으로 최종 저장하기 전에 만든 것에 ``older_than_pen`` 을 단 새 목록.

    펜으로 저장한 뒤 마법사에서 다시 고친 대기 도면은 진짜 수정본이므로 달지 않는다.
    """
    pen_at = {str(f.get("sheet_id")): _stamp(_key(f)) for f in current_files or [] if is_pen_picture(f) and f.get("sheet_id")}
    out = []
    for item in pending:
        saved_at, pen_saved_at = _stamp(_key(item)), pen_at.get(str(item.get("sheet_id") or ""), "")
        out.append({**item, "older_than_pen": bool(saved_at and pen_saved_at and saved_at < pen_saved_at)})
    return out


__all__ = ["PEN_FINAL_LOST", "PEN_IDENT", "is_pen_picture", "mark_older_than_pen", "pen_loss_refusal", "pen_lost_warnings", "unasked_pen_loss"]
