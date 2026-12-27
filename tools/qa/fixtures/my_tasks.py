"""영업 '내 할 일' 비교용 준비물 — 시안(`docs/design/mockups/2026-12-24-sales-my-tasks/`)과 같은 주문을 같은 번호로 심는다.

도면 전달 · 수정 요청 · AS 접수 · AS 도면은 그날로 시계를 옮겨 놓고 저장 API 를 불러 만든다. 고객에게 보낸 기록만 표에 바로
넣는다(보내기 API 는 바깥 회사에 요청을 보낸다). 시각은 2026-12-24 16:00 에 멈춰 두어 며칠째인지가 시안과 같게 나온다.
실행: python -m tools.qa.fixtures.my_tasks --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
import hashlib
import io
import os
import tempfile
from typing import Any

from tools.qa.fixtures import people, serve
from tools.qa.fixtures.completion import Desk, item_uid

LOGINS = {**people.LOGINS,
          "drawing": {"username": "qa_drawing", "role": "STAFF", "team": "DRAWING", "name": "시험도면"}}
SALES = LOGINS["sales"]["name"]
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1", "FOMS_SHELL_V3_COHORT": "all",
       "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local", "FOMS_MY_TASKS": "1",
       "FOMS_COMPARE_CLOCK": os.environ.get("FOMS_COMPARE_CLOCK", "2026-12-24T16:00+09:00")}


def _use_temp_uploads() -> None:
    """올린 그림이 저장소 폴더에 남지 않게 임시 폴더에 두게 한다."""
    import foms.services.storage as storage

    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-my-tasks-")
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게


def _picture(title: str) -> io.BytesIO:
    """도면처럼 보이는 그림 한 장(문짝 셋과 치수선)."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1200, 850), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 1160, 810), outline="#1e293b", width=3)
    for left in (180, 460, 740):
        draw.rectangle((left, 150, left + 270, 680), outline="#1e293b", width=3)
        draw.line((left, 720, left + 270, 720), fill="#1d4ed8", width=2)
        draw.text((left + 110, 730), "900", fill="#1d4ed8")
    draw.text((60, 60), title, fill="#1e293b")
    made = io.BytesIO()
    image.save(made, "PNG")
    made.seek(0)
    return made


