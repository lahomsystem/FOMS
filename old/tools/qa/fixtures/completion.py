"""완료 화면(`/erp/completion`) 비교용 준비물 — 화면 한 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시험손님말일` = 지난달 말일에 시공한 집). 사진 · 시공 완료 · 재시공 · AS ·
현금영수증 · 차감은 그날로 시계를 옮겨 놓고 저장 API 를 불러 만든다. AS 자료는 `completion_as.py` 에 있다.
날짜는 비교 시각 2026-12-16 14:00 과 2026-12-01 00:30 에 맞춰 골랐다.
실행: python -m tools.qa.fixtures.completion --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import io
import os
import tempfile
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from itertools import count
from types import SimpleNamespace
from typing import Any
from unittest import mock

import time_machine

from tools.qa.fixtures import completion_as, people, serve

LOGINS = people.LOGINS

#: 폰 화면을 켠다. 재시공은 켜 둔다 — 끈 쪽은 명령 앞에 `FOMS_REMAKE_ENABLED=0` 을 붙인다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local",
       "FOMS_REMAKE_ENABLED": os.environ.get("FOMS_REMAKE_ENABLED", "1")}

INSTALLER, AS_INSTALLER = LOGINS["installer"]["name"], LOGINS["as_installer"]["name"]
SALES, FREELANCER = LOGINS["sales"]["name"], LOGINS["freelancer"]["name"]


def item_uid(number: int) -> str:
    """품목 고유 번호. 저장 API 는 36자만 번호로 본다."""
    return f"00000000-0000-4000-8000-{number:012}"


#: 품목이 둘인 주문에서 먼저 시공할 품목과 나중에 시공할 품목.
FIRST, SECOND = item_uid(1), item_uid(2)


def order_data(name: str, stage: str, day: str | None, **more: Any) -> dict:
    """주문의 구조화 자료. `more` 는 맨 위 칸을 통째로 바꾼다."""
    data = {
        "workflow": {"stage": stage},
        "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": SALES}},
        "site": {"address_full": "서울 어딘가 1"},
        "schedule": {"construction": {"date": day, "time": "오전"}},
        "shipment": {"construction_workers": [INSTALLER]},
        "items": [{"uid": FIRST, "product_name": "붙박이장"}],
    }
    return {**data, **more}


class Desk:
    """정한 날로 시계를 옮겨 놓고 저장 API 를 부르는 도우미."""

    def __init__(self, ctx: Any) -> None:
        self.app, self.db = ctx.flask_app, ctx.db_session
        self.users = {key: (u.id, u.username, u.role) for key, u in {**ctx.users, "admin": ctx.user}.items()}
        self.ids: dict[str, int] = {}

    def order(self, name: str, day: str | None = None, stage: str = "COMPLETED", *,
              columns: dict | None = None, **more: Any) -> int:
        """주문 하나를 바로 넣고 번호를 돌려준다. `columns` 는 표의 칸, `more` 는 구조화 자료의 칸."""
        import models

        values = {"received_date": "2026-10-01", "customer_name": name, "phone": "010-0000-0000",
                  "address": "서울 어딘가 1", "product": "붙박이장", "status": stage, "manager_name": SALES,
                  "is_erp_order": True, "erp_stage_code": stage, "erp_construction_date": day,
                  "structured_data": order_data(name, stage, day, **more), **(columns or {})}
        order = models.Order(**values)
        self.db.add(order)
        self.db.commit()
        self.ids[name] = order.id
        return order.id

    def change(self, order_id: int, columns: dict | None = None, **more: Any) -> None:
        """이미 만든 주문의 칸을 바로 바꾼다."""
        import models

        order = self.db.get(models.Order, order_id)
        order.structured_data = {**order.structured_data, **more}
        for key, value in (columns or {}).items():
            setattr(order, key, value)
        self.db.commit()

    @contextmanager
    def _client(self, who: str, moment: str) -> Iterator[Any]:
        user_id, username, role = self.users[who]
        with time_machine.travel(datetime.fromisoformat(f"{moment}+09:00"), tick=False):
            client = self.app.test_client()
            with client.session_transaction() as sess:
                sess["user_id"], sess["username"], sess["role"] = user_id, username, role
            yield client

    def post(self, who: str, moment: str, url: str, body: dict | None = None) -> dict:
        """`moment`(예: 2026-12-10T15:00) 에 `who` 가 저장한 것으로 만든다. 실패하면 멈춘다."""
        with self._client(who, moment) as client:
            resp = client.post(url, json=body or {})
        if resp.status_code != 200:
            raise RuntimeError(f"{url} {resp.status_code} {resp.get_json(silent=True)}")
        return resp.get_json()

    def photo(self, order_id: int, who: str, moment: str, filename: str, **form: Any) -> int:
        """작은 그림 한 장을 올리고 첨부 번호를 돌려준다."""
        from PIL import Image

        picture = io.BytesIO()
        Image.new("RGB", (40, 30), (120, 160, 200)).save(picture, "PNG")
        picture.seek(0)
        body = {"category": "construction", **form, "file": (picture, filename)}
        with self._client(who, moment) as client:
            resp = client.post(f"/api/orders/{order_id}/attachments", data=body, content_type="multipart/form-data")
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"attachments {resp.status_code} {resp.get_json(silent=True)}")
        return resp.get_json()["attachment"]["id"]

    def finish_visit(self, order_id: int, day: str, who: str = "installer", **complete: Any) -> list[int]:
        """시공 시작 · 시공 후 사진 두 장 · 고객 사인 · 시공 완료를 차례로 하고 사진 번호를 돌려준다."""
        base = f"/api/orders/{order_id}/construction"
        self.post(who, f"{day}T13:00", f"{base}/start")
        photos = [self.photo(order_id, who, f"{day}T14:0{n}", f"after_{n}.png") for n in (1, 2)]
        sign = self.photo(order_id, who, f"{day}T14:05", f"signature_{order_id}_{day}.png")
        for kind, number in (("after", photos[0]), ("after", photos[1]), ("signature", sign)):
            self.post(who, f"{day}T14:10", f"{base}/evidence", {"kind": kind, "attachment_id": number})
        self.post(who, f"{day}T15:00", f"{base}/complete", complete)
        return photos


def _use_temp_uploads() -> None:
    """올린 그림이 저장소 폴더에 남지 않게 임시 폴더에 두게 한다."""
    import foms.services.storage as storage

    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-completion-")
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게


def _match_postgres_indexes(db: Any) -> None:
    """SQLite 의 유일 색인에 PostgreSQL 과 같은 조건을 단다.

    모델은 조건을 PostgreSQL 에만 적어 두어, 그대로는 SQLite 에서 한 주문에 시공 기록을 둘 만들 수 없다.
    """
    import models
    from sqlalchemy import text

    if db.get_bind().dialect.name != "sqlite":
        return
    for table in models.Order.metadata.sorted_tables:
        for index in table.indexes:
            where = index.dialect_options["postgresql"]["where"]
            if index.unique and where is not None and index.dialect_options["sqlite"]["where"] is None:
                columns = ", ".join(column.name for column in index.columns)
                db.execute(text(f"DROP INDEX {index.name}"))
                db.execute(text(f"CREATE UNIQUE INDEX {index.name} ON {table.name} ({columns}) WHERE {where}"))
    db.commit()


def _numbered_uuids() -> Any:
    """심는 동안 만드는 UUID 를 1번부터 차례로 나오게 한다.

    완료 화면은 방문 · 재시공 번호를 다른 글자에 붙여 내보내 비교 도구가 가리지 못한다. 두 서버의 번호가 같아야 한다.
    """
    numbers = count(1)
    return mock.patch.object(uuid, "os", SimpleNamespace(urandom=lambda size: next(numbers).to_bytes(size, "big")))


#: 한 번에 보여 주는 수(목록 200 · 찾기 500)를 넘기는 옛 주문의 수. 맨 먼저 넣어 다른 주문의 번호는 이 뒤부터다.
CROWD = 510


def seed_crowd(desk: Desk) -> None:
    """목록과 찾기가 다 보여 주지 못할 만큼 많은 옛 주문."""
    import models

    desk.db.add_all([models.Order(
        received_date="2025-01-02", customer_name="많은손님", phone="010-0000-0000", address="서울 어딘가 1",
        product="붙박이장", status="COMPLETED", erp_stage_code="COMPLETED", manager_name=SALES, is_erp_order=True,
        erp_construction_date=f"2025-{1 + n % 12:02}-{1 + n % 28:02}",
        structured_data=order_data("많은손님", "COMPLETED", None)) for n in range(CROWD)])
    desk.db.commit()


#: 이름 → (시공일, 단계). 날짜 갈래.
DAYS = {
    "시험손님오늘": ("2026-12-16", "CS"),            # 비교하는 날에 막 끝낸 집
    "시험손님가운데": ("2026-12-10", "COMPLETED"),    # 이번 달 한가운데
    "시험손님말일": ("2026-11-30", "COMPLETED"),      # 지난달 말일(둘째 비교 시각에서는 이번 주 월요일)
    "시험손님첫날": ("2026-12-01", "CS"),             # 이번 달 첫날
    "시험손님섣달": ("2026-12-31", "COMPLETED"),      # 12월 31일
    "시험손님새해": ("2027-01-01", "COMPLETED"),      # 1월 1일
    "시험손님일요일": ("2026-12-13", "COMPLETED"),    # 주가 바뀌기 바로 앞
    "시험손님월요일": ("2026-12-14", "CS"),           # 주가 바뀐 첫날
    "시험손님주말": ("2026-12-20", "CONSTRUCTION"),   # 이번 주 마지막 날, 아직 시공 전
    "시험손님다음주": ("2026-12-21", "CONSTRUCTION"),  # 다음 주 첫날
    "시험손님서른날": ("2026-11-16", "COMPLETED"),    # 최근 30일의 끝
    "시험손님지난날": ("2026-11-15", "COMPLETED"),    # 최근 30일 바로 밖
    "시험손님둘째끝": ("2026-11-01", "COMPLETED"),    # 둘째 비교 시각의 최근 30일 끝
    "시험손님둘째밖": ("2026-10-31", "COMPLETED"),    # 둘째 비교 시각의 최근 30일 밖
    "시험손님날짜없음": (None, "COMPLETED"),          # 시공일이 없다
    "시험손님점날짜": ("2026.12.05", "COMPLETED"),    # 점으로 적은 날짜
    "시험손님반날짜": ("2026-12", "COMPLETED"),       # 달까지만 적은 날짜
    "시험손님글날짜": ("2026-삼월-오일", "COMPLETED"),  # 숫자가 아닌 날짜
}


def seed_days(desk: Desk) -> None:
    """시공일 갈래마다 주문 하나."""
    for name, (day, stage) in DAYS.items():
        desk.order(name, day, stage)


def seed_people(desk: Desk) -> None:
    """시공 기사 · 영업 담당 · 협력사 · 품목 이름을 적는 꼴."""
    import models

    def crew(value: Any) -> dict:
        return {"shipment": {"construction_workers": value}}

    def manager(name: str) -> dict:
        return {"parties": {"manager": {"name": name}}, "columns": {"manager_name": name}}

    day = "2026-12-08"
    desk.order("시험손님기사둘", day, **crew([{"name": AS_INSTALLER}, {"text": INSTALLER}, {"value": "시험조수"}, {}]))
    desk.order("시험손님기사글", day, **crew(f"{INSTALLER}, 시험조수\n{INSTALLER}"))  # 쉼표 · 줄바꿈 글, 겹친 이름
    desk.order("시험손님기사없음", day, **crew(None))
    desk.order("시험손님기사만", day, **crew([AS_INSTALLER]))  # AS 기사가 시공한 집
    desk.order("시험손님프리", day, **manager(FREELANCER))  # 구조화 자료에 손님 이름이 없어 표의 이름을 쓴다
    desk.order("시험손님담당없음", day, parties={"customer": {"name": "시험손님담당없음"}}, columns={"manager_name": None})
    desk.order("시험손님줄표", day, parties={}, site={}, columns={"manager_name": "-", "customer_name": ""})
    org = desk.db.query(models.PartnerOrg).filter_by(name=people.PARTNER_NAME).one()
    desk.order("시험손님협력", day, columns={"partner_org_id": org.id})
    desk.order("시험손님긴품목", day, items=[
        {"uid": item_uid(n), "product_name": f"아주 긴 이름을 붙인 맞춤 수납장 {n}번"} for n in range(1, 7)])
    desk.order("시험손님취소품목", day, items=[
        {"uid": FIRST, "product_name": "화장대"}, {"uid": SECOND, "product_name": "책장", "cancel": {"reason": "손님 변심"}}, "글"])
    desk.order("시험손님품목없음", day, items=[], columns={"is_self_measurement": True})
    desk.order("찾기모퉁이", day, site={"address": "서울 모퉁이 7"}, columns={
        "address": "서울 모퉁이 7", "product": "현관장", "phone": "010-0000-7788", "manager_name": "시험담당"})
    desk.order("시험손님지움", day, stage="DELETED", columns={"deleted_at": "2026-12-09 10:00:00"})
    desk.order("시험손님옛주문", day, columns={"is_erp_order": False})


def seed_money(desk: Desk) -> None:
    """출고가 · 예약금 · 잔금 · 현금영수증 · 차감."""
    def money(name: str, total: int | None, payment: Any, **more: Any) -> int:
        items = [{"uid": FIRST, "product_name": "붙박이장", "price": total}]
        return desk.order(name, "2026-12-07", totals={"items_total": total}, items=items, payment=payment, **more)

    money("시험손님잔금", 3_000_000, {"deposit": 1_000_000, "cash_receipt": "소득공제 010-0000-0000"})
    money("시험손님과입금", 500_000, {"deposit": 800_000})
    money("시험손님돈글", 0, "현금", settlement="대기")  # 결제 · 정산 칸이 글로 남은 옛 주문
    money("시험손님차감꼴", 900_000, {}, settlement={"cash_receipt": "발행", "deductions": [
        {"id": "DED-old", "amount": "삼만원"}, {"id": "DED-old2", "amount": -30_000, "department": "PRODUCTION"}]})
    paid = money("시험손님완납", 2_000_000, {"deposit": 2_000_000, "cash_receipt": "지출증빙", "balance_confirmed": True})
    bare = money("시험손님발행만", 700_000, {"deposit": "100,000"})
    for number, note in ((paid, "번호 다시 받음"), (bare, "")):
        desk.post("accounting", "2026-12-09T11:00", f"/api/orders/{number}/cash-receipt/issue", {"note": note})
    charged = money("시험손님차감", 1_500_000, {"deposit": 500_000})
    voided = money("시험손님차감취소", 1_500_000, {"deposit": 500_000})
    for minute, (number, department) in enumerate(((charged, "SALES"), (charged, "CONSTRUCTION"), (voided, "CUSTOMER"))):
        body = {"department": department, "amount": 50_000, "reason": "문짝 다시 제작"}
        if department == "SALES":
            body["charge_to_user_id"] = desk.users["sales"][0]
        made = desk.post("accounting", f"2026-12-09T13:0{minute}", f"/api/orders/{number}/settlement/issue", body)
    deduction = (made.get("data") or made)["deduction_id"]
    desk.post("accounting", "2026-12-09T14:00", f"/api/orders/{voided}/settlement/deductions/{deduction}/void",
              {"reason": "잘못 적음"})


def seed_photos(desk: Desk) -> None:
    """시공 사진 · 고객 사인 · 저장 이름이 빈 사진."""
    import models

    done = desk.order("시험손님사진", "2026-12-09", "CONSTRUCTION")
    before = desk.photo(done, "installer", "2026-12-09T12:50", "before_1.png")
    desk.photo(done, "installer", "2026-12-09T12:55", f"signature_{done}_old.png")  # 다시 받기 전의 옛 사인
    desk.finish_visit(done, "2026-12-09", completion_note="문 높이를 다시 맞췄습니다")
    desk.photo(done, "sales", "2026-12-10T10:00", "after_3.png")
    desk.photo(done, "installer", "2026-12-10T10:05", "after_4.jpg")
    blank = models.OrderAttachment(order_id=done, filename="empty.png", file_type="image", category="construction",
                                   storage_key="", created_at=datetime(2026, 12, 10, 1, 10))
    gone = models.OrderAttachment(order_id=done, filename="gone.png", file_type="image", category="construction",
                                  storage_key=f"orders/{done}/gone.png", created_at=datetime(2026, 12, 10, 1, 20),
                                  deleted_at=datetime(2026, 12, 10, 2, 0))
    desk.db.add_all([blank, gone])
    desk.db.commit()
    desk.ids["사진번호"] = before


def split_items(first: str, second: str) -> list[dict]:
    """먼저 시공할 품목과 나중에 시공할 품목."""
    return [{"uid": FIRST, "product_name": "붙박이장", "construction_date": first},
            {"uid": SECOND, "product_name": "화장대", "construction_date": second}]


def seed_visits(desk: Desk) -> None:
    """나눠 시공한 날과 시공하지 못한 날."""
    whole = desk.order("시험손님나눠", "2026-12-11", "CONSTRUCTION", items=split_items("2026-12-11", "2026-12-15"))
    desk.finish_visit(whole, "2026-12-11", done_item_uids=[FIRST], completion_note="화장대는 다음에")
    desk.finish_visit(whole, "2026-12-15", done_item_uids=[SECOND])
    left = desk.order("시험손님남음", "2026-11-25", "CONSTRUCTION", items=split_items("2026-11-25", "2026-12-18"))
    desk.finish_visit(left, "2026-11-25", done_item_uids=[FIRST])
    old = desk.order("시험손님옛방문", "2026-10-20", "CONSTRUCTION", items=split_items("2026-10-20", "2026-12-19"))
    desk.finish_visit(old, "2026-10-20", done_item_uids=[FIRST])
    passed = desk.order("시험손님넘김", "2026-12-03", "CONSTRUCTION", items=split_items("2026-12-03", "2026-12-22"))
    desk.finish_visit(passed, "2026-12-03", done_item_uids=[FIRST])
    desk.change(passed, shipment={"construction_workers": [AS_INSTALLER]})  # 다른 기사에게 넘어간 집

    reasons = {"drawing_error": "문 자리가 다릅니다", "measurement_error": "", "product_defect": "문짝 긁힘", "etc": "비가 샘"}
    for hour, (reason, detail) in enumerate(reasons.items(), 9):
        number = desk.order(f"시험손님불가{hour}", "2026-12-04", "CONSTRUCTION")
        base = f"/api/orders/{number}/construction"
        desk.post("installer", f"2026-12-04T{hour:02}:00", f"{base}/start")
        photo = desk.photo(number, "installer", f"2026-12-04T{hour:02}:10", "before_1.png")
        if reason != "product_defect":  # 제품 불량은 사진만 올리고 증빙으로 묶지 않는다
            desk.post("installer", f"2026-12-04T{hour:02}:20", f"{base}/evidence", {"kind": "before", "attachment_id": photo})
        desk.post("installer", f"2026-12-04T{hour:02}:30", f"{base}/fail", {"reason": reason, "detail": detail})
    twice = desk.order("시험손님두번", "2026-12-02", "CONSTRUCTION")
    for day in ("2026-12-02", "2026-12-05", "2026-10-15"):
        desk.post("installer", f"{day}T10:00", f"/api/orders/{twice}/construction/start")
        desk.post("installer", f"{day}T11:00", f"/api/orders/{twice}/construction/fail", {"reason": "site_issue", "detail": day})
    lone = desk.order("시험손님불가기록", "2026-12-06", construction_fail_history=[
        {"reason": "site_issue", "failed_at": "2026-12-06T03:00:00"},  # 시공 기록이 없어 그날 올린 사진을 붙인다
        {"id": "bad", "reason": "", "failed_at": "글"}, "글"])
    desk.photo(lone, "installer", "2026-12-06T11:50", "that_day.png")
    desk.order("시험손님불가글", "2026-12-06", construction_fail_history="글")


def seed_remakes(desk: Desk) -> None:
    """재시공 — 접수부터 끝난 뒤까지 상태마다 한 집."""
    def remake(name: str, day: str, reason: str = "make", rest: bool = False) -> str:
        number = desk.order(name, day, "CONSTRUCTION", items=split_items(day, day))
        desk.post("installer", f"{day}T10:00", f"/api/orders/{number}/construction/start")
        photo = desk.photo(number, "installer", f"{day}T10:30", "remake_1.png")
        url = f"/api/orders/{number}/remake"
        desk.post("installer", f"{day}T11:00", url, {"item_refs": [SECOND], "reason": reason, "rest_installed": rest,
                                                     "note": "문짝이 휘었습니다", "photo_ids": [photo]})
        return url

    def decide(url: str, day: str, route: str = "factory", steps: tuple = (), visit: str = "") -> None:
        desk.post("admin", f"{day}T14:00", f"{url}/decide", {"route": route, "decided_reason": "make"})
        for minute, step in enumerate(steps):
            desk.post("admin", f"{day}T15:0{minute}", f"{url}/make", {"step": step})
        if visit:
            desk.post("admin", f"{day}T16:00", f"{url}/visit", {"date": visit, "time": "오전", "workers": [INSTALLER]})

    remake("시험손님다시접수", "2026-11-05", rest=True)  # 시공일이 오래됐어도 최근 목록에 남는다
    decide(remake("시험손님다시도면", "2026-12-07", "drawing"), "2026-12-07", "fix")
    decide(remake("시험손님다시대기", "2026-12-08", "measure"), "2026-12-08")
    decide(remake("시험손님다시제작", "2026-12-09", "unknown"), "2026-12-09", steps=("start",))
    decide(remake("시험손님다시완료", "2026-12-10"), "2026-12-10", steps=("start", "done"), visit="2026-12-16")
    desk.post("admin", "2026-12-11T13:00", remake("시험손님다시취소", "2026-12-11") + "/cancel", {"note": "잘못 접수"})
    for name in ("시험손님다시끝", "시험손님또다시"):
        url = remake(name, "2026-12-02", rest=True)
        decide(url, "2026-12-03", steps=("start", "done"), visit="2026-12-12")
        desk.finish_visit(desk.ids[name], "2026-12-12")
    # 끝낸 날 시공 단계로 되돌려 바로 또 접수한 집
    desk.change(desk.ids["시험손님또다시"], {"status": "CONSTRUCTION", "erp_stage_code": "CONSTRUCTION"},
                workflow={"stage": "CONSTRUCTION"})
    desk.post("installer", "2026-12-12T16:00", url, {"item_refs": [SECOND], "reason": "make", "note": "또 휨"})


def seed_leftovers(desk: Desk) -> None:
    """저장 API 로는 만들 수 없는 옛 꼴 — 전화 칸의 글, 봉인 자료가 빈 시공 기록, 시각이 깨진 재시공."""
    import models

    phone = "번호없음"  # 초성으로 찾으면 전화 칸에서 맞는다
    desk.order("시험손님전화글", "2026-12-09", parties={"customer": {"name": "시험손님전화글", "phone": phone}},
               columns={"phone": phone})
    bare = desk.order("시험손님빈봉인", "2026-12-09", construction_fail_history=[
        {"id": "f1", "reason": "site_issue", "failed_at": "2026-12-09T03:00:00", "failed_by": INSTALLER}])
    desk.db.add(models.OrderConstructionAttempt(
        order_id=bare, legacy_seq=1, status="REWORKED", fail_reason="site_issue", evidence=None,
        started_at=datetime(2026, 12, 9, 1, 0)))
    desk.db.commit()
    for name, day in (("시험손님담당다름", "2026-12-15"), ("시험손님담당다름둘", "2026-12-03")):  # 두 시각의 '이번 주'
        desk.order(name, day, "AS_RECEIVED", shipment={"construction_workers": [INSTALLER]}, parties={
            "customer": {"name": name}, "manager": {"name": "시험담당"}})  # 표의 담당은 시험영업 — 주간 수와 목록이 갈린다
    lines = [{"uid": SECOND, "name": "화장대"}]
    desk.order("시험손님옛재시공", "2026-12-02", items=split_items("2026-12-02", "2026-12-02"), remake={"cycles": [
        "글", {"no": 1, "status": "CLOSED", "opened_at": "글", "items": lines},
        {"no": 2, "status": "CLOSED", "opened_at": "2026-12-02T02:00:00", "opened_by": INSTALLER, "items": lines, "reason": "make",
         "visit": {"date": "2026-12-11"}, "closed_at": "2026-12-11T06:00:00 "}]})  # 끝에 빈칸이 붙은 시각


def seed(ctx: Any) -> None:
    """계정을 채우고 완료 화면의 갈래마다 주문을 만든다."""
    people.finish(ctx)
    _use_temp_uploads()
    _match_postgres_indexes(ctx.db_session)
    desk = Desk(ctx)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    os.environ["FOMS_REMAKE_ENABLED"] = "1"  # 끈 쪽을 볼 때도 자료는 같게 만든다
    with _numbered_uuids():
        for part in (seed_crowd, seed_days, seed_people, seed_money, seed_photos, seed_visits, seed_remakes,
                     completion_as.seed_as, seed_leftovers):
            part(desk)
    os.environ["FOMS_REMAKE_ENABLED"] = ENV["FOMS_REMAKE_ENABLED"]
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print("SEEDED completion " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
