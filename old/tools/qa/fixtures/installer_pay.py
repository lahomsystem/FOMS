"""설치 시공비 화면의 준비물. 지난달과 이번 달에는 기사님 15명을, 그 앞 넉 달에는 셈이 갈리는 장면을 넣는다.

화면은 처음에 지난달을 연다. 그래서 두 달(`MONTHS`)을 함께 심고, 두 달 모두 '확인 필요' 줄을 남긴다.
기사님 '마루' 에게는 문의를 두 건(기다림 · 답 끝) 붙인다. 알림이 나가지 않게 DB 에 바로 넣는다.

앞 넉 달(`2026-07` ~ `2026-10`):
- 07: 마감만 했다. 그 뒤에 주문이 바뀌어 '달라졌습니다' 알림이 뜬다.
- 08: 돈까지 드렸다. 그 뒤에 주문이 바뀌어 다음 달에 조정 줄이 생긴다. 한 분은 합계가 0원보다 작아 그다음 달로 넘어간다.
- 09: 확인할 것이 없어 바로 마감할 수 있다.
- 10: 자수 0 · 빈 시공자 · 분류 못 찾음 · 크기 품목 · 재시공 · AS · 함께 시공 · 가불 · 운임이 한 줄씩 있다.

로그인 이름표: admin · accounting · installer(마루) · installer2(나래) · unlinked(기사님 줄에 안 붙은 시공팀 직원) · sales · partner(협력사).
실행: python -m tools.qa.fixtures.installer_pay --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from importlib import import_module
from importlib.util import find_spec
from typing import Any

from tools.qa.fixtures import serve

MONTHS = ("2026-11", "2026-12")
WORKERS = ["마루", "나래", "보람", "아름", "다솜", "하늘", "새봄", "가람", "누리", "소담",
           "이든", "한결", "도담", "라온", "슬기"]
TAX = ("WITHHOLD_3_3", "VAT_10", "WITHHOLD_3_3", "NONE")
NEW_CODE = "foms.areas.crew_pay"
OLD_CODE = "foms.services.installer_pay"
REGION_WORKER = "다래"      # 지역 운임표로 받는 분. 지난달 · 이번 달에는 일이 없다
AS_WORKER = "다온"          # AS 전담 기사님
ORIGIN = {"address": "시험도 본사길 1", "lat": 37.5, "lng": 127.0}
#: 재시공 스위치는 켜 둔다. 끈 채로 볼 때는 띄우는 쪽에서 0 을 준다.
ENV = {"FOMS_REMAKE_ENABLED": os.environ.get("FOMS_REMAKE_ENABLED", "1")}
LOGINS = {
    "installer": {"username": "qa_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": WORKERS[0]},
    "accounting": {"username": "qa_accounting", "role": "STAFF", "team": "ACCOUNTING", "name": "회계담당"},
    "installer2": {"username": "qa_installer2", "role": "STAFF", "team": "CONSTRUCTION", "name": WORKERS[1]},
    "unlinked": {"username": "qa_unlinked", "role": "STAFF", "team": "CONSTRUCTION", "name": "시험시공"},
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "시험영업"},
    "partner": {"username": "qa_partner", "role": "STAFF", "team": None, "name": "시험협력직원"},
}
RATES = {"rates": {"붙박이장": 11_000, "하프장": 13_000},
         "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 40_000}]}
EXTRAS = [{"key": "ladder", "label": "사다리차", "unit_price": 30_000},
          {"key": "etc", "label": "기타", "free_amount": True}]
SIZED = {"gongtle_1500": 90_000, "gongtle_extra": 10_000, "fridge_reform_2300": 100_000, "fridge_reform_2600": 120_000,
         "fridge_reform_3000": 140_000, "move_8": 80_000, "move_13": 130_000, "homebar_small": 50_000}
#: 단가표는 셋이다. 앞 넉 달에만 크기 품목 값과 짧은 운임 규칙을 두어 지난달 · 이번 달 금액은 그대로 둔다.
PRICES = [
    {"effective_date": "2026-01-01", **RATES, "extras": EXTRAS},
    {"effective_date": "2026-07-01", "rates": {**RATES["rates"], "주문가구": 12_000}, "as_items": RATES["as_items"],
     "extras": EXTRAS + [{"key": key, "label": key, "unit_price": price} for key, price in SIZED.items()],
     "freight": {"free_km": 30, "base": 20_000, "step_km": 10, "step_pay": 5_000, "round_up_km": 5}},
    {"effective_date": "2026-11-01", **RATES, "extras": EXTRAS},
]
RULES = [("냉장고장리폼", "냉장고장 리폼"), ("공틀", "공틀도어"), ("이전", "이전 시공"), ("붙박이", "붙박이장"),
         ("하프", "하프장"), ("홈바", "주문가구")]


class Reading:
    """지난달 · 이번 달 주문의 거리. 모두 12km 라 운임이 없다."""

    meters, source, reason, previous_m, last_error = 12_000, "MEMORY", "", None, None


class RouteFinder:
    """지도 대신 쓰는 길 찾기. 위도로 답을 가른다."""

    def calculate_route(self, _lat: float, _lng: float, lat: float, *_rest: Any, **_named: Any) -> dict[str, Any]:
        """36도는 길 없음, 35도는 잠시 안 됨, 그 밖은 45km 를 돌려준다."""
        if int(lat) == 36:
            return {"status": "error", "failure_kind": "NO_ROUTE", "message": "길이 없습니다"}
        if int(lat) == 35:
            return {"status": "error", "failure_kind": "TRANSIENT", "message": "잠시 뒤 다시 해 주세요"}
        return {"status": "success", "distance_m": 45_000}


def code(*names: str) -> list[Any]:
    """옛 모듈과 새 모듈 가운데 지금 나무에 있는 것. 옛 판 나무에는 새 모듈이 없다."""
    def there(name: str) -> bool:
        try:
            return find_spec(name) is not None
        except ModuleNotFoundError:
            return False
    return [import_module(name) for name in names if there(name)]


def stand_in() -> None:
    """바깥으로 나가는 읽기(출고 설정 · 거리 · 지도)를 옛 모듈과 새 모듈에서 함께 가짜로 바꾼다."""
    def reader(real: Any) -> Any:
        def read(db_: Any, orders: Any, origin_key: Any) -> dict[int, Any]:
            orders = list(orders)
            scenes = [o for o in orders if not str(o.address or "").startswith("서울 어딘가")]
            return {**{o.id: Reading() for o in orders}, **(real(db_, scenes, origin_key) if scenes else {})}
        return read

    for mv in code(f"{OLD_CODE}.month_view", f"{NEW_CODE}.service.month_view"):
        mv._default_shipment_settings = lambda: {"construction_workers": [*WORKERS, REGION_WORKER],
                                                 "as_technicians": [AS_WORKER]}
        mv._default_distance_reader = reader(mv._default_distance_reader)
    for api in code("foms.api.installer_pay.settings_api", f"{NEW_CODE}.routes.settings"):
        api._route_converter = RouteFinder
        api._geocode = lambda address: (None, None) if "없는" in address else (37.5, 127.0)


def seed(ctx: Any) -> None:
    """설정 · 기사님 · 주문(확인 필요 줄 포함)을 심고 바깥으로 나가는 읽기를 가짜로 바꾼다."""
    from models import Order

    db = ctx.db_session
    stand_in()
    accounts = {WORKERS[0]: ctx.users["installer"].id, WORKERS[1]: ctx.users["installer2"].id}
    workers = [{"name": w, "aliases": [], "tax_type": TAX[i % len(TAX)], "user_id": accounts.get(w)}
               for i, w in enumerate(WORKERS)]
    workers.append({"name": REGION_WORKER, "aliases": ["다래기사"], "tax_type": "NONE", "user_id": None,
                    "freight_regions": [{"region": "가온시", "amount": 25_000}]})
    settings = {
        "phone_level": "all",   # 처음 값은 안 보임이라 폰 화면을 보려고 켜 둔다
        "price_versions": PRICES,
        "category_rules": [{"contains": word, "category": category} for word, category in RULES],
        "workers": workers,
        "origin": ORIGIN,
    }
    saver = code(f"{OLD_CODE}.settings", f"{NEW_CODE}.service.settings")[0]
    saver.save_settings(db, settings, base_version=0, actor_user_id=ctx.user.id)
    db.commit()

    n = 0
    for month in MONTHS:
        for day in range(1, 11):
            for wi, worker in enumerate(WORKERS):
                if (day + wi) % 3 == 0:
                    continue
                n += 1
                # 7번째마다 '시공비 아님'(철거) 품목을 넣어 확인 필요 줄을 만든다.
                product = "철거비" if n % 7 == 0 else ("붙박이장" if n % 2 else "하프장 수납")
                sd = {"items": [{"product_name": product, "spec_width": str(1800 + 300 * (n % 5))}],
                      "schedule": {"construction": {"date": f"{month}-{day:02d}"}},
                      "shipment": {"construction_workers": [worker]}}
                db.add(Order(received_date="2026-11-20", customer_name=f"시험손님{n}", phone="010-0000-0000",
                             address=f"서울 어딘가 {n}", product=product, status="COMPLETED",
                             is_erp_order=True, structured_data=sd))
    db.commit()
    _seed_phone(ctx)
    _seed_inquiries(ctx)
    scenes = Scenes(ctx).add() if code(NEW_CODE) else {}   # 시안 비교가 띄우는 옛 판 나무에는 장면을 넣지 않는다
    named = " ".join(f"{name}={number}" for name, number in scenes.items())
    print(f"SEEDED orders={n} {named}".rstrip(), flush=True)


def _seed_phone(ctx: Any) -> None:
    """기사님 '마루' 의 가짜 전화번호 하나 — 계정 연결 행으로(회계 화면의 [기사님께 전화] 단추 확인용)."""
    from models import InstallationWorker

    ctx.db_session.add(InstallationWorker(external_worker_id="QA-MARU", display_name=WORKERS[0], phone="010-0000-0000",
                                          user_id=ctx.users["installer"].id))
    ctx.db_session.commit()


def _seed_inquiries(ctx: Any) -> None:
    """기사님 '마루' 의 문의 둘 — 기다림 하나 · 회계가 답한 것 하나(DB 에 바로 넣는다).

    시안 비교 시험은 문의 표가 없던 옛 판 나무로도 이 준비물을 띄운다 — 그때는 문의를 넣지 않는다.
    """
    from foms.services.datetime_kst import now_utc_naive
    import models

    InstallerPayInquiry = getattr(models, "InstallerPayInquiry", None)
    if InstallerPayInquiry is None:
        return

    me, acct = ctx.users["installer"], ctx.users["accounting"]
    line = {"day": f"{MONTHS[0]}-02", "kind": "item", "order_id": None, "item_ref": "", "item_name": "붙박이장", "amount": 11_000}
    base = {"month": MONTHS[0], "worker_key": WORKERS[0], "user_id": me.id, "line_ref": line}
    ctx.db_session.add_all([
        InstallerPayInquiry(**base, reason="UNITS", message="자수가 3이 아니라 4 같습니다", status="OPEN"),
        InstallerPayInquiry(**base, reason="MATE", message="같이 간 사람이 빠졌습니다", status="DONE",
                            answer="확인해서 고쳤습니다", answered_by=acct.id, answered_at=now_utc_naive()),
    ])
    ctx.db_session.commit()


def product(name: str, width: Any = 3000, **more: Any) -> dict[str, Any]:
    """품목 하나. 가로 300mm 가 한 자다."""
    return {"product_name": name, "spec_width": "" if width is None else str(width), **more}


def as_case(day: str, **more: Any) -> dict[str, Any]:
    """AS 한 건. `day` 가 방문일이다."""
    return {"cycle_id": "as1", "transitions": [{"command": "AS_SCHEDULE", "payload": {"visit_date": day}}], **more}


def remake(day: str, workers: list[str], first: tuple[str, str], pay: dict[str, Any], status: str) -> dict[str, Any]:
    """재시공 한 건. `day` 가 비면 다시 갈 날을 아직 안 정한 것이다."""
    cycle = {"cycle_id": "re1", "no": 1, "status": status, "items": [{"uid": "a", "name": "붙박이장"}],
             "first_installers": {"day": first[0], "workers": [first[1]]}, "reason": "make",
             "visit": {"date": day, "workers": workers} if day else {}, "pay": pay}
    return {"current_cycle_id": "re1", "cycles": [cycle]}


class Scenes:
    """앞 넉 달의 장면. 주문은 DB 에, 회계가 손으로 넣는 것과 마감은 저장 주소로 넣는다."""

    def __init__(self, ctx: Any) -> None:
        self.ctx, self.db, self.ids = ctx, ctx.db_session, {}
        self.admin = {"id": ctx.user.id, "username": ctx.user.username}

    def order(self, name: str, day: str, workers: list[str], items: list[dict[str, Any]], *, address: str = "",
              place: tuple[float, float] = (37.6, 127.1), status: str = "COMPLETED", sd: dict[str, Any] | None = None,
              **columns: Any) -> Any:
        """주문 하나를 넣고 번호를 이름으로 적어 둔다."""
        from foms.services.geocode_helpers import compute_address_hash
        from models import Order

        address = address or f"시험도 {name}길 1"
        data = {"items": items, "schedule": {"construction": {"date": day}}, "shipment": {"construction_workers": workers}}
        for key, value in (sd or {}).items():
            data[key] = {**data[key], **value} if isinstance(data.get(key), dict) else value
        row = Order(received_date="2026-07-01", customer_name=f"시험손님 {name}", phone="010-0000-0000", address=address,
                    product=items[0]["product_name"], status=status, is_erp_order=True, structured_data=data,
                    address_hash=compute_address_hash(address), geocode_status="success", lat=place[0], lng=place[1],
                    **columns)
        self.db.add(row)
        self.db.flush()
        self.ids[name] = row.id
        return row

    def distance(self, name: str, **columns: Any) -> None:
        """주문 주소의 거리 기억 한 줄."""
        from models import InstallerPayDistance, Order

        self.db.add(InstallerPayDistance(origin_key=self.origin_key, address_hash=self.db.get(Order, self.ids[name]).address_hash,
                                         **columns))

    @property
    def origin_key(self) -> str:
        """본사 자리의 열쇠."""
        module = code(f"{OLD_CODE}.distance", f"{NEW_CODE}.service.distance")[0]
        return module.origin_key_for(ORIGIN["lat"], ORIGIN["lng"])

    def add(self) -> dict[str, int]:
        """장면을 모두 넣고 주문 이름 → 번호를 돌려준다."""
        self.partner()
        self.closed_months()
        self.open_month()
        self.odd_items()
        self.visits()
        self.freight()
        self.db.commit()
        guard = self.ctx.flask_app.config.get("WRITE_GUARD_ENABLED")
        self.ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False   # 심는 동안만 끈다
        try:
            self.by_hand()
            self.close()
        finally:
            self.ctx.flask_app.config["WRITE_GUARD_ENABLED"] = guard
        self.change_after_close()
        self.db.add_all([self.ctx.user, *self.ctx.users.values()])   # 저장 주소가 끝나며 떼어 놓은 계정을 다시 붙인다
        return self.ids

    def partner(self) -> None:
        """협력사 계정과 그 협력사의 주문 한 건."""
        from models import PartnerOrg

        org = PartnerOrg(name="시험협력사")
        self.db.add(org)
        self.db.flush()
        user = self.ctx.users["partner"]
        user.role, user.partner_org_id = "PARTNER", org.id

    def closed_months(self) -> None:
        """마감할 두 달. 거리는 모두 12km 다."""
        for name, day, worker, width in (
                ("칠월하나", "2026-07-03", "다솜", 3000), ("칠월둘", "2026-07-04", "하늘", 2400),
                ("팔월마루", "2026-08-03", "마루", 3000), ("팔월나래", "2026-08-04", "나래", 3600),
                ("팔월보람", "2026-08-05", "보람", 2700), ("팔월아름", "2026-08-06", "아름", 3000)):
            self.order(name, day, [worker], [product("붙박이장", width)])
            self.distance(name, distance_m=12_000)

    def open_month(self) -> None:
        """확인할 것이 없는 달. 보람은 다섯 자를 못 채워 하루 최소 자수로 채운다."""
        for name, day, worker, width in (("구월마루", "2026-09-02", "마루", 3000), ("구월나래", "2026-09-03", "나래", 2400),
                                         ("구월보람", "2026-09-04", "보람", 900), ("구월마루둘", "2026-09-05", "마루", 1800)):
            self.order(name, day, [worker], [product("하프장 수납" if worker == "나래" else "붙박이장", width)])
            self.distance(name, distance_m=34_000)

    def odd_items(self) -> None:
        """자수 0 · 빈 시공자 · 분류 못 찾음 · 크기 품목 · 함께 시공."""
        for name, day, workers, items in (
                ("자수없음", "2026-10-02", ["마루"], [product("붙박이장", None)]),
                ("시공자없음", "2026-10-03", [], [product("붙박이장")]),
                ("분류없음", "2026-10-02", ["나래"], [product("맞춤선반")]),
                ("공틀", "2026-10-03", ["나래"], [product("공틀도어", 2100)]),
                ("리폼", "2026-10-04", ["나래"], [product("냉장고장 리폼", 2500)]),
                ("이전", "2026-10-05", ["나래"], [product("이전 설치", 3000)]),
                ("홈바", "2026-10-06", ["나래"], [product("홈바 수납", 900)]),
                ("크기모름", "2026-10-07", ["나래"], [product("공틀도어", None)]),
                ("함께", "2026-10-05", ["이든", "한결"], [product("붙박이장", 3600), product("하프장 수납", 2400)]),
                ("채움", "2026-10-05", ["슬기"], [product("붙박이장", 900)]),
                ("낮은장", "2026-10-06", ["슬기"], [product("붙박이장", 2400, spec_height="1400")])):
            self.order(name, day, workers, items)
            self.distance(name, distance_m=12_000)

    def visits(self) -> None:
        """재시공(절반 · 금액 안 정함 · 날 안 정함)과 AS(전담 · 확인 전 · 확정 · 방문 없이 끝남 · 시공 잘못)."""
        first = ("2026-10-02", "보람")
        for name, visit, pay, status in (("재시공절반", "2026-10-12", {"amount": 55_000}, "CLOSED"),
                                         ("재시공미정", "2026-10-13", {}, "RECEIVED"), ("재시공접수", "", {}, "RECEIVED")):
            self.order(name, first[0], ["보람"], [product("붙박이장", uid="a")],
                       sd={"remake": remake(visit, ["보람"] if visit else [], first, pay, status)},
                       remake_status=None if status == "CLOSED" else status)
            self.distance(name, distance_m=12_000)
        for name, day, worker, more in (
                ("전담", "2026-10-07", AS_WORKER, {}), ("에이에스", "2026-10-08", "누리", {}),
                ("확정", "2026-10-09", "가람", {}), ("방문없음", "2026-10-10", "소담", {"no_visit": {"reason": "전화로 끝"}}),
                ("시공잘못", "2026-10-12", "새봄", {"installer_fault": {"value": True}}),
                ("유상", "2026-10-13", AS_WORKER, {"billing_snapshot": {"type": "paid", "amount": 80_000}})):
            shipment = {"main_installers": ["새봄"], "as_content": "문이 안 닫힘"}
            if "billing_snapshot" in more:
                shipment["as_billing"] = more["billing_snapshot"]
            self.order(name, "2026-06-10", [worker], [product("붙박이장")], status="AS_RECEIVED",
                       sd={"schedule": {"as_visit": {"date": day}}, "shipment": shipment,
                           "as_lifecycle": {"current_cycle_id": "as1", "cycles": [as_case(day, **more)]}})
            self.distance(name, distance_m=12_000)

    def freight(self) -> None:
        """운임: 거리 · 지역 · 직접 넣은 거리 · 못 잰 거리."""
        for name, day, worker, place in (
                ("먼곳", "2026-10-01", "마루", 37.6), ("지역", "2026-10-05", REGION_WORKER, 37.6),
                ("지역밖", "2026-10-06", REGION_WORKER, 37.6), ("직접", "2026-10-05", "도담", 37.6),
                ("길없음", "2026-10-06", "라온", 36.1), ("못잼", "2026-10-07", "라온", 37.6), ("잠시안됨", "2026-10-08", "라온", 35.1)):
            self.order(name, day, [worker], [product("붙박이장")], place=(place, 127.1),
                       address="시험도 가온시 지역길 1" if name == "지역" else "")
        self.distance("먼곳", distance_m=62_400)
        self.distance("직접", distance_m=20_000, status="MANUAL", manual_km=48, manual_reason="배로 가는 길")
        self.distance("길없음", status="ROUTE_FAIL", attempts=3, last_error="길이 없습니다", prev_distance_m=51_000)

    def by_hand(self) -> None:
        """회계가 넣는 줄: 추가 금액 · 자수 고침 · AS 확정 · 가불 · 넣음 표시 · 직접 넣는 줄."""
        far, fixed = self.ids["먼곳"], self.ids["확정"]
        self.save("post", "entries", {"kind": "EXTRA", "work_date": "2026-10-01", "worker_name": "마루", "order_id": far,
                                      "extra_key": "ladder", "qty": 1, "unit_price": 30_000, "reason": "5층"})
        self.save("post", "entries", {"kind": "OVERRIDE", "override_target": "FREIGHT", "override_mode": "AMOUNT",
                                      "work_date": "2026-10-05", "worker_name": "도담", "amount": 45_000,
                                      "auto_amount": 30_000, "reason": "배 값을 더함"})
        self.save("post", "entries", {"kind": "AS_VISIT", "work_date": "2026-10-09", "worker_name": "가람",
                                      "slot_worker": "가람", "order_id": fixed, "as_item_key": "as_basic"})
        self.save("post", "entries", {"kind": "ADVANCE", "work_date": "2026-10-15", "worker_name": "마루",
                                      "amount": 200_000, "reason": "먼저 드림"})
        self.save("post", "ticks", {"work_date": "2026-10-01", "worker_name": "마루", "order_id": far, "item_ref": "idx:0",
                                    "snapshot": {"item_name": "붙박이장", "units": 10, "amount": 110_000}})
        for item, amount in (("손잡이 교체", 35_000), ("경첩 교체", 12_000)):
            self.save("post", "manual-lines", {"work_date": "2026-10-08", "worker_name": "나래", "units": 0,
                                               "order_id": self.ids["홈바"], "item_name": item,
                                               "work_amount": amount, "freight_amount": 0})

    def close(self) -> None:
        """07 은 마감까지, 08 은 돈 드림까지 한다. 09 는 보람만 확인을 끝낸다."""
        for month in ("2026-07", "2026-08"):
            for person in self.save("get", f"month?month={month}")["people"]:
                self.check(month, person)
            self.save("post", "closings", {"month": month})
        for person in self.save("get", "month?month=2026-08")["people"]:
            self.save("post", f"statements/{person['statement_id']}/paid", {})
        self.check("2026-09", next(p for p in self.save("get", "month?month=2026-09")["people"] if p["worker"] == "보람"))

    def check(self, month: str, person: dict[str, Any]) -> None:
        """한 분을 '확인 끝' 으로 바꾼다."""
        self.save("put", "checks", {"month": month, "worker_key": person["worker_key"], "checked": True,
                                    "fingerprint": person["fingerprint"]})

    def change_after_close(self) -> None:
        """마감 뒤에 바뀐 주문. 아름은 받을 것이 없어 0원보다 작은 합계가 다음 달로 넘어간다."""
        import copy

        from models import Order

        for name, width in (("칠월하나", 3600), ("팔월마루", 3900), ("팔월나래", 3000)):
            row = self.db.get(Order, self.ids[name])
            data = copy.deepcopy(row.structured_data)
            data["items"][0]["spec_width"] = str(width)
            row.structured_data = data
        self.db.get(Order, self.ids["팔월아름"]).status = "CANCELLED"
        self.db.commit()

    def save(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        """시공비 주소를 관리자로 부르고 답의 `data` 를 돌려준다."""
        client = self.ctx.flask_app.test_client()
        with client.session_transaction() as session:
            session.update(user_id=self.admin["id"], username=self.admin["username"], role="ADMIN")
        answer = getattr(client, method)(f"/api/installer-pay/{path}", json=body)
        assert answer.status_code in (200, 201), (method, path, body, answer.get_data(as_text=True))
        return answer.get_json()["data"]


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
