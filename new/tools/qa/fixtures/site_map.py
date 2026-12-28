"""지도(`/map_view` 와 그 자료 주소) 비교용 준비물 — 지도가 나누는 갈래마다 주문 하나.

주문 번호를 정해서 심는다. 주소 목록(`tools/qa/urls/site_map_*.txt`)이 그 번호를 쓴다.
    11번대 실측(날짜 · 좌표 · 겹친 자리 · 담당)   31번대 실측에서 빠지는 주문   51번대 AS 미완료   71번대 출고
날짜는 비교 시각 2026-12-16 14:00 에 맞춰 골랐다. 주소 변환기는 바깥에 묻지 않는 가짜로 바꾼다.
실행: python -m tools.qa.fixtures.site_map --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import people, serve
from tools.qa.fixtures.completion import Desk, item_uid

LOGINS = {**people.LOGINS,
          "measurer": {"username": "qa_measurer", "role": "STAFF", "team": "MEASURE", "name": "시험실측"}}
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local"}

SALES, FREELANCER, MEASURER = (LOGINS[who]["name"] for who in ("sales", "freelancer", "measurer"))
DAY, NEXT_DAY = "2026-12-16", "2026-12-17"
#: 막 맡긴 때와, 다시 맡겨도 되는 때(하루가 지났다). DB 에는 세계 표준시로 적는다.
JUST_NOW, LONG_AGO = datetime.datetime(2026, 12, 16, 4, 50), datetime.datetime(2026, 12, 10, 1, 0)
NOWHERE = {"lat": None, "lng": None}


class FakeConverter:
    """바깥에 묻지 않는 주소 변환기. 길 찾기는 출발지 위도로 답을 가른다."""

    def convert_address_with_reason(self, address: str) -> tuple:
        """'없는' 이 든 주소는 못 찾고, 나머지는 모두 같은 자리로 답한다."""
        if "없는" in address:
            return None, None, "주소를 찾을 수 없음", "permanent"
        return 37.51, 127.02, "성공", None

    def convert_address(self, address: str) -> tuple:
        return self.convert_address_with_reason(address)[:3]

    def calculate_route(self, start_lat: float, start_lng: float, end_lat: float, end_lng: float) -> dict:
        """위도 1 은 길이 없는 곳, 2 는 바깥 길 찾기가 고장 난 것이다."""
        if start_lat == 1:
            return {"status": "error", "message": "경로를 찾을 수 없습니다.", "failure_kind": "no_route"}
        if start_lat == 2:
            raise RuntimeError("길 찾기 고장")
        return {"status": "success", "distance_km": 12.3, "distance_m": 12345, "duration_min": 34, "toll": 1500,
                "route_coords": [[start_lat, start_lng], [end_lat, end_lng]],
                "summary": {"distance_text": "12.3km", "duration_text": "34분", "toll_text": "1,500원"}}


def _use_fake_converter() -> None:
    import foms.api.erp_map as erp_map
    import foms.services.common.address_converter as address_converter

    address_converter.FOMSAddressConverter = FakeConverter
    erp_map._converter_instance = FakeConverter()


def _place(lat: float, lng: float) -> dict:
    return {"lat": lat, "lng": lng, "geocode_status": "success", "geocoded_at": LONG_AGO}


def _measure(desk: Desk, number: int, name: str, *, day: Any = DAY, stage: str = "MEASURE", manager: str = SALES,
             columns: dict | None = None, **more: Any) -> None:
    """실측 주문 하나."""
    parts = {"parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": manager}},
             "site": {"address_full": f"서울 시험로 {number}"},
             "schedule": {"measurement": {"date": day, "time": "14:00"}, "construction": {"date": "2026-12-30"}}}
    desk.order(name, None, stage, columns={
        "id": number, "address": f"서울 시험로 {number}", "measurement_date": day, "measurement_time": "14:00",
        "manager_name": manager, **_place(37.5 + number / 1000, 127 + number / 1000), **(columns or {})},
        **{**parts, **more})


def seed_measure(desk: Desk) -> None:
    """실측 지도의 핀: 겹친 자리 · 겹친 주소 · 담당 색 · 좌표가 없는 까닭 · 날짜를 적는 꼴."""
    spot = _place(37.5665, 126.978)
    _measure(desk, 11, "시험손님겹침하나", columns={**spot, "notes": "문 앞 <b>공사</b> & '확인'"})
    _measure(desk, 12, "시험손님겹침둘", columns=spot, manager=MEASURER)
    _measure(desk, 13, "시험손님주소겹침", site={"address_full": "서울 시험로 14"})
    _measure(desk, 14, "시험손님주소겹침짝", manager=FREELANCER)
    _measure(desk, 15, "시험손님기본주소", site={"address_main": " 서울 시험로 15 ", "address_detail": "101호"})
    _measure(desk, 16, "시험손님상세없음", site={"address_full": "-", "address_main": "서울 시험로 16", "address_detail": "-"})
    _measure(desk, 17, "시험손님담당둘", parties={
        "customer": {"name": "시험손님담당둘"}, "manager": {"name": SALES, "names": [SALES, MEASURER]}})
    _measure(desk, 18, "시험손님품목셋", items=[{"uid": item_uid(n), "name": f"장{n}"} for n in (1, 2, 3)])
    _measure(desk, 19, "시험손님좌표없음", columns={**NOWHERE, "geocode_status": None, "geocoded_at": None})
    _measure(desk, 20, "시험손님찾는중", columns={**NOWHERE, "geocode_status": "pending", "geocoded_at": JUST_NOW})
    _measure(desk, 21, "시험손님찾다멈춤", columns={**NOWHERE, "geocode_status": "pending", "geocoded_at": LONG_AGO})
    _measure(desk, 22, "시험손님막실패", columns={**NOWHERE, "geocode_status": "failed", "geocoded_at": JUST_NOW})
    _measure(desk, 23, "시험손님옛실패", columns={**NOWHERE, "geocode_status": "failed", "geocoded_at": LONG_AGO})
    _measure(desk, 24, "시험손님없는주소", site={"address_full": "없는 주소 1"},
             columns={**NOWHERE, "address": "없는 주소 1", "geocode_status": "address_error", "geocoded_at": LONG_AGO})
    _measure(desk, 25, "시험손님주소줄표", site={"address_full": "-"},
             columns={**NOWHERE, "address": "-", "geocode_status": None, "geocoded_at": None})
    _measure(desk, 26, "시험손님점날짜", day="2026.12.16")
    _measure(desk, 27, "시험손님빗금날짜", day="2026/12/16", stage="MEASURED")
    _measure(desk, 28, "시험손님다음날", day=NEXT_DAY)
    _measure(desk, 29, "시험손님좌표만없음", day=NEXT_DAY, manager=MEASURER,
             columns={**NOWHERE, "geocode_status": None, "geocoded_at": None})


def seed_edges(desk: Desk) -> None:
    """지방 · 자가 실측 · 지운 주문 · 접수 화면을 거치지 않은 옛 주문 · 아직 도면인 주문."""
    done = {"is_self_measurement": True, "measurement_completed": True, "regional_sales_order_upload": True,
            "regional_blueprint_sent": True, "regional_order_upload": True}
    _measure(desk, 31, "시험손님지방", columns={"is_regional": True})
    _measure(desk, 32, "시험손님자가실측", stage="SELF_MEASUREMENT", columns={"is_self_measurement": True})
    _measure(desk, 33, "시험손님자가끝", columns=done)
    _measure(desk, 34, "시험손님지움", stage="DELETED")
    _measure(desk, 35, "시험손님옛주문", columns={"is_erp_order": False, "structured_data": None, "manager_name": None,
                                          "completion_date": "2026-12-20", "scheduled_date": "2026-12-18"})
    _measure(desk, 36, "시험손님도면", stage="DRAWING")
    _measure(desk, 37, "시험손님접수날", stage="RECEIVED", day=None, columns={"received_date": DAY})
    _measure(desk, 38, "{시험}손님%s아주긴이름", day="2026-12-18", items=[])


def _visit(desk: Desk, number: int, name: str, *, stage: str = "AS_RECEIVED", shipment: dict | None = None,
           visit: dict | None = None, columns: dict | None = None, **more: Any) -> None:
    """AS 주문 하나."""
    desk.order(name, None, stage, columns={
        "id": number, "address": f"서울 시험로 {number}", "as_received_date": "2026-12-01",
        **_place(37.4 + number / 1000, 126.9 + number / 1000), **(columns or {})},
        site={"address_full": f"서울 시험로 {number}"}, shipment=shipment or {},
        schedule={"as_visit": visit} if visit else {}, **more)


def seed_as(desk: Desk) -> None:
    """AS 지도의 칸(방문 확정 · 미결 · 아직 미정 · 유상 미확정)과 방문할 수 있는 요일 · 시간."""
    paid = {"as_billing": {"type": "paid", "confirmed": False}}
    log = {"as_log": [{"id": "l1", "type": "memo", "text": "<p>기사가 남긴 글 " + "가나다라 " * 20 + "</p>",
                       "at": "2026-12-10T10:00:00+09:00", "by": "시험기사"},
                      {"id": "l2", "type": "system", "text": "저절로 남은 글", "at": "2026-12-11T10:00:00+09:00"}]}
    long_text = "<p>문짝이<br>처집니다. " + "서랍이 걸립니다. " * 10 + "</p>"
    _visit(desk, 51, "시험손님방문확정", visit={"date": "2026-12-18"}, shipment={"as_content": long_text, **log})
    _visit(desk, 52, "시험손님방문지남", visit={"date": "2026-12-10"}, shipment={"as_billing": {"type": "free"}})
    _visit(desk, 53, "시험손님미결", shipment={"as_pending": True, "as_content": "짧은 내용"})
    _visit(desk, 54, "시험손님아직미정")
    _visit(desk, 55, "시험손님유상미확정", visit={"date": DAY}, shipment=paid)
    _visit(desk, 56, "시험손님주말오후", visit={"availability": {"days": "weekend", "time": "pm"}})
    _visit(desk, 57, "시험손님평일오전", visit={"availability": {"days": "weekday", "time": "am"}})
    _visit(desk, 58, "시험손님평일저녁", visit={"availability": {"days": "weekday", "time": "evening"}})
    _visit(desk, 59, "시험손님아무때나", visit={"availability": {"days": "any", "time": "any", "note": "3시 이후"}})
    _visit(desk, 60, "시험손님지방AS", columns={"is_regional": True})
    _visit(desk, 61, "시험손님AS좌표없음", columns={**NOWHERE, "geocode_status": None, "geocoded_at": None})
    _visit(desk, 62, "시험손님영업배달", shipment={"sales_delivery": True})
    _visit(desk, 63, "시험손님AS끝", stage="AS_COMPLETED", columns={"as_completed_date": "2026-12-12"})


def seed_ship(desk: Desk) -> None:
    """출고 지도: 그날 시공 · 그날 AS 방문 · 시공 시간을 적는 두 자리 · 좌표가 없는 집."""
    def ship(number: int, name: str, **more: Any) -> None:
        columns = {"id": number, "address": f"서울 시험로 {number}", **_place(37.3 + number / 1000, 127.1)}
        desk.order(name, "2026-12-24", "CONSTRUCTION", columns={**columns, **more.pop("columns", {})}, **more)

    ship(71, "시험손님출고하나")
    ship(72, "시험손님출고둘", shipment={"construction_time": "오후 2시"})
    ship(73, "시험손님출고좌표없음", columns={**NOWHERE, "geocode_status": None, "geocoded_at": None})
    ship(74, "시험손님출고시간없음", schedule={"construction": {"date": "2026-12-24"}})
    _visit(desk, 75, "시험손님출고AS", visit={"date": "2026-12-24"})


def seed(ctx: Any) -> None:
    """계정 · 실측 담당 설정 · 주문을 차례로 심는다."""
    from foms.services.erp_shipment_settings import save_erp_shipment_settings

    _use_fake_converter()
    people.finish(ctx)
    save_erp_shipment_settings({"measurement_manager": [SALES, MEASURER]})
    desk = Desk(ctx)
    for part in (seed_measure, seed_edges, seed_as, seed_ship):
        part(desk)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
