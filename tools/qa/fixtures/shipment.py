"""출고 구역(일정판 · 배정 · 추천 · 설정 · 쉬는 날)의 준비물. 이름 · 전화 · 주소는 모두 지어낸 것이다.

이 파일은 계정 · 출고 설정 · 로고 · 쉬는 날 신청을, `shipment_orders.py` 는 시공 주문을, `shipment_visits.py` 는
AS · 재시공 · 협력사 희망일을 넣는다. 저장 API 를 부르지 않고 DB 에 바로 넣어 알림이 나가지 않는다.
날짜는 비교 시각 2026-12-16(수요일) 14:00 에 맞췄다. 일부러 비워 둔 날은 2026-12-27 이다.
실행: python -m tools.qa.fixtures.shipment --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import importlib
import importlib.util
import uuid
from datetime import datetime
from itertools import count
from types import SimpleNamespace
from typing import Any

from tools.qa.fixtures import completion, people, serve, shipment_orders, shipment_visits
from tools.qa.fixtures.shipment_orders import (
    ENGINEER, HELPER, INSTALLER, OUTSOURCE_CREW, PARTNER_CREW, SECOND_INSTALLER,
)

LOGINS = {
    **people.LOGINS,
    "shipper": {"username": "qa_shipper", "role": "STAFF", "team": "SHIPMENT", "name": "시험출고"},
    "stranger": {"username": "qa_stranger", "role": "STAFF", "team": "CONSTRUCTION", "name": "시험명단밖"},
}
ENV = {**completion.ENV, "FOMS_SHIP_PHONE_V2_ENABLED": "1", "FOMS_SHIP_PHONE_V2_COHORT": "all"}


def _settings() -> dict[str, Any]:
    """출고 설정 한 벌."""
    crew = [(INSTALLER, 20, ["2026-12-18", "2026-12-26"]), (ENGINEER, 15, []), (HELPER, 10, ["2026-12-16"]),
            (SECOND_INSTALLER, 15, [])]
    return {
        "construction_time": ["오전", "오후", "종일"],
        "site_extra": ["엘리베이터 없음", "주차 어려움"],
        "drawing_managers": [{"name": "시험도면", "english_name": "Test", "phone": "010-0000-0002"}],
        "measurement_managers": [{"name": "시험실측", "phone": "010-0000-0003", "sort_order": 1}],
        "construction_workers": [{"name": name, "capacity": size, "off_dates": days, "phone": "010-0000-0004"}
                                 for name, size, days in crew],
        "as_technicians": [ENGINEER],
        "separate_installers": [{"name": PARTNER_CREW, "kind": "partner"}, {"name": OUTSOURCE_CREW, "kind": "outsource"}],
        "orderer_options": ["시험발주사", "시험발주사둘"],
    }


def seed_settings(ctx: Any) -> None:
    """출고 설정은 세 번째 판이다. 로고 목록은 비워 두어 처음 주는 세 줄이 보이게 한다."""
    import models
    from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY

    ctx.db_session.add(models.SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, version=3, setting_value=_settings()))
    ctx.db_session.commit()


def seed_dayoffs(ctx: Any) -> None:
    """쉬는 날 신청: 기다림 셋(하나는 그날 시공이 잡힘) · 받아 줌 · 돌려보냄 · 취소."""
    import models

    db, me, other = ctx.db_session, ctx.users["installer"], ctx.users["as_installer"]
    decided = {"decided_by_user_id": ctx.users["shipper"].id, "decided_at": datetime(2026, 12, 10, 1, 0)}
    rows = [
        (me, "WAITING", ["2026-12-30"], {"memo": "집안일"}),
        (other, "WAITING", ["2026-12-28", "2026-12-29"], {}),
        (other, "WAITING", ["2026-12-31"], {"memo": "병원"}),
        (me, "APPROVED", ["2026-12-18", "2026-12-26"], decided),
        (me, "REJECTED", ["2026-12-25"], {"reject_reason": "그날 시공이 많습니다", **decided}),
        (me, "CANCELED", ["2026-12-24"], {}),
    ]
    for hour, (user, status, days, more) in enumerate(rows):
        db.add(models.InstallerDayoffRequest(user_id=user.id, worker_name=user.name, status=status, dates=days,
                                             created_at=datetime(2026, 12, 9, hour, 0), **more))
        db.flush()
    db.commit()


def hand_token_to_installers(app: Any) -> None:
    """시공팀이 첫 화면을 열 때 저장에 쓸 확인 값을 함께 준다.

    시공팀은 첫 화면이 일정판으로 넘어간다. 견주기 도구는 첫 화면에서만 확인 값을 찾아, 이것이 없으면 시공팀의
    저장이 모두 막힌다. 브라우저는 넘어가라는 답의 본문을 그리지 않아 화면은 그대로다.
    """
    from flask import request
    from foms.services.request_write_guard import generate_csrf_token

    def add_token(response: Any) -> Any:
        if request.path == "/" and response.status_code == 302 and "/erp/shipment" in response.headers["Location"]:
            response.set_data(f'<meta name="csrf-token" content="{generate_csrf_token()}">')
        return response

    app.after_request_funcs.setdefault(None, []).append(add_token)


def number_new_logos() -> None:
    """새 로고의 번호를 1번부터 차례로 준다. 여덟 글자짜리 무작위 번호는 견주기 도구가 가리지 못한다."""
    numbers = count(1)
    stand_in = SimpleNamespace(uuid4=lambda: uuid.UUID(int=next(numbers) << 96))
    for name in ("foms.services.shipment.orderer_logos", "foms.areas.ship_setup.service.logos"):
        if importlib.util.find_spec(name):  # 옛 코드를 지운 뒤에는 새 것만 남는다
            importlib.import_module(name).uuid = stand_in


def seed(ctx: Any) -> None:
    """계정과 설정을 채우고 갈래마다 자료를 넣는다."""
    people.finish(ctx)
    completion._use_temp_uploads()
    completion._match_postgres_indexes(ctx.db_session)
    hand_token_to_installers(ctx.flask_app)
    number_new_logos()
    desk = completion.Desk(ctx)
    with completion._numbered_uuids():
        seed_settings(ctx)
        shipment_orders.seed(desk)
        shipment_visits.seed(desk)
        seed_dayoffs(ctx)
        shipment_orders.seed_busy_day(desk)
        ctx.db_session.commit()
    print("SEEDED shipment " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
