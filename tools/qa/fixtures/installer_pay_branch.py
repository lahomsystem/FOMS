"""설치 시공비 화면의 지사(협력사) 준비물. 실측비와 운영비용이 붙는 지사 한 곳과 다른 기사님 두 분을 넣는다.

- 2026-11: 거점 주소가 있는 달. 마감했다.
- 2026-12: 거점 주소가 빈 달. 먼 집 · 취소된 주문 · 거리를 못 잰 집 · 아직 안 간 집이 한 줄씩 있다. 화면에서 주소를 넣으면 거리가 채워진다.

이름 · 주소 · 금액은 모두 지어낸 값이다. 시계는 2026-12-16 으로 두고 본다.
로그인 이름표: admin · accounting · branch(지사).
실행: python -m tools.qa.fixtures.installer_pay_branch --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any

from tools.qa.fixtures import serve
from tools.qa.fixtures.installer_pay import NEW_CODE, OLD_CODE, ORIGIN, RouteFinder, Scenes, code

BRANCH = "한빛지사"
HUB = {"address": "꾸민시 거점로 1", "lat": 37.5, "lng": 127.5}
RULE = {"free_km": 80, "base": 20_000, "step_km": 10, "step_pay": 7_000}
FEE = 500_000
LOGINS = {
    "accounting": {"username": "qa_accounting", "role": "STAFF", "team": "ACCOUNTING", "name": "회계담당"},
    "branch": {"username": "qa_branch", "role": "STAFF", "team": "CONSTRUCTION", "name": BRANCH},
}
#: (이름, 실측일, 주소, 거점에서 잰 거리(m) · 못 재면 None, 상태)
MEASURES = (
    ("한가온", "2026-11-03", "가온시 바다로 12", 84_300, "MEASURE"), ("서나루", "2026-11-05", "나루시 해변로 8", 31_200, "MEASURE"),
    ("오나루", "2026-11-05", "나루시 공단로 40", 27_500, "MEASURE"), ("문언덕", "2026-11-17", "나루시 언덕로 21", 22_100, "MEASURE"),
    ("강바람", "2026-12-02", "나루시 바람길 7", 23_400, "MEASURE"), ("윤숲길", "2026-12-04", "가온시 숲길 19", 85_600, "MEASURE"),
    ("노별빛", "2026-12-04", "가온시 별빛로 3", 79_400, "MEASURE"), ("하산단", "2026-12-09", "구름시 산단로 28", 124_200, "MEASURE"),
    ("전호수", "2026-12-11", "하늘시 호수로 51", 96_300, "CANCELLED"), ("민새길", "2026-12-15", "솔빛군 새길 8", None, "MEASURE"),
    ("추꽃길", "2026-12-28", "마루시 꽃길 14", 36_100, "MEASURE"))
#: (이름, 시공일, 기사님, 주소, 품목, 가로, 본사에서 잰 거리(m))
JOBS = (
    ("한가온", "2026-11-13", BRANCH, "가온시 바다로 12", "붙박이장", 3450, 90_000), ("최포구", "2026-11-02", BRANCH, "나루시 포구로 11", "붙박이장", 3660, 12_000),
    ("오나루", "2026-11-14", BRANCH, "나루시 공단로 40", "하프장 수납", 2790, 12_000), ("이중산", "2026-11-04", "마루", "마루시 중산로 9", "붙박이장", 3300, 12_000),
    ("강바람", "2026-12-08", BRANCH, "나루시 바람길 7", "붙박이장", 3420, 12_000), ("고들꽃", "2026-12-10", BRANCH, "라온시 들꽃로 20", "하프장 수납", 3600, 12_000),
    ("윤숲길", "2026-12-14", BRANCH, "가온시 숲길 19", "붙박이장", 2160, 90_000), ("이중산", "2026-12-07", "마루", "마루시 중산로 9", "붙박이장", 3300, 12_000),
    ("박백양", "2026-12-08", "나래", "나루시 백양로 42", "하프장 수납", 2850, 12_000))


def stand_in() -> None:
    """바깥으로 나가는 읽기(출고 설정 · 거리 · 지도)를 옛 모듈과 새 모듈에서 함께 가짜로 바꾼다."""
    from foms.services import datetime_kst

    datetime_kst.get_today_kst = lambda: date(2026, 12, 16)
    hub_key = code(f"{OLD_CODE}.distance", f"{NEW_CODE}.service.distance")[0].origin_key_for(HUB["lat"], HUB["lng"])
    hub_km, job_km = {m[0]: m[3] for m in MEASURES}, {j[0]: j[6] for j in JOBS}

    def read(_db: Any, orders: Any, origin_key: Any) -> dict[int, Any]:
        meters = hub_km if origin_key == hub_key else job_km
        return {o.id: SimpleNamespace(meters=meters.get(o.customer_name), source="MEMORY", previous_m=None, last_error=None,
                                      reason="" if meters.get(o.customer_name) else "길을 찾지 못했습니다") for o in orders}

    for view in code(f"{OLD_CODE}.month_view", f"{NEW_CODE}.service.month_view"):
        view._default_shipment_settings = lambda: {"construction_workers": ["마루", "나래", BRANCH, "도담"], "as_technicians": []}
        view._default_distance_reader = read
    for api in code("foms.api.installer_pay.settings_api", f"{NEW_CODE}.routes.settings"):
        api._route_converter = RouteFinder
        api._geocode = lambda address: (None, None) if "없는" in address else (HUB["lat"], HUB["lng"])


def settings_of(account: int) -> dict[str, Any]:
    """설정 한 벌. 12월 기준만 거점 주소가 비어 있다."""
    empty = {"address": "", "lat": None, "lng": None}
    branch = {"measure": [{"from": "2026-11", "origin": HUB, **RULE}, {"from": "2026-12", "origin": empty, **RULE}],
              "monthly_fee": [{"from": "2026-11", "amount": FEE, "reason": "처음 정한 금액"}]}
    return {
        "phone_level": "all",
        "price_versions": [{"effective_date": "2026-01-01", "rates": {"붙박이장": 11_000, "하프장": 13_000},
                            "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 40_000}],
                            "extras": [{"key": "ladder", "label": "사다리차", "unit_price": 30_000}],
                            "freight": {"free_km": 80, "base": 30_000, "step_km": 10, "step_pay": 5_000, "round_up_km": 5}}],
        "category_rules": [{"contains": "붙박이", "category": "붙박이장"}, {"contains": "하프", "category": "하프장"}],
        "workers": [{"name": "마루", "aliases": [], "tax_type": "WITHHOLD_3_3", "user_id": None},
                    {"name": "나래", "aliases": [], "tax_type": "VAT_10", "user_id": None},
                    {"name": BRANCH, "aliases": [], "tax_type": "VAT_10", "user_id": account, "branch": branch}],
        "origin": ORIGIN,
    }


class BranchScenes(Scenes):
    """지사의 실측과 시공, 그리고 마감한 11월."""

    def add(self) -> dict[str, int]:
        """주문을 넣고 11월을 마감한다."""
        from models import OrderScheduleDate

        jobs = {(j[0], j[1][:7]): j for j in JOBS}
        for name, day, address, _km, status in MEASURES:
            job = jobs.pop((name, day[:7]), None)
            row = self.order(f"{name}{day}", job[1] if job else "", [job[2]] if job else [],
                             [{"product_name": job[4] if job else "붙박이장", "spec_width": str(job[5]) if job else ""}],
                             address=address, status=status, sd={"schedule": {"measurement": {"date": day}}, "parties": {"manager": {"name": BRANCH}}})
            row.customer_name, row.manager_name = name, BRANCH
            self.db.add(OrderScheduleDate(order_id=row.id, kind="measurement", date=day, source="beta_schedule"))
        for name, day, worker, address, item, width, _km in jobs.values():
            self.order(f"{name}{day}", day, [worker], [{"product_name": item, "spec_width": str(width)}], address=address).customer_name = name
        self.db.commit()
        config = self.ctx.flask_app.config
        guard, config["WRITE_GUARD_ENABLED"] = config.get("WRITE_GUARD_ENABLED"), False   # 심는 동안만 끈다
        try:
            for person in self.save("get", "month?month=2026-11")["people"]:
                self.check("2026-11", person)
            self.save("post", "closings", {"month": "2026-11"})
        finally:
            config["WRITE_GUARD_ENABLED"] = guard
        self.db.add_all([self.ctx.user, *self.ctx.users.values()])
        return self.ids


def seed(ctx: Any) -> None:
    """설정과 장면을 심는다."""
    stand_in()
    saver = code(f"{OLD_CODE}.settings", f"{NEW_CODE}.service.settings")[0]
    saver.save_settings(ctx.db_session, settings_of(ctx.users["branch"].id), base_version=0, actor_user_id=ctx.user.id)
    ctx.db_session.commit()
    print(f"SEEDED orders={len(BranchScenes(ctx).add())}", flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
