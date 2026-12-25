"""도면 한 장 주소 넷(올리기 · 완료 · 읽기 · 지우기)의 옛 쪽과 새 쪽을 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 수정 요청 시험의 ``RevisionSides`` 를 그대로 쓴다. 가로챌 모듈만 바꾼다.
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import foms.api.erp_orders_blueprint as old_routes
import foms.areas.drawing_detail.queries.blueprint as new_rows
import foms.areas.drawing_detail.routes.blueprint as new_routes
import foms.areas.drawing_detail.service.blueprint as new_rules
import foms.services.orders.blueprint_projection as old_rules
import foms.services.orders.revision as revision
import foms.services.orders.upload_ticket as tickets
from db import db_session
from models import Order, UploadTicket
from tests.areas.drawing_confirm import revision_sides
from tests.areas.drawing_confirm.revision_sides import RevisionSides

MODULES = (old_routes, old_rules, new_routes, new_rules, new_rows, tickets, revision)
VIEWS = {"upload": "api_upload_blueprint", "complete": "api_blueprint_complete", "read": "api_get_blueprint", "delete": "api_delete_blueprint"}


class BlueprintSides(RevisionSides):
    """도면 한 장 주소의 옛 쪽과 새 쪽을 돌려 견준다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(revision_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        for module in (old_routes, new_routes):
            self._spy(module, "log_access", go_on=True)
            self._spy(module, "log_handled_exception", go_on=True)
            self._watch_ticket(module)
            monkeypatch.setattr(module, "get_storage", lambda: SimpleNamespace(generate_presigned_put_url=self._signed))
        for module in (old_rules, new_rules):
            self._watch_reserved(module)

    def _signed(self, key: str, content_type: str) -> str:
        """파일을 올릴 주소를 받는 자리. 저장소로 나가지 않고 넘어온 값만 적는다."""
        self.trace.append(["signed", key, content_type])
        return f"https://storage.example/{key}"

    def _watch_ticket(self, module: Any) -> None:
        """올릴 표를 받을 때 넘긴 값을 적는다. 사람은 번호로 적는다."""
        real = module.issue_ticket

        def spy(db: Any, *, user: Any, **kwargs: Any) -> Any:
            """넘어온 값을 적고 진짜 함수를 부른다."""
            self.trace.append(["ticket", user.id, kwargs])
            return real(db, user=user, **kwargs)

        self.patch.setattr(module, "issue_ticket", spy)

    def _watch_reserved(self, module: Any) -> None:
        """파일 지우기를 예약한 것을 적는다."""
        real = module.enqueue_side_effect

        def spy(db: Any, **kwargs: Any) -> Any:
            """때는 글자로 바꿔 적고 진짜 함수를 부른다."""
            self.trace.append(["reserve", {k: v.isoformat() if isinstance(v, datetime) else v for k, v in kwargs.items()}])
            return real(db, **kwargs)

        self.patch.setattr(module, "enqueue_side_effect", spy)

    def press(self, action: str, who: Any, order_id: int, *bodies: Any, **send: Any) -> dict[str, Any]:
        """``action`` 주소를 본문마다 한 번씩 부른다."""
        name = VIEWS[action]
        sends = [{"json": body} for body in bodies] or [send]
        return self.views(getattr(old_routes, name), getattr(new_routes, name), getattr(who, "id", None), sends, order_id)


def waiting_ticket(both: BlueprintSides, who: Any, order_id: int, filename: str = "a.png") -> dict[str, Any]:
    """올릴 표를 하나 받는다. 완료할 때 보낼 본문을 준다."""
    seen = both.press("upload", who, order_id, {"filename": filename, "size": 10})
    data = seen["answer"][0][1]["data"]
    assert db_session.get(UploadTicket, data["ticket_id"]) is not None
    return {"ticket_id": data["ticket_id"], "key": data["key"]}


def document_of(order_id: int) -> tuple[Any, Any]:
    """지금 저장된 도면 한 장과 옛 칸의 주소."""
    db_session.expire_all()
    row = db_session.get(Order, order_id)
    return (row.structured_data or {}).get("blueprint"), row.blueprint_image_url
