"""손님 그림 받기."""

from __future__ import annotations

from typing import Any, Callable, Optional, Sequence
from urllib.parse import quote

import requests

from foms.areas.assistant.schemas.image.files import FileRef
from foms.areas.assistant.service.channel_read import ChannelReadError
from foms.areas.assistant.service.image.prep import MAX_BYTES
from foms.areas.assistant.service.read_budget import BUCKET_MESSAGE

__all__ = ["FILE_PATH", "FetchError", "fetch_bytes", "pending_files"]
FILE_PATH = "/open/user-chats/{chat}/messages/file"
_URL_KEYS = ("result", "url")
_CHUNK = 256 * 1024


class FetchError(RuntimeError):
    """파일을 못 받았다(까닭 코드만 — 주소 · key 없음). ``too_big`` 이면 바이트 상한을 넘었다."""


def pending_files(lines: Sequence[Any], *, limit: int) -> list[FileRef]:
    """마지막 공개 직원 글 뒤 손님 글의 파일(새 글부터 · 글 안 차례대로) — 차례당 ``limit`` 개까지."""
    after = max((i for i, line in enumerate(lines) if line.meta.is_answer), default=-1)
    refs: list[FileRef] = []
    for line in reversed(list(lines[after + 1:])):
        if line.meta.is_customer_signal:
            refs.extend(getattr(line, "files", ()))
    return refs[:max(0, limit)]


def _signed_url(reader: Any, brand: str, chat_id: str, key: str) -> str:
    """서명 주소 한 번(같은 공유 양동이 · 429 · 기다림 상한). 응답 꼴이 다르면 :class:`FetchError`."""
    path = FILE_PATH.format(chat=quote(chat_id, safe=""))
    try:
        data = reader._get(brand, path, {"key": key}, BUCKET_MESSAGE)  # noqa: SLF001 — 같은 패키지 읽기 도우미
    except ChannelReadError as exc:
        raise FetchError(f"signed_url_{exc.status or 'error'}") from None
    url = next((data.get(name) for name in _URL_KEYS if isinstance(data.get(name), str)), "")
    if not url.startswith("https://"):
        raise FetchError("signed_url_shape")
    return url


def fetch_bytes(reader: Any, brand: str, chat_id: str, ref: FileRef, *, timeout: float,
                transport: Optional[Callable[..., Any]] = None, max_bytes: int = MAX_BYTES) -> bytes:
    """파일 하나의 바이트(메모리). ``max_bytes`` 를 넘으면 ``FetchError('too_big')`` — 나머지는 받지 않는다.

    Raises:
        FetchError: 서명 주소 · 내려받기 실패(까닭 코드만).
    """
    url = _signed_url(reader, brand, chat_id, ref.key)
    get = transport or requests.get
    try:
        response = get(url, stream=True, timeout=timeout)
    except requests.RequestException as exc:
        raise FetchError(f"download_{type(exc).__name__}") from None
    try:
        status = int(getattr(response, "status_code", 0) or 0)
        if not 200 <= status < 300:
            raise FetchError(f"download_http_{status}")
        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_content(chunk_size=_CHUNK):
            size += len(chunk)
            if size > max_bytes:
                raise FetchError("too_big")
            chunks.append(chunk)
        return b"".join(chunks)
    except requests.RequestException as exc:
        raise FetchError(f"download_{type(exc).__name__}") from None
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            close()
