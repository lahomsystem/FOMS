"""저장소나 Redis 가 말을 듣지 않을 때도 그림을 다루는 새 코드가 옛 코드와 똑같이 답하는지 견준다."""
from __future__ import annotations

import io
import logging
from types import SimpleNamespace

import pytest
from PIL import Image
from redis.exceptions import ConnectionError as RedisConnectionError

from foms.areas.files.service import handoff as new_handoff
from foms.areas.files.service import heic as new_heic
from foms.areas.files.service import list_thumb as new_list
from foms.areas.files.service import part_thumb as new_part
from foms.services import image_handoff as old_handoff
from foms.services.files import heic_convert as old_heic
from foms.services.files import list_thumb as old_list
from foms.services.files import part_thumb as old_part

TOKEN = "a" * 32


def _broken(error: Exception):
    def work(*_args, **_kwargs):
        raise error

    return work


@pytest.mark.parametrize("error", [RedisConnectionError("끊김"), OSError("끊김")], ids=lambda error: type(error).__name__)
def test_broken_redis_gives_no_image_like_old_code(monkeypatch, caplog, error: Exception) -> None:
    broken = SimpleNamespace(set=_broken(error), get=_broken(error))
    seen = []
    for module in (old_handoff, new_handoff):
        monkeypatch.setattr(module, "_client", lambda: broken)
        caplog.clear()
        answers = (module.put_image(7, b"png"), module.get_image(7, TOKEN))
        seen.append((answers, [(row.name, row.levelno, row.getMessage()) for row in caplog.records]))
    assert seen[1] == seen[0]
    assert seen[0][0] == (None, None)
    assert [row[1] for row in seen[0][1]] == [logging.WARNING] * 2


@pytest.mark.parametrize("error", [RuntimeError("깨진 그림"), ValueError("unknown"), MemoryError()],
                         ids=lambda error: type(error).__name__)
def test_photo_that_cannot_be_converted_is_answered_like_old_code(monkeypatch, caplog, error: Exception) -> None:
    head = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 16
    seen = []
    for module in (old_heic, new_heic):
        monkeypatch.setattr(module, "heic_to_jpeg", _broken(error))
        caplog.clear()
        photo = SimpleNamespace(stream=io.BytesIO(head), filename="사진.heic", read=lambda: head)
        returned, words = module.jpeg_if_heic(photo)
        seen.append((returned is photo, words, [(row.name, row.levelno) for row in caplog.records]))
    assert seen[1] == seen[0]
    assert seen[0][0] and seen[0][1]


class _ClosedStore:
    """그림은 읽히지만 새로 저장되지는 않는 저장소."""

    def __init__(self) -> None:
        self.tried: list[tuple] = []

    def object_exists(self, _key: str) -> bool:
        return False

    def read_file_bytes(self, _key: str) -> bytes:
        out = io.BytesIO()
        Image.new("RGB", (900, 600), (10, 20, 30)).save(out, "PNG")
        return out.getvalue()

    def put_private_bytes(self, key: str, data: bytes, content_type: str) -> bool:
        self.tried.append((key, data, content_type))
        return False


@pytest.mark.parametrize("old, new, make", [
    (old_list, new_list, "create_list_thumb"), (old_part, new_part, "create_part_thumb"),
], ids=["목록 그림", "부품 그림"])
def test_store_that_refuses_is_reported_like_old_code(monkeypatch, old, new, make: str) -> None:
    """저장소를 넘기지 않으면 지금 쓰는 저장소를 찾아 쓰고, 저장되지 않으면 저장하지 못했다고 답한다."""
    seen = []
    for module in (old, new):
        store = _ClosedStore()
        monkeypatch.setattr(module, "get_storage", lambda store=store: store)
        seen.append((getattr(module, make)("orders/1/a.png"), store.tried))
    assert seen[1] == seen[0]
    assert seen[0][0] == old.RESULT_STORE_FAILED
    assert len(seen[0][1]) == 1