class SalesDesk(Desk):
    """영업 한 사람의 주문을 시안과 같은 번호로 만드는 도우미."""

    def __init__(self, ctx: Any) -> None:
        super().__init__(ctx)
        self.drafted: set[int] = set()  # 도면 담당을 정한 주문

    def deal(self, number: int, name: str, stage: str, item: str, road: str, *, stage_at: str = "2026-12-01T09:00",
             measured: str | None = "2026-12-01", built: str | None = None, **more: Any) -> int:
        """주문 하나. `stage_at` 은 지금 단계가 된 때, `measured` 와 `built` 는 실측일과 시공일이다."""
        import models

        customer = {"name": name, "phone": f"010-0000-{number}"}
        address = f"서울시 가상구 시험로 {road}"
        self.order(
            name, built, stage,
            columns={"id": number, "phone": customer["phone"], "address": address, "product": item,
                     "erp_stage_updated_at": _utc(stage_at), "measurement_date": measured},
            parties={"customer": customer, "manager": {"name": SALES}},
            site={"address_full": address},
            schedule={"measurement": {"date": measured}, "construction": {"date": built}},
            shipment={},
            items=[{"uid": item_uid(number), "product_name": item}],
            **more)
        self.db.add(models.OrderAssignment(order_id=number, user_id=self.users["sales"][0], domain="SALES",
                                           source="INITIAL_OWNER", active=True,
                                           assigned_by_user_id=self.users["admin"][0]))
        self.db.commit()
        return number

    def _upload(self, who: str, moment: str, url: str, filename: str, title: str) -> dict:
        with self._client(who, moment) as client:
            resp = client.post(url, data={"file": (_picture(title), filename)}, content_type="multipart/form-data")
        if resp.status_code != 200:
            raise RuntimeError(f"{url} {resp.status_code} {resp.get_json(silent=True)}")
        return resp.get_json()

    def hand_over(self, number: int, moment: str, filename: str) -> None:
        """도면팀이 도면 한 장을 올려 영업에게 보낸다."""
        base = f"/api/orders/{number}"
        if number not in self.drafted:
            self.post("admin", moment, f"{base}/assign-draftsman", {"user_ids": [self.users["drawing"][0]]})
            self.drafted.add(number)
        for asked in self._revisions(number):
            self.post("drawing", moment, f"{base}/request-revision-check", {"request_at": asked, "checked": True})
        file = self._upload("admin", moment, f"{base}/drawing-gateway-upload", filename, filename)["file"]
        self.post("drawing", moment, f"{base}/transfer-drawing", {"files": [file], "note": ""})

    def _revisions(self, number: int) -> list[str]:
        """고쳐 달라고 한 때들. 도면팀이 '반영 완료'로 표시해야 다음 도면을 보낼 수 있다."""
        import models

        self.db.expire_all()
        history = self.db.get(models.Order, number).structured_data.get("drawing_transfer_history") or []
        return [entry["at"] for entry in history if entry.get("action") == "REQUEST_REVISION"]

    def ask_again(self, number: int, moment: str, note: str) -> None:
        """영업이 도면을 고쳐 달라고 한다."""
        self.post("sales", moment, f"/api/orders/{number}/request-revision", {"note": note, "files": []})

    def send(self, number: int, moment: str, event: str, opened: tuple[int, str] = (0, "")) -> None:
        """고객에게 보낸 기록과 링크를 넣는다. `opened` 는 링크를 연 횟수와 마지막으로 연 때다."""
        import models
        from foms.services.orders.drawing_customer_send import send_event_tags

        at, seller = _utc(moment), self.users["sales"][0]
        views, last = opened
        link = models.OrderShareToken(
            order_id=number, kind="drawing", token_hash=hashlib.sha256(f"{number} {moment}".encode()).hexdigest(),
            created_by_user_id=seller, created_at=at, expires_at=at + datetime.timedelta(days=30),
            view_count=views, last_viewed_at=_utc(last) if last else None)
        self.db.add(link)
        self.db.flush()
        tags = send_event_tags(self.db.get(models.Order, number).structured_data, {})
        self.db.add(models.OrderEvent(
            order_id=number, event_type=event, created_by_user_id=seller, created_at=at,
            payload={"share_id": link.id, "kind": "drawing", "status": "sent", "sent_by": seller, **tags}))
        self.db.commit()

    def receive_as(self, number: int, moment: str, content: str, visit: str = "") -> None:
        """AS 를 접수하고, `visit` 이 있으면 방문일을 잡는다."""
        base = f"/api/orders/{number}/as"
        self.post("admin", moment, f"{base}/register", {"as_content": content, "as_worker_names": []})
        if visit:
            self.post("admin", moment, f"{base}/schedule", {"visit_date": visit})

    def draw_as(self, number: int, asked: str, memo: str, sent: str) -> None:
        """영업이 AS 도면을 부탁하고 도면팀이 그려 보낸다."""
        base = f"/api/orders/{number}/drawing/as"
        self.post("sales", asked, f"{base}/request", {"memo": memo})
        self._upload("drawing", sent, f"{base}/files", f"AS_{number}.png", memo)
        self.post("drawing", sent, f"{base}/transfer", {})


def _utc(moment: str) -> datetime.datetime:
    """한국 시각 글을 DB 에 적는 시각(UTC, 시간대 표시 없음)으로 바꾼다."""
    return datetime.datetime.fromisoformat(moment) - datetime.timedelta(hours=9)


def _seed_as(desk: SalesDesk) -> None:
    """확인할 AS 도면 둘과 방문만 잡힌 AS 하나."""
    desk.deal(9101, "이예시", "COMPLETED", "붙박이장", "11", built="2026-12-10")
    desk.receive_as(9101, "2026-12-22T10:00", "문짝 수정", "2026-12-28")
    desk.draw_as(9101, "2026-12-22T10:10", "오른쪽 문짝 높이 15 줄임", "2026-12-24T14:20")
    desk.deal(9087, "박견본", "COMPLETED", "주방 싱크대", "5", built="2026-12-03")
    desk.receive_as(9087, "2026-12-18T10:00", "서랍 앞판 제작")
    desk.draw_as(9087, "2026-12-18T10:10", "서랍 앞판 제작", "2026-12-20T11:00")
    desk.post("sales", "2026-12-21T09:00", "/api/orders/9087/drawing/as/confirm")
    desk.draw_as(9087, "2026-12-22T09:00", "서랍 앞판 다시 제작", "2026-12-23T17:05")
    desk.deal(8990, "오예시", "COMPLETED", "신발장", "15", built="2026-11-20")
    desk.receive_as(8990, "2026-12-21T10:00", "경첩 교체", "2026-12-24")


