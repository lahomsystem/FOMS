"""새것과 옛것이 남기는 모양을 견주는 시험 둘이 함께 쓰는 준비물."""
import datetime
import importlib
import itertools
from pathlib import Path
from types import ModuleType
from typing import Any

from db import db_session
from models import (
    Order,
)
from tests.support.users import create_user

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime.datetime(2030, 5, 10, 9, 30, 0)
SIDES = ("옛", "새")
CROSS = (("옛", "새"), ("새", "옛"))
seq = itertools.count(1)

#: 이름 → (옛 모듈, 새 모듈)
MODULES = {
    "quests": ("foms.services.orders.erp_policy_quests", "foms.areas.order_rules.service.quest_policy"),
    "wizard": ("foms.api.erp_order_draft", "foms.areas.order_new.service.draft_payload"),
    "autosave": ("foms.api.erp_orders_structured", "foms.areas.order_save.service.draft_session"),
    "drafts": ("foms.services.order_draft_service", "foms.areas.order_new.service.drafts"),
    "receipts": ("foms.services.orders.revision", "foms.areas.order_rules.service.mutation"),
    "moves": ("foms.services.orders.order_transition_service", "foms.areas.order_rules.service.transition"),
    "commands": ("foms.services.orders.order_transition_service", "foms.areas.order_rules.service.transition_commands"),
    "cookie": ("foms.api.orders.draft_session", "foms.areas.order_save.service.draft_cookie"),
}


def module_of(name: str, side: str) -> ModuleType:
    """이름에 맞는 옛 모듈이나 새 모듈."""
    return importlib.import_module(MODULES[name][SIDES.index(side)])


def make_user(role: str = "ADMIN") -> Any:
    """시험마다 겹치지 않는 사람."""
    return create_user(username=f"shapes_{next(seq)}", role=role, team="CS")


def make_order(stage: str = "RECEIVED", **document: Any) -> Order:
    """그 단계에 있는 주문 하나."""
    order = Order(
        received_date="2030-05-01",
        customer_name="홍길동",
        phone="010-0000-0000",
        address="서울 시험로 1",
        product="붙박이장",
        status=stage,
        erp_stage_code=stage,
        is_erp_order=True,
        structured_data={"workflow": {"stage": stage}, **document},
    )
    db_session.add(order)
    db_session.commit()
    return order


# 주문 문서

WIZARD_DATA = {
    "customer_name": "홍길동",
    "phone": "010-0000-0000",
    "address": "서울 시험로 1",
    "orderer": "시험 발주사",
    "deposit": "100,000",
    "items": [
        {
            "product_name": "붙박이장",
            "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2300"}],
            "color": "흰색",
            "price": "1,000,000",
        }
    ],
    "schedule": {
        "measurement_date": "2030-05-12",
        "measurement_time": "10:00",
        "construction_date": "2030-05-20",
        "construction_time": "09:00",
        "load_date": "2030-05-19",
        "sales_manager": "시험 담당",
        "construction_manager": "시험 시공",
        "notes": "메모",
    },
    "flags": {"regional_order": True, "urgent": True, "urgent_reason": "입주", "factory2": True},
}

WIZARD_DOCUMENT = {
    "parties": {
        "customer": {"name": "홍길동", "phone": "010-0000-0000"},
        "orderer": {"name": "시험 발주사"},
        "manager": {"name": "시험 담당"},
    },
    "site": {"address_full": "서울 시험로 1"},
    "items": [
        {
            "product_name": "붙박이장",
            "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2300"}],
            "internal": "",
            "color": "흰색",
            "option_detail": "",
            "handle": "",
            "misc": "",
            "price": "1,000,000",
            "measurement_date": "",
            "construction_date": "",
            "extra_input": "",
            "attachments": [],
        }
    ],
    "workflow": {"stage": "MEASURE"},
    "schedule": {
        "measurement": {"date": "2030-05-12", "time": "10:00"},
        "construction": {"date": "2030-05-20", "time": "09:00"},
        "load": {"date": "2030-05-19"},
    },
    "meta": {"wizard_v1": True},
    "assignments": {"construction_manager": "시험 시공"},
    "notes": "메모",
    "flags": {"urgent": True, "urgent_reason": "입주", "factory2": True},
    "payment": {"deposit": 100000},
    "totals": {
        "items_total": 1000000,
        "deposit_amount": 100000,
        "discount_amount": 0,
        "balance_amount": 900000,
        "final_amount": 900000,
    },
}

DRAFT_PAYLOAD = {"schema_version": 1, "step": 2, "data": WIZARD_DATA}
