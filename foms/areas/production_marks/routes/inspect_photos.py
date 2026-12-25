"""inspect_photos.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from flask import request

from foms.areas.production_base.service.part_mark_write import MarkRefusal
from foms.areas.production_marks.queries.inspect_photo_write import (
    add_photo,
    discard_uploads,
)
from foms.areas.production_marks.routes.inspect_photos_list import (
    _drawing_key,
    _order_id,
    _run,
)
from foms.areas.production_marks.schemas.inspect_photo_write import PhotoJob
from foms.areas.production_marks.schemas.inspect_photos import _BAD_REQUEST
from foms.areas.production_marks.service.inspect_photo_write import delete_photo


def add_inspect_photo():
    """사진 한 장 올리기(``multipart/form-data``: ``order_id`` · ``drawing_key`` · ``file``). 머리글 ``Idempotency-Key`` 가 같으면 한 장만 남는다."""
    jobs: list[PhotoJob] = []

    def work(db: Any, user: Any) -> dict[str, Any]:
        file = request.files.get("file")
        if file is None or not file.filename:
            raise MarkRefusal(400, "BAD_REQUEST", _BAD_REQUEST)
        jobs.append(PhotoJob(_order_id(request.form.get("order_id")), _drawing_key(request.form.get("drawing_key")), file,
                             (request.headers.get("Idempotency-Key") or "").strip()[:64]))
        return add_photo(db, user, jobs[0])

    return _run(work, write=True, on_fail=lambda: discard_uploads(jobs[0]) if jobs else None)


def delete_inspect_photo(photo_id: int):
    """사진 한 장 지우기 — 제작 완료 뒤에는 관리자만."""
    return _run(lambda db, user: delete_photo(db, user, photo_id), write=True)
