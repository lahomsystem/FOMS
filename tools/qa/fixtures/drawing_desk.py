"""도면 준비물이 함께 쓰는 도우미 — 그날로 시계를 옮겨 저장 API 를 부르고, 도면 그림을 임시 폴더에 둔다.

올린 그림은 저장소 폴더 대신 임시 폴더로 가고 `/static/uploads/<key>` 도 거기서 내준다.
임시 폴더는 서버마다 새로 만드므로 SQLite 와 PostgreSQL 에서 똑같이 쓴다.
"""
from __future__ import annotations

import io
import os
import tempfile
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from tools.qa.fixtures import people
from tools.qa.fixtures.completion import FIRST, Desk, item_uid

LOGINS = {
    **people.LOGINS,
    "drawing": {"username": "qa_drawing", "role": "STAFF", "team": "DRAWING", "name": "시험도면"},
    "drawing_other": {"username": "qa_drawing_other", "role": "STAFF", "team": "DRAWING", "name": "시험도면둘"},
    "foreman": {"username": "qa_foreman", "role": "STAFF", "team": "PRODUCTION", "name": "시험반장"},
    "foreman_two": {"username": "qa_foreman_two", "role": "STAFF", "team": "PRODUCTION", "name": "시험반장둘"},
}
SALES, FREELANCER = LOGINS["sales"]["name"], LOGINS["freelancer"]["name"]
#: 주문 이름의 앞말. 운영 도구가 시험 주문을 가려낼 때 보는 글자와 같다.
MARK = "CLAUDE-TEST-"
SHEET_SIZE = (1478, 1035)


def use_temp_uploads(flask_app: Any) -> Path:
    """저장소를 임시 폴더로 돌리고, 정적 주소의 `uploads/` 를 그 폴더에서 내주게 한다."""
    from flask import send_from_directory

    import foms.services.storage as storage

    folder = Path(tempfile.mkdtemp(prefix="foms-qa-drawing-"))
    os.environ["UPLOAD_FOLDER"] = str(folder)
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게
    static_view = flask_app.view_functions["static"]

    def static_with_uploads(filename: str) -> Any:
        """올린 그림은 임시 폴더에서, 나머지는 원래대로 내준다."""
        if filename.startswith("uploads/"):
            return send_from_directory(str(folder), filename.removeprefix("uploads/"))
        return static_view(filename=filename)

    flask_app.view_functions["static"] = static_with_uploads
    return folder


def number_new_files() -> None:
    """요청이 올리는 파일 이름의 무작위 글을 1번부터 차례로 나오게 한다.

    전달한 기록에는 파일 이름까지 섞어 만든 지문이 남는다. 비교 도구가 가리지 못하므로 두 서버의 이름이 같아야 한다.
    """
    from foms.services import storage

    numbers = count(1)
    storage.uuid = SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=f"{next(numbers):08x}"))


def sheet_png(number: int, size: tuple[int, int] = SHEET_SIZE) -> bytes:
    """칸을 `number` 개보다 하나 많이 나눈 도면 그림. 번호가 같으면 바이트까지 같다."""
    from PIL import Image, ImageDraw

    width, height = size
    picture = Image.new("RGB", size, "white")
    pen = ImageDraw.Draw(picture)
    left, right, top, bottom = width // 12, width - width // 12, height // 9, height - height // 9
    pen.rectangle([left, top, right, bottom], outline="black", width=4)
    for x in range(left, right, (right - left) // (number + 1)):
        pen.line([x, top, x, bottom], fill="black", width=3)
    pen.text((left, bottom + 10), f"SHEET {number}", fill="black")
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


class DrawingDesk(Desk):
    """주문을 도면 단계로 넣고, 도면팀 · 영업이 누른 것처럼 저장하는 도우미."""

    def __init__(self, ctx: Any, uploads: Path) -> None:
        super().__init__(ctx)
        self.uploads = uploads

    def drawing_order(self, name: str, *, stage: str = "DRAWING", who: str | None = "drawing",
                      build_day: str = "2026-12-28", **more: Any) -> int:
        """도면 단계 주문. `who` 는 도면 담당 계정의 이름표이고 `None` 이면 담당이 없다."""
        assignees = [self.users[who][0]] if who else []
        data = {"items": [{"uid": FIRST, "product_name": "붙박이장", "color": "화이트", "handle": "푸시"}], **more}
        if assignees:
            data["assignments"] = {"drawing_assignee_user_ids": assignees}
        return self.order(name if name.startswith("시험손님") else MARK + name, build_day, stage, **data)

    def put_file(self, key: str, content: bytes) -> str:
        """저장소 key 자리에 파일을 바로 둔다."""
        path = self.uploads / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return key

    def plans(self, order_id: int, *numbers: int) -> list[dict]:
        """직접 올린 도면 파일들. key 가 늘 같아 주소 목록에 그대로 적을 수 있다."""
        return [{"key": self.put_file(f"orders/{order_id}/drawing/plan-{n}.png", sheet_png(n)),
                 "filename": f"plan-{n}.png"} for n in numbers]

    def put(self, who: str, moment: str, url: str, body: dict) -> dict:
        """`moment` 에 `who` 가 고쳐 저장한 것으로 만든다. 실패하면 멈춘다."""
        with self._client(who, moment) as client:
            resp = client.put(url, json=body)
        return self._answer(url, resp)

    def upload(self, who: str, moment: str, url: str, content: bytes, filename: str, **form: Any) -> dict:
        """파일 한 개를 올린다. 실패하면 멈춘다."""
        with self._client(who, moment) as client:
            resp = client.post(url, data={**form, "file": (io.BytesIO(content), filename)},
                               content_type="multipart/form-data")
        return self._answer(url, resp)

    @staticmethod
    def _answer(url: str, resp: Any) -> dict:
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"{url} {resp.status_code} {resp.get_json(silent=True)}")
        return resp.get_json()

    def act(self, order_id: int, who: str, moment: str, action: str, **body: Any) -> dict:
        """`/api/orders/<번호>/<action>` 에 저장한다."""
        return self.post(who, moment, f"/api/orders/{order_id}/{action}", body)

    def send(self, order_id: int, moment: str, *numbers: int, who: str = "drawing", **body: Any) -> None:
        """직접 올린 도면을 영업에 전달한다."""
        self.act(order_id, who, moment, "transfer-drawing", note="도면 확인 부탁드려요",
                 files=self.plans(order_id, *numbers), **body)

    def confirm(self, order_id: int, moment: str, who: str = "sales", **body: Any) -> None:
        """영업이 받은 도면을 최종으로 확정한다."""
        self.act(order_id, who, moment, "confirm-drawing-receipt", **body)

    def read(self, order_id: int) -> dict:
        """지금 저장된 구조화 자료."""
        import models

        self.db.expire_all()
        return self.db.get(models.Order, order_id).structured_data


__all__ = ["FIRST", "FREELANCER", "LOGINS", "MARK", "SALES", "DrawingDesk", "item_uid", "sheet_png", "use_temp_uploads"]
