"""쓰다 만 주문을 실측방으로 보낸다."""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.channel_push.service.measure_message import build_measure_push_text
from foms.areas.channel_push.service.policy import (
    ChannelGroupRetiredError,
    ChannelGroupUnconfiguredError,
    MAX_MANUAL_ATTACHMENTS,
    _manual_push_body_lines,
    _paragraph_blocks,
    get_routing_group_id,
)
from foms.core.channeltalk import build_channel_bot_name, is_configured, send_group_message
from foms.core.files import get_storage

logger = logging.getLogger("foms.services.channel_draft_push")
__all__ = ["collect_draft_measure_files", "push_measure_room_for_draft"]

#: 실측방을 가리키는 이름. 주문 화면의 보내기(``_PUSH_KIND_CONFIG``)와 같은 이름이다.
PUSH_KIND_MEASURE_ROOM = "measure_room"

#: 확장자마다 채널톡에 알려 줄 파일 종류. 주문 화면의 보내기도 이 표를 쓴다. 파일 보관함의 표는 모르는 확장자를
#: ``application/octet-stream`` 으로 답해서, 사진과 동영상만 보내는 여기에는 맞지 않는다.
_MIME_MAP = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "gif": "image/gif", "webp": "image/webp",
    "mp4": "video/mp4", "mov": "video/quicktime", "avi": "video/avi",
    "mkv": "video/x-matroska", "webm": "video/webm",
    "pdf": "application/pdf",  # 도면팀이 올린 AS 도면
}

#: 파일 주소가 살아 있는 시간(초). 주문 화면의 보내기와 같다.
_SIGNED_URL_TTL_SECONDS = 3600


def _infer_mime(filename: str, file_type: str) -> str:
    """파일 이름의 확장자로 채널톡에 알려 줄 파일 종류를 정한다.

    Args:
        filename: 확장자까지 적힌 파일 이름.
        file_type: ``image`` 또는 ``video``.

    Returns:
        ``image/jpeg`` 같은 글. 모르는 확장자면 동영상은 ``video/mp4``, 나머지는 ``image/jpeg``.
    """
    if filename and "." in filename:
        ext = filename.rsplit(".", 1)[-1].lower()
        if ext in _MIME_MAP:
            return _MIME_MAP[ext]
    return "video/mp4" if file_type == "video" else "image/jpeg"


