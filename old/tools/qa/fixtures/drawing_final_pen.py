"""도면 작업실 펜 최종 저장 · 태블릿 PC 화면 · 생산 펜 기록 · 요청 서랍의 준비물.

로그인 이름표: drafter(도면팀 박도면) · sales(영업 김한비) · maker(생산 김재단) · lead(생산 박반장) · admin(기본 관리자).
주문은 둘 — (1) 영업이 고객컨펌을 마쳤고(카톡으로 확인 받음) 그림 도면 3장이 지금 도면이지만 최종 도면은 아직 0장인 주문(맨 먼저 심는다),
(2) 생산 단계 주문 — 도면 3장에 김재단 · 박반장 · 관리자의 펜 기록이 한 장씩 있고, 생산팀이 펜 기록을 붙여 도면팀에 보낸 수정 요청 1건 · 긴급 호출 1건이 있다.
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
    "maker": {"username": "qa_maker", "role": "STAFF", "team": "PRODUCTION", "name": "김재단"},
    "lead": {"username": "qa_lead", "role": "STAFF", "team": "PRODUCTION", "name": "박반장"},
}
#: 펜 최종 저장 · 도면팀 태블릿 PC 화면 · 생산 펜 기록 · 도면팀 요청 서랍 스위치, 태블릿 레일을 내는 모바일 셸, 로컬 저장소.
ENV = {"FOMS_DRAWING_FINAL_PEN": "1", "FOMS_DRAWING_TABLET_PC": "1", "FOMS_DRAWING_BOARD_B4_ENABLED": "1",
       "ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local",
       "FOMS_PRODUCTION_PEN_RECORD": "1", "FOMS_DRAWING_REQUEST_DRAWER": "1"}
CUSTOMER = "CLAUDE-TEST-정하늘"
PROD_CUSTOMER = "CLAUDE-TEST-한가람"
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
    _seed_production(ctx, up)


def _pen_png(path: Path, n: int, color: str, tag: int) -> None:
    """도면 한 장 위에 펜 자국을 얹은 합친 그림(사람마다 색 · 자리가 다르다)."""
    from PIL import Image, ImageDraw

    _sheet_png(path, n)
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    x, y = 300 + tag * 260, 260 + tag * 40
    d.ellipse([x, y, x + 220, y + 150], outline=color, width=9)
    d.line([x + 220, y + 150, x + 420, y + 330], fill=color, width=9)
    d.line([x + 420, y + 330, x + 380, y + 270], fill=color, width=9)
    d.line([x + 420, y + 330, x + 350, y + 330], fill=color, width=9)
    im.save(path, "PNG")


def _seed_production(ctx: Any, up: Path) -> None:
    """생산 단계 주문 1건 · 사람마다 펜 기록 1장 · 도면팀에 보낸 수정 요청(+ 긴급 호출)을 DB 에 바로 심는다."""
    import datetime

    from sqlalchemy.orm.attributes import flag_modified

    from foms.services.datetime_kst import get_today_kst, now_utc_naive
    from foms.services.orders.drawing_fix_requests import add_request
    from models import (Notification, NotificationUserState, Order, OrderAttachment, ProductionDrawingNote,
                        ProductionRun)

    db = ctx.db_session
    drafter, maker, lead, admin = ctx.users["drafter"], ctx.users["maker"], ctx.users["lead"], ctx.user
    for person in (maker, lead, admin):
        person.production_pen_write = True        # 펜 쓰기 권한 칸(관리자도 칸을 켜야 쓴다)
    order = Order(received_date=get_today_kst().isoformat(), customer_name=PROD_CUSTOMER, phone="010-0000-0001",
                  address="서울 송파구", product="붙박이장 3칸", status="PRODUCTION", manager_name="김한비",
                  is_erp_order=True, erp_stage_code="PRODUCTION", structured_data={})
    db.add(order)
    db.flush()
    oid = order.id
    keys = [f"orders/{oid}/drawing/final-{i}.png" for i in range(1, SHEETS + 1)]
    for i, key in enumerate(keys, 1):
        _sheet_png(up / key, i)
    files = [{"key": k, "filename": k.rsplit("/", 1)[-1], "sheet_id": f"s{i}", "view_url": f"/api/files/view/{k}"}
             for i, k in enumerate(keys)]
    steps = [{"key": k, "label": k, "done": False, "at": None, "by_name": None}
             for k in ("cut", "edge", "assemble", "inspect")]
    # 펜 기록: 김재단 · 박반장 · 관리자(비교 점검)가 2번 도면에 한 장씩(수정 요청은 1번 도면 — 열린 요청이 있는 장은 요청 단추가 잠긴다)
    for tag, (owner, color) in enumerate(((maker, "#d62828"), (lead, "#1d4ed8"), (admin, "#15803d"))):
        storage_key = f"orders/{oid}/production/pen_{owner.id}_1.png"
        _pen_png(up / storage_key, 2, color, tag)
        picture = OrderAttachment(order_id=oid, filename="pen_1.png", file_type="image", category="production",
                                  storage_key=storage_key, file_size=(up / storage_key).stat().st_size)
        db.add(picture)
        db.flush()
        db.add(ProductionDrawingNote(order_id=oid, drawing_key=keys[1], sheet_id="s1", drawing_no=2,
                                     objects=[{"t": "pen"}], base_w=1478, base_h=1035, attachment_id=picture.id,
                                     owner_user_id=owner.id, owner_name=owner.name,
                                     updated_by_user_id=owner.id, updated_by_name=owner.name))
    # 생산팀이 펜 기록을 붙여 도면팀에 보낸 수정 요청(요청 시각 = 알림 시각 — 서랍이 짝을 맞춘다)
    sent = now_utc_naive().replace(microsecond=0) - datetime.timedelta(hours=3)
    pen_key = f"orders/{oid}/drawing_gateway/revisions/pen_{maker.id}.png"
    _pen_png(up / pen_key, 1, "#d62828", 0)
    sd = {
        "parties": {"customer": {"name": PROD_CUSTOMER}, "manager": {"name": "김한비"}},
        "workflow": {"stage": "PRODUCTION"}, "drawing_status": "CONFIRMED",
        "assignments": {"drawing_assignee_user_ids": [drafter.id]},
        "drawing_current_files": files, "production": {"steps": steps},
        "drawing_transfer_history": [
            {"action": "TRANSFER", "by_user_id": drafter.id, "by_user_name": "박도면",
             "transferred_at": "2026-12-13 01:00:00", "files": [{"key": k} for k in keys]},
            {"action": "CONFIRM_RECEIPT", "by_user_name": "김한비", "at": "2026-12-14 04:07:00",
             "customer_ok": {"confirmed_by_customer": True, "via": "kakao", "note": "카톡으로 확인 받음"}},
        ],
    }
    add_request(sd, [(1, files[0])], rid=f"qa-pen-{maker.id}", note="오른쪽 문 경첩 자리가 도면과 달라요. 펜으로 표시했어요.",
                photos=[], user_id=maker.id, by_name=maker.name, at=sent.strftime("%Y-%m-%dT%H:%M:%SZ"),
                pen={"key": pen_key, "filename": "pen.png", "by": maker.name, "at": sent.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "drawing_no": 1})
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db.add(ProductionRun(order_id=oid, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    note = Notification(order_id=oid, notification_type="DRAWING_FACTORY_REQUEST", target_type="ORDER",
                        title="공장 도면 수정 요청", message=f"{maker.name}: 오른쪽 문 경첩 자리가 도면과 달라요.",
                        created_by_user_id=maker.id, created_by_name=maker.name, created_at=sent)
    urgent = Notification(order_id=None, notification_type="URGENT_MENTION", target_type="USER",
                          title="긴급 호출", message=f"{lead.name}: 재단 전에 이 도면부터 봐 주세요.",
                          created_by_user_id=lead.id, created_by_name=lead.name,
                          created_at=now_utc_naive().replace(microsecond=0) - datetime.timedelta(minutes=20))
    db.add_all([note, urgent])
    db.flush()
    for n in (note, urgent):
        db.add(NotificationUserState(notification_id=n.id, user_id=drafter.id, recipient_source="TEAM"))
    db.commit()
    print(f"SEEDED drawing_final_pen_production prod_order={oid}", flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
