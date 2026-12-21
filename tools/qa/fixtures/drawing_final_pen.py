"""도면 작업실 펜 최종 저장 · 태블릿 PC 화면의 준비물 — 도면팀 · 영업 계정, 최종 도면을 기다리는 고객컨펌 주문.

로그인 이름표: drafter(도면팀 박도면) · sales(영업 김한비) · admin(기본 관리자).
주문은 하나 — 영업이 고객컨펌을 마쳤고(카톡으로 확인 받음) 그림 도면 3장이 지금 도면이지만 최종 도면은 아직 0장이다.
도면 그림은 이 서버의 임시 폴더(`<db 폴더>/uploads`)에 그려 두고 `/static/uploads/…` 로 내준다 — 저장소는 로컬,
저장소 폴더도 그 임시 폴더라 작업 폴더의 static/uploads 에는 아무것도 쓰지 않는다.
자료는 DB 에 바로 넣는다 — 전달 · 알림 서비스를 부르지 않는다. 바깥 연결은 틀이 막는다.
실행: python -m tools.qa.fixtures.drawing_final_pen --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from tools.qa.fixtures import serve

LOGINS = {
    "drafter": {"username": "qa_drafter", "role": "STAFF", "team": "DRAWING", "name": "박도면"},
    "sales": {"username": "qa_sales", "role": "MANAGER", "team": "SALES", "name": "김한비"},
}
#: 펜 최종 저장 · 도면팀 태블릿 PC 화면 스위치, 태블릿 레일을 내는 모바일 셸, 로컬 저장소.
ENV = {"FOMS_DRAWING_FINAL_PEN": "1", "FOMS_DRAWING_TABLET_PC": "1", "FOMS_DRAWING_BOARD_B4_ENABLED": "1",
       "ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local"}
CUSTOMER = "CLAUDE-TEST-정하늘"
SHEETS = 3


def upload_dir_for(db_path: str) -> Path:
    """준비물 DB 파일 옆 업로드 폴더(시험이 같은 자리를 찾아 그림을 확인할 때도 쓴다)."""
    return Path(db_path).resolve().parent / "uploads"


def _use_temp_uploads(flask_app: Any) -> Path:
    """저장소 폴더를 임시 폴더로 돌리고, `/static/uploads/<key>` 를 그 폴더에서 내주게 한다."""
    from flask import send_from_directory

    import foms.services.storage as storage

    db_path = os.environ["DATABASE_URL"].split("sqlite:///", 1)[1]
    up = upload_dir_for(db_path)
    up.mkdir(parents=True, exist_ok=True)
    os.environ["UPLOAD_FOLDER"] = str(up)
    storage._storage_instance = None  # 혹시 먼저 만들어졌으면 새 폴더로 다시 만들게
    static_view = flask_app.view_functions["static"]

    def static_with_uploads(filename: str):
        if filename.startswith("uploads/"):
            return send_from_directory(str(up), filename[len("uploads/"):])
        return static_view(filename=filename)

    flask_app.view_functions["static"] = static_with_uploads
    return up


def _sheet_png(path: Path, n: int) -> None:
    """도면 한 장(흰 바탕 · 칸 나눈 장 그림)."""
    from PIL import Image, ImageDraw

    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (1478, 1035), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([120, 120, 1358, 915], outline="black", width=4)
    step = 1238 // (n + 1)
    for x in range(120 + step, 1358, step):
        d.line([x, 120, x, 915], fill="black", width=3)
    d.line([120, 520, 1358, 520], fill="black", width=3)
    d.text((140, 940), f"SHEET {n}  1,800", fill="black")
    im.save(path, "PNG")


def seed(ctx: Any) -> None:
    """고객컨펌을 마친 주문 1건(그림 도면 3장 · 최종 도면 0장)을 심는다."""
    from models import Order
    from foms.services.datetime_kst import get_today_kst

    up = _use_temp_uploads(ctx.flask_app)
    db, drafter = ctx.db_session, ctx.users["drafter"]
    order = Order(received_date=get_today_kst().isoformat(), customer_name=CUSTOMER, phone="010-0000-0000",
                  address="서울 강동구", product="붙박이장 3칸", status="CONFIRM", manager_name="김한비",
                  is_erp_order=True, erp_stage_code="CONFIRM", structured_data={})
    db.add(order)
    db.flush()
    keys = [f"orders/{order.id}/drawing/plan-{i}.png" for i in range(1, SHEETS + 1)]
    for i, key in enumerate(keys, 1):
        _sheet_png(up / key, i)
    files = [{"key": k, "filename": k.rsplit("/", 1)[-1], "sheet_id": f"s{i}"} for i, k in enumerate(keys)]
    history = [
        {"action": "TRANSFER", "by_user_id": drafter.id, "by_user_name": "박도면",
         "transferred_at": "2026-12-13 01:00:00", "files": [{"key": k} for k in keys]},
        {"action": "CONFIRM_RECEIPT", "by_user_name": "김한비", "at": "2026-12-14 04:07:00",
         "customer_ok": {"confirmed_by_customer": True, "via": "kakao", "note": "카톡으로 확인 받음"}},
    ]
    order.structured_data = {
        "parties": {"customer": {"name": CUSTOMER}, "manager": {"name": "김한비"}},
        "workflow": {"stage": "CONFIRM"}, "drawing_status": "CONFIRMED",
        "assignments": {"drawing_assignee_user_ids": [drafter.id]},
        "drawing_current_files": files, "drawing_transfer_history": history,
    }
    db.commit()
    print(f"SEEDED drawing_final_pen order={order.id}", flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