def _draft_items(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    """쓰다 만 주문에서 품목 목록을 꺼낸다.

    저장된 값(``{schema_version, step, data}``)을 통째로 넘기는 곳도 있고 그 안의 ``data`` 만
    넘기는 곳도 있어서 둘 다 받는다.

    Args:
        payload: 쓰다 만 주문의 저장된 값, 또는 그 안의 ``data``.

    Returns:
        dict 인 품목만 남긴 목록. 모양이 다르면 빈 목록.
    """
    if not isinstance(payload, dict):
        return []
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    items = data.get("items")
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def collect_draft_measure_files(payload: dict[str, Any] | None) -> list[dict[str, str]]:
    """쓰다 만 주문에 올려 둔 사진과 동영상을 채널톡이 받아 갈 수 있는 주소로 바꾼다.

    이름과 자리가 적혀 있고, 보관함에 파일이 정말 있고, 사진이나 동영상인 것만 고른다.
    주문을 등록할 때 첨부로 옮기는 ``promote_draft_attachments`` 와 고르는 기준이 같아야 한다.
    다르면 방에는 갔는데 등록한 주문에는 없는 파일이 생긴다.

    Args:
        payload: 쓰다 만 주문의 저장된 값, 또는 그 안의 ``data``.

    Returns:
        ``[{'filename', 'url', 'type'}]``. 품목 차례 그대로이고 ``MAX_MANUAL_ATTACHMENTS`` 개까지다.
    """
    storage = get_storage()
    files: list[dict[str, str]] = []
    for item in _draft_items(payload):
        attachments = item.get("attachments")
        if not isinstance(attachments, list):
            continue
        for raw in attachments:
            if not isinstance(raw, dict):
                continue
            tmp_key = str(raw.get("tmp_key") or "").strip()
            filename = str(raw.get("filename") or "").strip()
            if not tmp_key or not filename:
                continue
            if not storage.object_exists(tmp_key):
                continue
            file_type = storage.get_file_type(filename)
            if file_type not in ("image", "video"):
                continue
            url = storage.get_download_url(tmp_key, expires_in=_SIGNED_URL_TTL_SECONDS)
            if not url:
                logger.warning("초안 첨부 서명 URL 발급 실패 (tmp_key=%s)", tmp_key)
                continue
            files.append({"filename": filename, "url": url, "type": file_type})
            if len(files) >= MAX_MANUAL_ATTACHMENTS:
                return files
    return files


def _resolve_group_id() -> tuple[str | None, str | None]:
    """실측방 번호를 찾는다. 주문 화면의 보내기와 같은 방을 고른다.

    Returns:
        ``(방 번호, 까닭)``. 찾았으면 까닭이 None 이다. 닫은 방이면 ``group_retired``,
        방 번호를 정해 두지 않았으면 ``group_missing``.
    """
    try:
        group_id = get_routing_group_id("manual", {"push_kind": PUSH_KIND_MEASURE_ROOM})
    except ChannelGroupUnconfiguredError as exc:
        logger.warning("초안 실측 PUSH 안 보냄: 방 번호 미설정 (env=%s)", exc.env_name)
        return None, "group_missing"
    except ChannelGroupRetiredError as exc:
        logger.info("초안 실측 PUSH 차단: retired group (group_id=%s)", exc.group_id)
        return None, "group_retired"
    if not group_id:
        return None, "group_missing"
    return str(group_id), None


def _draft_dto_files(files: list[dict[str, str]] | None) -> list[dict[str, str]]:
    """파일 목록을 채널톡이 받는 모양으로 바꾼다. ``MAX_MANUAL_ATTACHMENTS`` 개까지만 남긴다.

    Args:
        files: :func:`collect_draft_measure_files` 가 준 목록.

    Returns:
        ``[{'fileName', 'url', 'mime'}]``.
    """
    dto: list[dict[str, str]] = []
    for entry in files or []:
        if not isinstance(entry, dict) or not entry.get("url"):
            continue
        filename = str(entry.get("filename") or "file")
        dto.append({
            "fileName": filename,
            "url": str(entry["url"]),
            "mime": _infer_mime(filename, str(entry.get("type") or "image")),
        })
    return dto[:MAX_MANUAL_ATTACHMENTS]


def _not_sent(error: str, group_id: str | None = None) -> dict[str, Any]:
    """보내지 못했을 때의 답."""
    return {"sent": False, "error": error, "files_count": 0, "message_id": None, "group_id": group_id}


def _send(
    group_id: str, lines: list[str], dto_files: list[dict[str, str]], user_id: int | None, user_name: str | None,
) -> tuple[dict[str, Any], str | None]:
    """채널톡으로 보낸다.

    Returns:
        ``(채널톡의 답, 까닭)``. 보냈으면 까닭이 None 이다. 오류가 났으면 ``send_failed``,
        오류 없이 보내지 않았다고 답했으면 ``not_sent``.
    """
    try:
        result = send_group_message(
            group_id=group_id,
            plain_text="\n".join(lines),
            blocks=_paragraph_blocks(lines),
            files=dto_files,
            bot_name=build_channel_bot_name(user_name),
            raise_on_error=True,
        )
    except Exception as exc:  # noqa: BLE001 — 무엇 때문에 실패했든 예외를 내지 않고 까닭으로 바꿔 돌려준다
        logger.error("초안 실측 PUSH 실패 (user_id=%s, group_id=%s): %s", user_id, group_id, exc, exc_info=True)
        return {}, "send_failed"
    if not (isinstance(result, dict) and result.get("success")):
        # 채널톡이 예외 없이 '안 보냈다'고 답할 때가 있다. 보낸 것으로 치면 보낸 적 없는 기록이 남는다.
        logger.error("초안 실측 PUSH 미전송 (group_id=%s, result=%s)", group_id, result)
        return {}, "not_sent"
    return result, None


def push_measure_room_for_draft(
    *,
    sd: dict,
    files: list[dict[str, str]],
    user_id: int | None,
    user_name: str | None = None,
    change_note: str | None = None,
    load_date: str = "",
) -> dict[str, Any]:
    """쓰다 만 주문의 글과 파일을 실측방으로 보낸다.

    Args:
        sd: 쓰다 만 주문을 주문 문서 모양으로 바꾼 것. 글은 이것으로 짓는다.
        files: :func:`collect_draft_measure_files` 가 준 목록.
        user_id: 보낸 직원의 번호. 로그에만 적는다.
        user_name: 보낸 직원의 이름. 채널톡에 ``FOMS{이름}`` 으로 보인다.
        change_note: 다시 보낼 때 무엇이 바뀌었는지 적은 글. 있으면 맨 위에 ``[수정]`` 과 함께 붙는다.
        load_date: 협력사 지방 주문의 상차일(``YYYY-MM-DD``). 비면 ``상차일`` 줄을 뺀다.

    Returns:
        ``{'sent', 'error', 'files_count', 'message_id', 'group_id'}``. 실패해도 예외를 내지 않고 ``error`` 에
        ``not_configured`` · ``group_retired`` · ``group_missing`` · ``send_failed`` · ``not_sent`` 가운데 하나를 적는다.
    """
    if not is_configured():
        return _not_sent("not_configured")

    group_id, group_error = _resolve_group_id()
    if group_error is not None:
        return _not_sent(group_error)

    text = build_measure_push_text(sd, load_date=load_date)
    lines = _manual_push_body_lines(text, (change_note or "").strip() or None)
    dto_files = _draft_dto_files(files)

    result, send_error = _send(group_id, lines, dto_files, user_id, user_name)
    if send_error is not None:
        return _not_sent(send_error, group_id)

    message_id = result.get("message_id")
    logger.info(
        "초안 실측 PUSH 성공 (user_id=%s, group_id=%s, files=%s, message_id=%s)",
        user_id, group_id, len(dto_files), message_id,
    )
    return {"sent": True, "error": None, "files_count": len(dto_files), "message_id": message_id, "group_id": group_id}
