"""도면 구역(아홉 덩이) 비교용 준비물 — 도면이 지나는 상태마다 주문 하나.

이름이 곧 붙잡는 갈래다(`CLAUDE-TEST-한장빠짐` = 보낸 도면에서 한 장을 뺀 주문). 되도록 저장 API 를 불러 만든다.
주문 번호는 심는 차례이므로 새 주문은 맨 뒤에 넣는다. 상태는 `drawing_orders.py`, 마법사 저장 값은
`drawing_wizard_state.py`, 펜은 `drawing_pen_orders.py`, AI 도면팀원은 `drawing_learning.py`,
AS 도면과 도면 고치기의 드문 갈래는 `drawing_as_fix.py` 에 있다.
날짜는 비교 시각 2026-12-16 14:00 에 맞춰 골랐다.
실행: python -m tools.qa.fixtures.drawing --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import hashlib
import os
from typing import Any

from tools.qa.fixtures import completion, drawing_desk, people, serve
from tools.qa.fixtures.drawing_as_fix import hold_menu_defaults, number_as_files, seed_as_more, seed_fix_more
from tools.qa.fixtures.drawing_customer_and_partner import seed_customer_sent, seed_partner_options
from tools.qa.fixtures.drawing_learning import TOKEN, accept_token_in_address, seed_learning
from tools.qa.fixtures.drawing_orders import seed_as, seed_factory, seed_final, seed_final_two, seed_stages
from tools.qa.fixtures.drawing_pen_orders import seed_pen
from tools.qa.fixtures.drawing_wizard_state import seed_wizard

LOGINS = drawing_desk.LOGINS

#: 끈 쪽도 볼 켬끔 값. 비교 도구의 `env` 가 이미 정했으면 그 값을 그대로 쓴다.
SWITCHES = ("FOMS_DRAWING_FINAL_PEN", "FOMS_DRAWING_TABLET_PC", "FOMS_DRAWING_REQUEST_DRAWER", "FOMS_PRODUCTION_PEN_RECORD",
            "FOMS_INLINE_EDIT_ENABLED", "FOMS_SHARE_ROUND_DOC_LABEL", "FOMS_DRAWING_BOARD_B4_ENABLED")
ENV = {
    "ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
    "FOMS_SHELL_V3_COHORT": "all", "FOMS_DRAWING_BOARD_B4_COHORT": "all", "FLASK_USE_RELOADER": "0",
    "STORAGE_TYPE": "local",
    "FOMS_DRAWING_AGENT_TOKEN_SHA256": os.environ.get("FOMS_DRAWING_AGENT_TOKEN_SHA256",
                                                      hashlib.sha256(TOKEN.encode()).hexdigest()),
    **{name: os.environ.get(name, "1") for name in SWITCHES},
}


def seed(ctx: Any) -> None:
    """계정을 채우고 도면의 갈래마다 주문을 만든다."""
    people.finish(ctx)
    ctx.users["foreman"].production_lead = ctx.users["foreman_two"].production_lead = True
    ctx.users["foreman_two"].production_factory = 2
    ctx.db_session.commit()
    uploads = drawing_desk.use_temp_uploads(ctx.flask_app)
    completion._match_postgres_indexes(ctx.db_session)
    desk = drawing_desk.DrawingDesk(ctx, uploads)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    os.environ.update(dict.fromkeys(SWITCHES, "1"))  # 끈 쪽을 볼 때도 자료는 같게 만든다
    with completion._numbered_uuids():
        for part in (seed_pen, seed_learning, seed_stages, seed_final, seed_factory, seed_as, seed_wizard, seed_as_more,
                     seed_fix_more, seed_final_two, seed_customer_sent, seed_partner_options):
            part(desk)
    os.environ.update({name: ENV[name] for name in SWITCHES})
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    accept_token_in_address(ctx.flask_app)
    drawing_desk.number_new_files()
    number_as_files()
    hold_menu_defaults()
    print("SEEDED drawing " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
