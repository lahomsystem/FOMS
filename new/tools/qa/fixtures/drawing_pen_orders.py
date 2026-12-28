"""도면 준비물 — 확정 도면에 펜으로 적는 주문. 도면 key 가 늘 같아 주소 목록에 그대로 적는다."""
from __future__ import annotations

import io
import json

from tools.qa.fixtures.drawing_desk import DrawingDesk

#: 펜이 받는 색과 굵기는 정해져 있다.
STROKE = {"type": "pen", "points": [300, 300, 420, 360, 520, 340], "stroke": "#e11d1d", "strokeWidth": 3}


def ink_png(color: tuple[int, int, int, int] = (225, 29, 29, 255)) -> bytes:
    """바탕이 비치는 펜 글씨 그림."""
    from PIL import Image, ImageDraw

    picture = Image.new("RGBA", (1478, 1035), (0, 0, 0, 0))
    ImageDraw.Draw(picture).line([300, 300, 420, 360, 520, 340], fill=color, width=3)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _draw(desk: DrawingDesk, order_id: int, key: str, *, objects: list[dict] | None) -> None:
    """확정 도면에 펜 글씨를 저장한다. `objects` 가 없으면 획을 따로 남기지 않던 옛 저장이다."""
    payload = {"key": key, "seen_key": key, "base_w": 1478, "base_h": 1035}
    if objects is not None:
        payload["objects"] = objects
    url = f"/api/orders/{order_id}/final-pen"
    with desk._client("drawing", "2026-12-15T10:00") as client:
        resp = client.put(url, content_type="multipart/form-data",
                          data={"payload": json.dumps(payload), "ink": (io.BytesIO(ink_png()), "ink.png")})
    desk._answer(url, resp)


def _final(desk: DrawingDesk, name: str, *numbers: int, who: str | None = "drawing") -> tuple[int, str]:
    """확정한 주문의 번호와 첫 도면 key."""
    order_id = desk.drawing_order(name, who=who)
    desk.send(order_id, "2026-12-14T16:00", *numbers, who=who or "admin")
    desk.confirm(order_id, "2026-12-15T09:30")
    return order_id, f"orders/{order_id}/drawing/plan-{numbers[0]}.png"


def seed_pen(desk: DrawingDesk) -> None:
    """펜 없음 · 펜 있음 · 옛 저장 · 기록이 깨진 것 · 그림이 아닌 도면 · 다른 사람 담당."""
    _final(desk, "펜없음", 1, 2)

    order_id, key = _final(desk, "펜있음", 1, 2)
    _draw(desk, order_id, key, objects=[STROKE])

    order_id, key = _final(desk, "펜옛저장", 1)
    _draw(desk, order_id, key, objects=None)

    order_id, key = _final(desk, "펜기록깨짐", 1)
    _draw(desk, order_id, key, objects=[STROKE])
    desk.put_file(desk.read(order_id)["drawing_current_files"][0]["pen_note_key"], b"{")

    order_id = desk.drawing_order("펜그림아님")
    paper = desk.put_file(f"orders/{order_id}/drawing/plan-1.pdf", b"%PDF-1.4\n%%EOF\n")
    desk.act(order_id, "drawing", "2026-12-14T16:10", "transfer-drawing", note="문서로 드려요",
             files=[{"key": paper, "filename": "plan-1.pdf"}])
    desk.confirm(order_id, "2026-12-15T09:40")

    _final(desk, "펜담당다름", 1, who="drawing_other")
