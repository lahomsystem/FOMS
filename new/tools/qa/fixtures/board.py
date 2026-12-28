"""현황판 · 통합 검색 · 과거 이력이 함께 쓰는 비교용 준비물. 한 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시험손님과입금` = 예약금이 출고가를 넘은 집). 이력과 검색에 쓰는 주문은 여기,
현황판의 달력 · 사람 · 캐시에 쓰는 자료는 `board_days.py` 에 있다. 비교 시각은 2026-12-16 14:00 과 2027-01-01 00:30.
주문 번호는 넣은 차례다. 주소 목록이 번호로 부르므로 새 주문은 맨 뒤에 더한다.
실행: python -m tools.qa.fixtures.board --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta
from typing import Any
from unittest import mock

from tools.qa.fixtures import board_days, people, serve

#: 여러 구역이 함께 쓰는 계정에 도면 · 출고 · 실측 팀 직원을 더한다.
LOGINS = {
    **people.LOGINS,
    "drawing": {"username": "qa_drawing", "role": "STAFF", "team": "DRAWING", "name": "시험도면"},
    "shipment": {"username": "qa_shipment", "role": "STAFF", "team": "SHIPMENT", "name": "시험출고"},
    "measure": {"username": "qa_measure", "role": "STAFF", "team": "MEASURE", "name": "시험실측"},
}

#: 휴대폰 화면을 켠다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local"}

SALES, INSTALLER = LOGINS["sales"]["name"], LOGINS["installer"]["name"]
#: 끝난 지 60일이 넘어 이력에서만 보이는 때.
LONG_AGO = datetime(2026, 3, 2, 10, 0)
#: 이력은 한 쪽에 50건이다. 세 쪽이 되게 넣는다.
CROWD = 120
STAGES = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED",
          "AS", "AS_RECEIVED", "AS_COMPLETED")


class Desk:
    """주문을 넣는 도우미."""

    def __init__(self, ctx: Any) -> None:
        self.app, self.db, self.admin, self.users = ctx.flask_app, ctx.db_session, ctx.user, ctx.users
        self.ids: dict[str, int] = {}

    def add(self, *rows: Any) -> None:
        self.db.add_all(rows)
        self.db.commit()

    def order(self, name: str, stage: str = "RECEIVED", day: str | None = None, *, at: datetime = datetime(2026, 12, 1, 9, 0),
              columns: dict | None = None, **more: Any) -> int:
        """주문 하나를 넣고 번호를 돌려준다. `at` 은 넣은 때와 단계를 바꾼 때, `more` 는 구조화 자료의 맨 위 칸."""
        import models

        phone = f"010-0000-{len(self.ids) + 1:04}"
        data = {
            "workflow": {"stage": stage, "stage_updated_at": at.isoformat()},
            "parties": {"customer": {"name": name, "phone": phone}, "manager": {"name": SALES}},
            "site": {"address_full": "서울 어딘가 1"},
            "schedule": {"construction": {"date": day, "time": "오전"}},
            "items": [{"product_name": "붙박이장", "price": 1_000_000}],
            **more,
        }
        values = {"received_date": f"{at:%Y-%m-%d}", "customer_name": name, "phone": phone, "address": "서울 어딘가 1",
                  "product": "붙박이장", "status": stage, "manager_name": SALES, "is_erp_order": True, "erp_stage_code": stage,
                  "erp_construction_date": day, "erp_stage_updated_at": at, "structured_updated_at": at, "created_at": at,
                  "structured_data": data, **(columns or {})}
        order = models.Order(**values)
        self.add(order)
        self.ids[name] = order.id
        return order.id


def seed_crowd(desk: Desk) -> None:
    """쪽을 넘길 만큼 많은 지난 주문."""
    for number in range(1, CROWD + 1):
        at = LONG_AGO + timedelta(days=number // 4, minutes=number)
        desk.order(f"시험손님무리{number:03}", "COMPLETED", f"{at:%Y-%m-%d}", at=at)


def seed_stages(desk: Desk) -> None:
    """단계마다 요즘 주문 하나와 지난 주문 하나."""
    for number, stage in enumerate(STAGES):
        desk.order(f"시험손님단계{stage}", stage, f"2026-12-{10 + number}")
        desk.order(f"시험지난단계{stage}", stage, f"2026-03-{10 + number}", at=LONG_AGO)
    desk.order("시험손님실측끝", "MEASURED", "2026-12-20")
    desk.order("시험손님지방실측끝", "REGIONAL_MEASURED", "2026-12-20")


def seed_money(desk: Desk) -> None:
    """돈과 날짜가 여러 꼴로 적힌 지난 주문. 이력 옆 창의 정산 요약이 갈린다."""
    def old(name: str, **more: Any) -> None:
        desk.order(name, "COMPLETED", "2026-03-10", at=LONG_AGO, **more)

    price = [{"product_name": "글로 적은 값", "price": "1,000,000"}]
    old("시험손님잔금", payment={"deposit": 300_000})
    old("시험손님과입금", payment={"deposit": 1_500_000})
    old("시험손님글금액", payment={"deposit": "20만 0000원"}, schedule={"construction": None})
    old("시험손님일정없음", payment={}, schedule=None, workflow=None)
    old("시험손님거저", items=[{"product_name": "거저 준 장", "price": 0}])
    old("시험손님글값", items=price, payment={"deposit": 100})
    old("시험손님값없음", items=[], payment={"deposit": 50_000})
    old("시험손님긴품목", items=[{
        "product_name": f"붙박이장 {n}", "quantity": n, "width": 2400 + n, "depth": 600, "height": 2300,
        "color": "흰색", "misc": "안방 벽" if n % 2 else "", "price": 500_000} for n in range(1, 5)])
    old("시험손님빈자료", columns={"structured_data": {}})
    old("시험손님자료없음", columns={"structured_data": None, "is_erp_order": False})
    old("시험손님<b>꺾쇠</b>&", payment={"deposit": 0})


def seed_words(desk: Desk) -> None:
    """찾는 말마다 걸리는 주문: 초성 · 전화 · 주소 · 지난 주문에만 있는 말."""
    def named(name: str, stage: str, at: datetime, phone: str, address: str) -> int:
        data = {"workflow": {"stage": stage}, "site": {"address_full": address}, "items": [{"product_name": "신발장"}],
                "parties": {"customer": {"name": name, "phone": phone}, "manager": {"name": "시험다른담당"}}}
        return desk.order(name, stage, None, at=at, columns={
            "phone": phone, "address": address, "manager_name": "시험다른담당", "product": "신발장", "structured_data": data})

    recent = datetime(2026, 12, 5, 9, 0)
    named("가나다시험", "DRAWING", recent, "010-0000-7788", "부산 바닷가 7")
    named("가나라시험", "CONSTRUCTION", recent, "01000009911", "부산 언덕길 8")
    named("하나뿐시험", "COMPLETED", LONG_AGO, "010-0000-6655", "제주 옛집 3")
    named("가나옛시험", "COMPLETED", LONG_AGO, "010-0000-4433", "제주 옛집 4")
    named("김시험", "RECEIVED", recent, "02-000-1234", "대전 새집 5")


def seed_owners(desk: Desk) -> None:
    """협력사 주문, 지운 주문, 프리랜서 주문, 담당이 빈 주문."""
    import models

    org = desk.users["partner"].partner_org_id
    for stage, at in (("CONSTRUCTION", datetime(2026, 12, 2, 9, 0)), ("COMPLETED", LONG_AGO)):
        desk.order(f"시험협력손님{stage}", stage, "2026-12-18", at=at, columns={"partner_org_id": org})
        mine = desk.order(f"시험프리손님{stage}", stage, "2026-12-18", at=at, columns={"manager_name": LOGINS["freelancer"]["name"]},
                          parties={"customer": {"name": f"시험프리손님{stage}", "phone": "010-0000-0000"},
                                   "manager": {"name": LOGINS["freelancer"]["name"]}})
        desk.add(models.OrderFreelancerLink(order_id=mine, user_id=desk.users["freelancer"].id, relation="CREATOR"))
        desk.order(f"시험지운손님{stage}", stage, "2026-12-18", at=at,
                   columns={"status": "DELETED", "deleted_at": "2026-12-03 10:00:00"})
    desk.order("시험손님담당없음", "RECEIVED", columns={"manager_name": None}, parties={"customer": {"name": "시험손님담당없음"}})
    pictured = desk.ids["시험손님긴품목"]
    desk.add(*(models.OrderAttachment(
        order_id=pictured, filename=f"photo_{n}.png", file_type="image", category=category, storage_key=f"orders/{pictured}/photo_{n}.png",
        file_size=100, created_at=LONG_AGO, item_index=item)
        for n, (category, item) in enumerate((("measurement", 0), ("measurement", 1), ("drawing", None), ("construction", None)))))


def _use_temp_uploads() -> None:
    """그림 파일이 저장소 폴더에 남지 않게 임시 폴더를 쓰게 한다."""
    import foms.services.storage as storage

    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-board-")
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게


def _hold_settings() -> None:
    """서버가 진짜 시계로 30초 · 60초 · 5분마다 다시 읽고 쓰는 것을 한 번만 하게 한다. 어느 요청에 걸리느냐에 따라 SQL 횟수가 달라진다."""
    from foms.services import context_processors
    from foms.services.common import menu_choice
    from foms.services.construction import as_tab_access

    menu_choice._TTL_SEC = as_tab_access._TTL_SEC = context_processors._ADMIN_SWITCH_USERS_TTL_SEC = 86400.0
    os.environ["FOMS_LAST_SEEN_TOUCH_SECONDS"] = "86400"


def _connect(server: Any) -> None:
    """화면 자료 캐시가 이 메모리 서버에 붙게 한다. 연결을 새로 맺는 길로 끼우므로 옛 코드와 새 코드 어느 쪽에서도 먹는다."""
    from foms.services.common import dashboard_cache

    server.ping = lambda: True
    dashboard_cache.reset_dashboard_cache_runtime_for_tests()
    with mock.patch("redis.Redis.from_url", return_value=server):
        dashboard_cache.get_dashboard_redis()


def _use_memory_cache(flask_app: Any) -> None:
    """`QA_BOARD_CACHE=1` 로 띄우면 화면 자료 캐시를 이 프로그램 메모리에 켠다. 같은 주소의 두 번째 답은 캐시에서 나온다.

    머리글 `X-QA-Empty-Cache` 가 온 요청은 캐시를 비우고 받는다. 비웠다는 표시로 같은 머리글을 돌려준다(`speed_pair.py`).
    """
    if os.environ.get("QA_BOARD_CACHE") != "1":
        return
    from tests.support.fragver_fake_redis import FakeRedis

    os.environ.update(REDIS_URL="redis://127.0.0.1:1/0", FOMS_DASHBOARD_MICRO_CACHE_ENABLED="1")
    _connect(FakeRedis())
    inner = flask_app.wsgi_app

    def wsgi(environ: dict[str, Any], start_response: Any) -> Any:
        if "HTTP_X_QA_EMPTY_CACHE" not in environ:
            return inner(environ, start_response)
        _connect(FakeRedis())
        return inner(environ, lambda status, heads, *rest: start_response(status, [*heads, ("X-QA-Empty-Cache", "1")], *rest))

    flask_app.wsgi_app = wsgi


def seed(ctx: Any) -> None:
    """계정을 채우고 갈래마다 주문을 만든다."""
    people.finish(ctx)
    _use_temp_uploads()
    desk = Desk(ctx)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    for part in (seed_crowd, seed_stages, seed_money, seed_words, seed_owners, *board_days.PARTS):
        part(desk)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    _hold_settings()
    _use_memory_cache(ctx.flask_app)
    print("SEEDED board " + " ".join(f"{name}={number}" for name, number in desk.ids.items() if "무리" not in name), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