def _seed_confirms(desk: SalesDesk) -> None:
    """고객 컨펌을 기다리는 주문 넷과 도면팀이 그리고 있는 주문 둘."""
    desk.deal(9102, "김가상", "CONFIRM", "붙박이장", "1", built="2026-12-29")
    desk.hand_over(9102, "2026-12-14T10:00", "김가상_1차.png")
    desk.ask_again(9102, "2026-12-15T10:00", "문짝 색을 바꿔 주세요")
    desk.hand_over(9102, "2026-12-17T15:00", "김가상_2차.png")
    desk.send(9102, "2026-12-18T14:10", "SHARE_ALIMTALK", (2, "2026-12-19T09:30"))
    desk.deal(9110, "최보기", "DRAWING", "주방 싱크대", "9", built="2027-01-06", totals={"balance_amount": 2100000})
    desk.hand_over(9110, "2026-12-21T09:30", "최보기_1차.png")
    desk.deal(9115, "정시험", "DRAWING", "신발장", "18")
    desk.hand_over(9115, "2026-12-21T10:00", "정시험_1차.png")
    desk.send(9115, "2026-12-21T11:20", "SHARE_ALIMTALK", (1, "2026-12-21T13:00"))
    desk.deal(9121, "강모의", "DRAWING", "붙박이장", "33")
    desk.hand_over(9121, "2026-12-23T09:00", "강모의_1차.png")
    desk.send(9121, "2026-12-23T10:05", "SHARE_SMS")
    desk.deal(9093, "장임시", "DRAWING", "드레스룸", "12", built="2027-01-08")
    desk.hand_over(9093, "2026-12-19T10:00", "장임시_1차.png")
    desk.ask_again(9093, "2026-12-20T10:00", "서랍을 하나 더 넣어 주세요")
    desk.deal(9098, "임가정", "DRAWING", "신발장", "40", built="2027-01-08", stage_at="2026-12-21T09:00",
              totals={"balance_amount": 550000})


def _seed_built(desk: SalesDesk) -> None:
    """시공일이 지났는데 안 끝난 주문 둘, 시공은 끝났는데 잔금이 남은 주문 둘, 오늘 시공을 마친 주문."""
    desk.deal(9044, "문가정", "CONSTRUCTION", "붙박이장", "14", built="2026-12-22")
    desk.deal(9036, "배모의", "PRODUCTION", "주방 싱크대", "6", built="2026-12-18", totals={"balance_amount": 640000})
    desk.deal(9028, "노견본", "CS", "붙박이장", "19", built="2026-12-19", totals={"balance_amount": 350000})
    desk.deal(9017, "구연습", "CS", "신발장", "24", built="2026-12-11", totals={"balance_amount": 800000})
    desk.deal(9051, "서견본", "CS", "붙박이장", "3", built="2026-12-24")


def _seed_schedule(desk: SalesDesk) -> None:
    """앞으로 시공할 주문과 실측하러 갈 주문, 실측일을 못 정한 주문."""
    desk.deal(9055, "안연습", "PRODUCTION", "신발장", "21", built="2026-12-24")
    desk.deal(9073, "조연습", "CONSTRUCTION", "신발장", "7", built="2026-12-26", totals={"balance_amount": 480000})
    desk.deal(9069, "윤표본", "CONSTRUCTION", "주방 싱크대", "30", built="2026-12-28", totals={"balance_amount": 1200000})
    desk.deal(9080, "표가상", "PRODUCTION", "붙박이장", "22", built="2027-01-05")
    desk.deal(9130, "한가상", "MEASURE", "붙박이장", "8", measured="2026-12-24")
    desk.deal(9133, "신보기", "MEASURE", "드레스룸", "42", measured="2026-12-30", built="2027-01-13",
              totals={"balance_amount": 2600000})
    desk.deal(9128, "권시험", "MEASURE", "붙박이장", "27", measured=None)


def seed(ctx: Any) -> None:
    """시안의 주문을 모두 만든다."""
    people.finish(ctx)
    _use_temp_uploads()
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    desk = SalesDesk(ctx)
    _seed_as(desk)
    _seed_confirms(desk)
    _seed_built(desk)
    _seed_schedule(desk)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
