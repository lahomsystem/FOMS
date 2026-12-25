"""도면 준비물 — AI 도면팀원이 읽고 묻는 자료(그림 이름표 기억 · 주간 노트).

기억과 노트는 이름이 `CLAUDE-TEST-` 로 시작하는 주문을 빼고 센다. 그래서 여기 주문만 `시험손님…` 으로 부르고,
빠지는지 보려고 `CLAUDE-TEST-` 주문의 기억도 한 줄 넣는다.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from tools.qa.fixtures.drawing_desk import DrawingDesk, sheet_png

#: 학습 요약을 읽는 준비물 토큰(어디에도 쓰이지 않는 값).
TOKEN = "fixture-digest-token-0123456789-abcdef"
FEATURES = 768
MODEL = "f1"
#: (주문, AI 가 붙인 이름표, 지금 이름표, 붙인 쪽, 본 날, 닮은 그림 묶음)
MEMORIES = (
    (0, "정면·내부", "정면·내부", "user", "2026-12-02T10:00", 1),
    (1, "정면·내부", "정면·도어", "user", "2026-12-03T10:00", 1),
    (0, "사진", "사진", "ai", "2026-12-04T10:00", 4),
    (0, "부품 상세", "부품 상세", "user", "2026-12-08T10:00", 2),
    (1, "부품 상세", "서랍 단면", "user", "2026-12-09T10:00", 2),
    (0, "입체·내부", "입체·내부", "user", "2026-12-10T10:00", 3),
    (1, "입체·내부", "입체·도어", "user", "2026-12-10T11:00", 3),
    (2, "사진", "그림 아님", "user", "2026-12-10T12:00", 4),
)


def feature(group: int, turn: int) -> bytes:
    """그림의 특징 값. 묶음이 같으면 거의 같고 다르면 닮지 않았다."""
    import numpy as np

    values = np.zeros(FEATURES, dtype="float32")
    values[group], values[100 + turn] = 1.0, 0.1
    return (values / np.linalg.norm(values)).astype("float16").tobytes()


def accept_token_in_address(flask_app: Any) -> None:
    """주소에 붙인 `qa_token` 을 요청 머리글의 토큰으로 옮긴다.

    비교 도구의 주소 목록에는 머리글을 적을 자리가 없다. `good` 은 맞는 토큰, 다른 글자는 틀린 토큰이다.
    """
    inner = flask_app.wsgi_app

    def with_token(environ: dict, start_response: Any) -> Any:
        """`qa_token` 만 떼고 나머지 조건은 그대로 넘긴다."""
        parts = environ.get("QUERY_STRING", "").split("&")
        given = [part.removeprefix("qa_token=") for part in parts if part.startswith("qa_token=")]
        if given:
            environ["QUERY_STRING"] = "&".join(part for part in parts if not part.startswith("qa_token="))
            environ["HTTP_AUTHORIZATION"] = "Bearer " + (TOKEN if given[0] == "good" else "x" * len(TOKEN))
        return inner(environ, start_response)

    flask_app.wsgi_app = with_token


def _remember(desk: DrawingDesk, orders: list[int], since: datetime, until: datetime) -> None:
    """그 기간에 본 그림마다 이름표 기억 한 줄."""
    import models

    person = desk.users["drawing"][0]
    for number, (which, guess, label, source, day, group) in enumerate(MEMORIES, 1):
        order_id, at = orders[which], datetime.fromisoformat(day)
        if not since <= at < until:
            continue
        key = desk.put_file(f"orders/{order_id}/drawing_wizard/part-{number}.png", sheet_png(group, (320, 240)))
        desk.db.add(models.DrawingPartMemory(
            order_id=order_id, asset_key=key, feat=feature(group, number), feat_v=MODEL, ai=guess, conf=0.7, head="h1",
            label=label, src=source, active=True, created_by=person, updated_by=person, created_at=at, updated_at=at))
        desk.db.commit()  # 한 줄씩 넣어 번호의 차례를 고정한다


def seed_learning(desk: DrawingDesk) -> None:
    """기억이 든 주문 셋과 노트 세 주치. 첫 노트는 바뀐 것만, 둘째는 답한 질문, 셋째는 안 답한 질문을 싣는다."""
    from foms.services.drawing_agent_notes import create_weekly_note
    from tools.qa.fixtures.drawing_wizard_state import new_sheet, save_sheets

    orders = [desk.drawing_order("시험손님배움하나"), desk.drawing_order("시험손님배움둘"), desk.drawing_order("배움제외")]
    for order_id, day in zip(orders, ("2026-12-10", "2026-12-11", "2026-12-12")):
        photo = desk.put_file(f"orders/{order_id}/drawing_wizard/photo-1.png", sheet_png(2, (640, 480)))
        save_sheets(desk, order_id, f"{day}T09:00", [new_sheet("시험손님", photo)])
    before = datetime(2026, 1, 1)
    for now in (datetime(2026, 11, 2, 9), datetime(2026, 12, 7, 9), datetime(2026, 12, 14, 9)):
        _remember(desk, orders, before, now)
        before, note = now, create_weekly_note(desk.db, now)
        desk.db.commit()
        if now.day == 7:
            desk.post("drawing", "2026-12-07T10:00", f"/api/drawing-agent/notes/{note['id']}/answer",
                      {"qid": note["questions"][0]["id"], "choice": "a"})
