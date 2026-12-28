"""주문 화면 준비물. 옛 코드와 새 코드가 같은 자료에서 같은 답을 내는지 견줄 때 쓴다.

이름 있는 주문은 1번부터 `NAMED` 차례대로 들어간다. 주소 목록(`tools/qa/urls/order_*.txt`)이 번호를 그대로 쓰니
새 주문은 맨 뒤에만 더한다. 단계 바꾸기 주문은 번호를 못 박는다: 100 + 10 × 지금 단계 + 바꿀 단계(`PAIR_STAGES` 차례).
시각은 `NOW` 에 멈춘 채 심는다. 이름 · 전화 · 주소는 모두 지어낸 것이다.
출력 한 줄: `SEEDED orders <이름>=<주문 번호> …`.
실행: python -m tools.qa.fixtures.orders --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime as dt
import itertools
import json
import os
import uuid
from collections import defaultdict
from typing import Any
from unittest import mock
from urllib.parse import parse_qsl, urlencode

import time_machine
from sqlalchemy import inspect
from sqlalchemy.orm import Session
from sqlalchemy.util import IdentitySet

from tools.qa.fixtures import people
from tools.qa.fixtures.completion import FIRST, SECOND, Desk, _use_temp_uploads

LOGINS = {**people.LOGINS, "drawing": {"username": "qa_drawing", "role": "STAFF", "team": "DRAWING", "name": "시험도면"}}

#: 보내기 설정은 모두 가짜 값이다. 준비물 서버가 바깥 연결을 막으므로 보내려던 내용만 장부에 남는다.
ENV = {
    "ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
    "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local",
    "FOMS_WIZARD_NEW_ORDER_ENABLED": "1", "FOMS_INLINE_EDIT_ENABLED": "1",
    "FOMS_GRAFT_BRAIN_UI_ENABLED": "1", "FOMS_GRAFT_BRAIN_UI_COHORT": "all",
    "FOMS_GRAFT_ACTIONS_ENABLED": "1", "FOMS_GRAFT_ACTIONS_COHORT": "all", "FOMS_GRAFT_CONSTRUCTION_ALIMTALK_ENABLED": "1",
    "FOMS_GRAFT_CELL_PC_ENABLED": "1", "FOMS_GRAFT_CELL_PC_COHORT": "all", "FOMS_GRAFT_CELL_TABLET_ENABLED": "1",
    "FOMS_GRAFT_CELL_TABLET_COHORT": "all", "FOMS_GRAFT_CELL_MOBILE_ENABLED": "1", "FOMS_GRAFT_CELL_MOBILE_COHORT": "all",
    "FOMS_ALIMTALK_AUTO_ENABLED": "1", "SOLAPI_API_KEY": "fixture-key", "SOLAPI_API_SECRET": "fixture-secret",
    "SOLAPI_SENDER_PHONE": "0200000000", "SOLAPI_PF_ID_HAUD": "fixture-haud",
    "SOLAPI_TEMPLATE_MEASURE_ID_HAUD": "fixture-measure", "SOLAPI_TEMPLATE_CONSTRUCTION_ID_HAUD": "fixture-build",
    "CHANNEL_PUSH_ENABLED": "true", "CHANNEL_APP_SECRET": "fixture-secret", "CHANNEL_ID": "fixture-channel",
    "CHANNEL_GROUP_MEASUREMENT": "900001", "CHANNEL_GROUP_MEASURE_ROOM": "900002", "CHANNEL_GROUP_GENERAL": "900003",
    "CHANNEL_GROUP_CONSTRUCTION": "900004", "CHANNEL_GROUP_DRAWING": "900005", "CHANNEL_GROUP_AS": "900006",
    "CHANNEL_GROUP_URGENT_MEASURE": "900007", "CHANNEL_GROUP_DRAWING_ROOM": "900008",
    # 프록시가 이 컴퓨터 안에 있으면 바깥 막기를 지나간다. 곧바로 나가게 해서 막히게 한다.
    "NO_PROXY": "*", "no_proxy": "*",
}

NOW = dt.datetime.fromisoformat("2026-12-16T09:00:00+09:00")
NOW_UTC = NOW.astimezone(dt.timezone.utc).replace(tzinfo=None)
#: 휴지통 보관 기간(한 해)을 넘긴 날.
LONG_AGO = "2025-11-01 10:00:00"
PAIR_STAGES = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED",
               "AS_RECEIVED", "AS_COMPLETED")
SALES, INSTALLER, FREELANCER = (LOGINS[who]["name"] for who in ("sales", "installer", "freelancer"))
ORDERER = {"orderer": {"name": "하우드"}}


def money(deposit_paid: bool = False, balance_paid: bool = False) -> dict[str, Any]:
    """계약금 20만 원 · 잔금 80만 원인 결제 칸."""
    return {"items_total": 1_000_000, "deposit": 200_000, "balance": 800_000, "balance_method": "transfer",
            "deposit_confirmed": deposit_paid, "balance_confirmed": balance_paid}


def items() -> list[dict[str, Any]]:
    """시공일이 다른 품목 둘."""
    return [{"uid": FIRST, "product_name": "붙박이장", "price": 700_000, "construction_date": "2026-12-15"},
            {"uid": SECOND, "product_name": "신발장", "price": 300_000, "construction_date": "2026-12-18"}]


def half_done() -> dict[str, Any]:
    """품목 둘 가운데 첫 품목만 시공을 마친 주문. 시공 끝 표시는 품목이 아니라 주문에 품목 번호로 적힌다."""
    mark = {"date": "2026-12-15", "at": "2026-12-15T15:00:00", "by_user_id": 1, "by_name": "관리자", "source": "visit", "attempt_id": None}
    return {"items": items(), "item_construction_done": {FIRST: mark}}


def quest(status: str, stage: str = "RECEIVED") -> dict[str, Any]:
    """지금 단계의 할 일 한 줄. `COMPLETED` 는 승인을 다 받았는데 단계가 안 넘어간 주문을 만든다."""
    done, by_team = status == "COMPLETED", stage == "RECEIVED"
    approval = {"approved": done, "approved_by": 1 if done else None, "approved_at": "2026-12-15T10:00:00" if done else None}
    return {"stage": stage, "title": "접수 확인" if by_team else "실측 완료", "status": status, "owner_person": SALES,
            "owner_team": "CS" if by_team else "SALES", "required_approvals": ["CS"] if by_team else ["CS", "SALES"],
            "team_approvals": {"CS": approval} if by_team else {}, "approval_mode": "team" if by_team else "assignee",
            "assignee_approval": None if by_team else {**approval, "approved_by_name": None},
            "created_at": "2026-12-15T09:00:00", "updated_at": "2026-12-15T10:00:00"}


#: 같은 손님을 찾는 주문의 전화와 집. 끝이 모두 0 인 번호와 호수 없는 주소로는 찾지 않으므로 따로 둔다.
HOME_PHONE, OTHER_PHONE = "010-0000-1234", "010-0000-5678"
HOME, OTHER_HOME = "서울 강남구 시험대로 10 3동 101호", "부산 해운대구 시험대로 10 3동 101호"


def home(phone: str, address: str = "서울 어딘가 1") -> dict[str, Any]:
    """전화와 집으로 찾히는 주문의 칸. 저장 API 를 거치지 않고 넣으므로 찾는 데 쓰는 숫자 칸도 채운다."""
    return {"phone": phone, "address": address, "erp_phone_digits": "".join(filter(str.isdigit, phone))}


#: 이름 → (단계, 표의 칸, 구조화 자료의 칸). 차례가 곧 주문 번호다.
DIRECT_OPTIONS = json.dumps({"option_type": "direct", "details": {
    "product_name": "시험 붙박이장", "standard": "2400", "internal": "선반 셋", "color": "흰색", "option_detail": "거울",
    "handle": "긴 손잡이", "misc": "없음", "quote": "1000000"}}, ensure_ascii=False)
ONLINE_OPTIONS = json.dumps({"option_type": "online", "online_options_summary": "색상: 흰색\n크기: 2400\n손잡이: 긴 것"},
                            ensure_ascii=False)
NAMED: dict[str, tuple[str, dict[str, Any], dict[str, Any]]] = {
    "received": ("RECEIVED", {}, {}),
    "measure": ("MEASURE", {"measurement_date": "2026-12-18", "erp_measurement_date": "2026-12-18"},
                {"schedule": {"measurement": {"date": "2026-12-18", "time": "14:00"}}}),
    "drawing": ("DRAWING", {}, {}),
    "confirm": ("CONFIRM", {}, {}),
    "production": ("PRODUCTION", {}, {}),
    "construction": ("CONSTRUCTION", {}, {}),
    "cs": ("CS", {}, {}),
    "completed": ("COMPLETED", {"completion_date": "2026-12-10"}, {}),
    "as_received": ("COMPLETED", {}, {}),
    "as_completed": ("COMPLETED", {}, {}),
    "cancelled": ("CANCELLED", {}, {}),
    "money_none": ("CONFIRM", {}, {"payment": money()}),
    "money_deposit": ("PRODUCTION", {}, {"payment": money(True)}),
    "money_balance": ("CS", {}, {"payment": money(True, True)}),
    "trash": ("RECEIVED", {}, {}),
    "trash_old": ("RECEIVED", {}, {}),
    "trash_restore": ("CONSTRUCTION", {}, {}),
    "draft": ("RECEIVED", {}, {"meta": {"draft": True, "draft_token": "시험초안", "created_by_user_id": 1}}),
    "proposals": ("CONSTRUCTION", {}, {}),
    "partner": ("MEASURE", {}, {}),
    "as_twice": ("COMPLETED", {}, {}),
    "freelancer": ("PRODUCTION", {"manager_name": FREELANCER}, {"payment": money(True)}),
    "regional": ("PRODUCTION", {"is_regional": True, "construction_type": "하우드", "shipping_scheduled_date": "2026-12-17",
                                "address": "부산 어딘가 2"}, {"site": {"address_full": "부산 어딘가 2"}}),
    "self_measured": ("MEASURE", {"is_self_measurement": True}, {}),
    "old_order": ("RECEIVED", {"is_erp_order": False, "erp_stage_code": None, "product": "붙박이장", "notes": "옛 방식 주문"}, {}),
    "split": ("CONSTRUCTION", {}, {"items": items()}),
    "split_half": ("CONSTRUCTION", {}, half_done()),
    "cabinet": ("PRODUCTION", {"is_cabinet": True, "cabinet_status": "RECEIVED", "shipping_fee": 30_000}, {}),
    "near": ("CONSTRUCTION", {"lat": 37.5001, "lng": 127.0001, "geocode_status": "success"}, {}),
    "copy_me": ("RECEIVED", {}, {"items": items(), "payment": money()}),
    "changed": ("DRAWING", {}, {"payment": money(), "drawing_assignee_user_ids": [13],
                                "drawing_assignees": [{"id": 13, "name": "시험도면", "team": "DRAWING"}]}),
    "delete_me": ("RECEIVED", {}, {}),
    "bulk_one": ("RECEIVED", {}, {}),
    "bulk_two": ("MEASURE", {}, {}),
    "no_phone": ("RECEIVED", {"phone": "02-000-0000"}, {}),
    "urgent": ("MEASURE", {"erp_urgent": True}, {"flags": {"urgent": True, "urgent_reason": "입주일이 당겨짐"}}),
    "stuck": ("RECEIVED", {}, {"quests": [quest("COMPLETED")]}),
    "quest_open": ("RECEIVED", {}, {"quests": [quest("OPEN")]}),
    "quest_measure": ("MEASURE", {}, {"quests": [quest("OPEN", "MEASURE")]}),
    "draft_trash": ("RECEIVED", {}, {"meta": {"draft": True, "draft_token": "버린초안", "created_by_user_id": 1}}),
    "home_building": ("CONSTRUCTION", home(HOME_PHONE, HOME), {}),
    "home_two_phones": ("PRODUCTION", home(f"{OTHER_PHONE} / {HOME_PHONE}"), {}),
    "home_address_only": ("RECEIVED", home("010-0000-4321", HOME), {}),
    "home_cs": ("CS", home(HOME_PHONE), {}),
    "home_completed": ("COMPLETED", home(HOME_PHONE, HOME), {}),
    "home_other_city": ("RECEIVED", home("010-0000-8765", OTHER_HOME), {}),
    "confirmed": ("PRODUCTION", {}, {"items": items(), "payment": money(), "drawing_status": "CONFIRMED"}),
    "half_again": ("CONSTRUCTION", {}, half_done()),
    "half_made": ("PRODUCTION", {}, half_done()),
    "options_plain": ("RECEIVED", {"options": "흰색 손잡이", "notes": "짧은 비고"}, {}),
    "options_long": ("RECEIVED", {"options": "흰색 손잡이 · 서랍 셋 · " * 6, "notes": "문 앞에 두고 가 주세요. " * 12}, {}),
    "options_direct": ("MEASURE", {"options": DIRECT_OPTIONS}, {}),
    "options_online": ("MEASURE", {"options": ONLINE_OPTIONS, "notes": "첫 줄\n둘째 줄\n셋째 줄"}, {}),
    "trash_options": ("RECEIVED", {"options": DIRECT_OPTIONS, "notes": "휴지통에 든 비고 " * 10}, {}),
    "photos": ("CONSTRUCTION", {}, {}),
}


class Seeds:
    """이름으로 주문 번호를 찾아 가며 딸린 자료를 넣는다."""

    def __init__(self, ctx: Any) -> None:
        self.ctx, self.db, self.desk = ctx, ctx.db_session, Desk(ctx)
        self.ids: dict[str, int] = {}

    def add_orders(self) -> None:
        """이름 있는 주문과 단계 바꾸기 주문을 넣는다."""
        for name, (stage, columns, data) in NAMED.items():
            more = {"parties": {"customer": {"name": f"시험{name}", "phone": columns.get("phone", "010-0000-0000")},
                                "manager": {"name": columns.get("manager_name", SALES)}, **ORDERER}, **data}
            self.ids[name] = self.desk.order(f"시험{name}", "2026-12-20", stage, columns=columns, **more)
        self.desk.change(self.ids["partner"], {"partner_org_id": self.ctx.users["partner"].partner_org_id})
        for row, now in enumerate(PAIR_STAGES):
            for column, after in enumerate(PAIR_STAGES):
                status = "COMPLETED" if now.startswith("AS_") else now
                self.desk.order(f"단계{now}에서{after}", "2026-12-20", status,
                                columns={"id": 100 + 10 * row + column, "manager_name": "단계담당"})
        self._move_sequence()

    def _move_sequence(self) -> None:
        """번호를 못 박아 넣은 만큼 PostgreSQL 의 다음 번호도 옮긴다."""
        from sqlalchemy import text

        if self.db.get_bind().dialect.name == "postgresql":
            self.db.execute(text("SELECT setval(pg_get_serial_sequence('orders', 'id'), (SELECT max(id) FROM orders))"))
            self.db.commit()

    def add_as_cases(self) -> None:
        """AS 접수 중 · AS 완료 · 두 번째 AS 인 주문을 저장 API 로 만든다."""
        visit = {"as_content": "문짝이 처졌습니다", "as_worker_names": ["시험기사"]}
        pairs = {stage: [100 + 10 * row + column for column in range(len(PAIR_STAGES))]
                 for row, stage in enumerate(PAIR_STAGES)}
        closed = [self.ids["as_completed"], self.ids["as_twice"], *pairs["AS_COMPLETED"]]
        for number in (self.ids["as_received"], *pairs["AS_RECEIVED"], *closed):
            self.desk.post("admin", "2026-12-14T10:00", f"/api/orders/{number}/as/register", visit)
        for number in closed:
            self.desk.post("admin", "2026-12-15T10:00", "/api/update_order_field",
                           {"order_id": number, "field": "as_completed_date", "value": "2026-12-15"})
        self.desk.post("admin", "2026-12-15T16:00", f"/api/orders/{self.ids['as_twice']}/as/register",
                       {**visit, "as_content": "문짝이 또 처졌습니다"})

    def add_trash(self) -> None:
        """휴지통에 든 주문 넷과 버린 초안 하나를 만든다. 주문 하나는 보관 기간이 지났다.

        지운 시각은 서로 다르게 둔다. 목록이 이 시각으로만 줄을 서서, 같으면 PostgreSQL 이 돌릴 때마다 차례를 바꾼다.
        """
        for minute, name in enumerate(("trash", "trash_old", "trash_restore", "trash_options")):
            self.desk.post("admin", f"2026-12-15T11:0{minute}", f"/api/orders/{self.ids[name]}/mobile-delete",
                           {"reason_code": "customer_request"})
        self.db.expire_all()
        import models

        old = self.db.get(models.Order, self.ids["trash_old"])
        data = dict(old.structured_data)
        self.desk.change(old.id, {"deleted_at": LONG_AGO}, delete={**(data.get("delete") or {}), "deleted_at": LONG_AGO})
        self.desk.change(self.ids["draft_trash"], {"status": "DELETED", "original_status": "DRAFT",
                                                   "deleted_at": "2026-12-15T11:05:00"})

    def add_photos(self) -> None:
        """갈래가 다른 사진 셋을 한 주문에 올린다."""
        for minute, category in enumerate(("measurement", "construction", "construction")):
            self.desk.photo(self.ids["photos"], "admin", f"2026-12-15T12:0{minute}", f"photo_{minute}.png", category=category)
        self.db.expire_all()

    def add_history(self) -> None:
        """바뀐 기록 · 사유 · 되돌릴 수 있는 도면 담당 기록을 넣는다. 묶음 이름 끝자리로 누가 언제 저장했는지 가른다."""
        import models

        order_id, sales = self.ids["changed"], self.ctx.users["sales"].id
        hours = dt.timedelta(hours=1)
        rows = [  # (묶음 끝자리, 길, 앞, 뒤, 한 일, 누가, 몇 시간 전)
            (1, "parties.customer.phone", "010-0000-0001", "010-0000-0000", "edit", 1, 1),
            (1, "payment.deposit", "100000", "200000", "edit", 1, 1),
            (2, "site.address_full", "서울 어딘가 9", "서울 어딘가 1", "edit", sales, 2),
            (3, "schedule.construction.date", "2026-12-19", "2026-12-20", "edit", 1, 30),
            (4, "schedule.construction.time", "오후", "저녁", "edit", 1, 3),
            (5, "notes", None, "메모", "add", 1, 4),
        ]
        for number, path, before, after, op, who, ago in rows:
            self.db.add(models.OrderFieldChange(
                change_set_id=change_set(number), order_id=order_id, path=path, path_template=path, op=op,
                before_value=before, after_value=after, actor_user_id=who, created_at=NOW_UTC - ago * hours))
        self.db.add(models.OrderChangeReason(change_set_id=change_set(5), order_id=order_id, reason_code="input_correction",
                                             reason_note=None, actor_user_id=1, created_at=NOW_UTC - 4 * hours))
        nobody, drawer = {"ids": [], "users": []}, {"ids": [13], "users": [{"id": 13, "name": "시험도면", "team": "DRAWING"}]}
        for kind, before, after, who, ago in (
                ("DRAWING_ASSIGNEE_SET", nobody, drawer, 1, 1), ("DRAWING_ASSIGNEE_SET", nobody, drawer, sales, 2),
                ("DRAWING_ASSIGNEE_SET", drawer, nobody, 1, 3), ("STAGE_CHANGED", "MEASURE", "DRAWING", 1, 5)):
            payload: dict[str, Any] = {"domain": "DRAWING_DOMAIN", "before": before, "after": after}
            if isinstance(before, dict) and isinstance(after, dict):
                payload.update(before_ids=before["ids"], after_ids=after["ids"])
            self.db.add(models.OrderEvent(order_id=order_id, event_type=kind, payload=payload, created_by_user_id=who,
                                          created_at=NOW_UTC - ago * hours))
        self.db.commit()

    def add_proposals(self) -> None:
        """할 일 제안을 갈래마다 하나씩 단다. 마지막 것은 운영 AI 가 맡지 않은 일이라 승인이 막힌다."""
        import models
        from foms.services.ai_staff.registry import AGENTS, SETTINGS_KEY, proposer
        from foms.services.erp_actions.lifecycle import propose

        self.db.add(models.SystemSetting(setting_key=SETTINGS_KEY, setting_value={
            "ops": {"advance_stage": 1, "send_construction_alimtalk": 1}}))
        plans = [  # (주문, 할 일, 넣을 값)
            ("proposals", "move_construction", {"date": "2026-12-22", "time": "오후"}),
            ("proposals", "add_construction_note", {"note": "문 앞 턱이 높음"}),
            ("stuck", "advance_stage", {}),
            ("completed", "register_as", {"as_content": "경첩이 헐거움"}),
            ("drawing", "assign_draftsman", {"user_ids": [13]}),
            ("measure", "move_measurement", {"date": "2026-12-19"}),
            ("measure", "send_measure_alimtalk", {}),
            ("as_received", "schedule_as_visit", {"date": "2026-12-21"}),
            ("construction", "send_construction_alimtalk", {}),
            ("construction", "add_construction_note", {"note": "승강기 없음"}),
            ("near", "add_construction_note", {"note": "주차 어려움"}),
            ("near", "move_construction", {"date": "2026-12-23", "time": ""}),
            ("production", "add_construction_note", {"note": "벽이 고르지 않음"}),
        ]
        made: list[Any] = []
        for name, action, params in plans:
            staff = "cs" if action in AGENTS["cs"].actions() and name != "production" else "ops"
            row = propose(self.db, action=action, proposed_by=proposer(staff), order=self.db.get(models.Order, self.ids[name]),
                          params=params, reason="손님이 바꿔 달라고 함", evidence=[], source_kind="sweep", source_ref="시험",
                          level=1, now=NOW_UTC)
            assert row is not None, (name, action)
            made.append(row)
        made[9].status, made[9].decided_by = "rejected", 1
        made[10].expires_at = NOW_UTC - dt.timedelta(hours=1)
        made[11].base_version = 999
        self.db.commit()
        print("PROPOSALS " + " ".join(f"{row.action}={row.id}" for row in made), flush=True)

    def add_wizard_drafts(self) -> None:
        """새 주문 마법사에서 쓰다 만 것. 다 채운 것 · 비어 있는 것 · 지방 구분이 없는 것 · 남의 것이다."""
        import models

        full = {"customer_name": "시험마법사", "phone": "010-0000-0000", "address": "서울 어딘가 3", "orderer": "하우드",
                "items": [{"product_name": "붙박이장", "price": "500000"}], "deposit": "100000",
                "schedule": {"measurement_date": "2026-12-19", "measurement_time": "14:00", "sales_manager": SALES}}
        drafts = [(1, "full", full), (1, "empty", {}), (1, "regional", {**full, "flags": {"regional_order": True}}),
                  (1, "submit", {**full, "customer_name": "시험등록"}), (self.ctx.users["sales"].id, "other", full)]
        for user_id, key, data in drafts:
            self.db.add(models.OrderDraft(user_id=user_id, draft_key=f"qa-{key}", step=2, payload={"data": data},
                                          expires_at=NOW.replace(tzinfo=None) + dt.timedelta(days=30)))
        # 방금 보낸 초안. 시계가 요청마다 1분씩 가므로 보낸 시각을 한 시간 뒤로 두어야 '조금 전에 보냄'에 걸린다.
        just = {"sent_at": (NOW_UTC + dt.timedelta(hours=6)).isoformat()}
        self.db.add(models.OrderDraft(user_id=1, draft_key="qa-just", step=2, payload={"data": full},
                                      send_history={"alimtalk_measurement": just, "channeltalk_push_measure_room": just},
                                      expires_at=NOW.replace(tzinfo=None) + dt.timedelta(days=30)))
        self.db.commit()


def pretend_sends() -> None:
    """`FOMS_FIXTURE_SENDS=ok` 이면 알림톡과 채널톡을 보낸 척한다. 없으면 바깥 막기에 걸려 못 보낸 것이 된다."""
    from foms.services import channel_client, kakao_alimtalk

    if os.environ.get("FOMS_FIXTURE_SENDS") == "ok":
        kakao_alimtalk._solapi_send = lambda **_: "fixture-alimtalk"
        channel_client._call_native_function = lambda *_, **__: {"result": {"message": {"id": "fixture"}}}


def change_set(number: int) -> str:
    """바뀐 기록 묶음의 이름."""
    return f"00000000-0000-4000-9000-{number:012}"


def take_headers(environ: dict[str, Any]) -> None:
    """주소에 `?header.If-Match=1` 처럼 적은 것을 요청 머리글로 옮긴다. 주소 목록에는 머리글을 적을 자리가 없다."""
    pairs = parse_qsl(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    if not any(name.startswith("header.") for name, _ in pairs):
        return
    for name, value in pairs:
        if name.startswith("header."):
            environ["HTTP_" + name.removeprefix("header.").upper().replace("-", "_")] = value
    environ["QUERY_STRING"] = urlencode([pair for pair in pairs if not pair[0].startswith("header.")])


def changed_in_order() -> None:
    """한 번에 고친 주문 여럿을 늘 번호 차례로 돌려준다. 그냥 두면 차례가 메모리 자리에 따라 바뀌어 딸린 줄의 번호가 돌릴 때마다 다르다."""
    changed = Session.dirty.fget
    Session.dirty = property(lambda self: IdentitySet(sorted(
        changed(self), key=lambda row: (type(row).__name__, inspect(row).identity or ()))))


def steady(app: Any) -> Any:
    """돌릴 때마다 달라지는 값 둘을 못 박는다. 견주는 두 서버는 포트가 다르고 무작위 번호도 저마다 뽑는다.

    QR 그림에는 서버 주소가, 되돌리기 영수증의 지문에는 새로 뽑은 묶음 번호가 녹아 있어 답을 받은 뒤에는 가릴 수 없다.
    """
    presses: dict[str, Any] = defaultdict(itertools.count)

    def wsgi(environ: dict[str, Any], start_response: Any) -> Any:
        take_headers(environ)
        path = environ["PATH_INFO"]
        if path.endswith("/qr.svg"):
            environ["HTTP_HOST"] = "foms.test"
        if not path.endswith("/restore"):
            return app(environ, start_response)
        with mock.patch.object(uuid, "uuid4", lambda: uuid.uuid5(uuid.NAMESPACE_URL, f"{path}#{next(presses[path])}")):
            return app(environ, start_response)

    return wsgi


def seed(ctx: Any) -> None:
    """계정 · 주문 · 딸린 자료를 시각을 멈춘 채 차례로 넣는다."""
    guard = ctx.flask_app.config.get("WRITE_GUARD_ENABLED")
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만 끈다
    seeds = Seeds(ctx)
    try:
        with time_machine.travel(NOW, tick=False):
            people.finish(ctx)
            seeds.add_orders()
            seeds.add_as_cases()
            ctx.db_session.add_all([ctx.user, *ctx.users.values()])  # 저장 API 가 끝나며 떼어 놓은 계정을 다시 붙인다
            seeds.add_trash()
            ctx.db_session.add_all([ctx.user, *ctx.users.values()])
            seeds.add_history()
            seeds.add_proposals()
            seeds.add_wizard_drafts()
            _use_temp_uploads()
            seeds.add_photos()
            ctx.db_session.add_all([ctx.user, *ctx.users.values()])
    finally:
        ctx.flask_app.config["WRITE_GUARD_ENABLED"] = guard
    pretend_sends()
    changed_in_order()
    ctx.flask_app.wsgi_app = steady(ctx.flask_app.wsgi_app)
    print("SEEDED orders " + " ".join(f"{name}={number}" for name, number in seeds.ids.items()), flush=True)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
