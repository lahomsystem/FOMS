"""파일 · 첨부 · 공유 링크 구역을 견줄 자료. 이름과 번호는 모두 지어낸 것이다.

파일은 코드로 그린 작은 그림과 PDF 이고 임시 폴더에 둔다. 저장소는 두 가지로 답한다.
- 그냥 띄우면 운영처럼 답한다(서명한 주소로 보낸다). 바깥 저장소 자리에 임시 폴더를 읽고 쓰는 가짜를 놓는다.
- `FOMS_QA_LOCAL_FILES=1` 로 띄우면 개발 PC 처럼 답한다(서버가 파일을 바로 보낸다).
링크와, 바깥으로 나가는 일을 받는 가짜는 `files_share_links.py` 에 있다.
"""
from __future__ import annotations

import datetime
import io
import os
import tempfile
from pathlib import Path
from typing import Any

from tools.qa.fixtures import files_share_links as links
from tools.qa.fixtures import partner

#: 협력사 계정과 그 보안 토큰은 `partner.people` 이 챙긴다. `guest` 는 목록 첫머리에서 계정을 꺼 로그인을 푼다.
LOGINS = {
    **partner.LOGINS,
    "manager": {"username": "qa_manager", "role": "MANAGER", "team": "CS", "name": "시험팀장"},
    "drawer": {"username": "qa_drawer", "role": "STAFF", "team": "DRAWING", "name": "시험도면"},
    "installer": {"username": "qa_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": "시험기사"},
    "freelancer": {"username": "qa_freelancer", "role": "STAFF", "team": "SALES", "name": "시험프리"},
    "viewer": {"username": "qa_viewer", "role": "VIEWER", "team": None, "name": "시험보기"},
}
#: 폰 화면까지 켠다. 휴대폰 직원 창은 이 틀에서만 나온다.
ENV = {**partner.ENV, "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1", "FOMS_SHELL_V3_COHORT": "all"}

PHONE = "010-0000-0000"
FIRST_BRAND, OTHER_BRAND = "라홈", "시험발주처"  # 발주사 이름으로 보내는 틀을 가른다: 앞은 상담 먼저, 뒤는 링크 바로
#: 주문 번호 차례: 손님 · 발주사 · 도면 최종본 파일 · 더할 칸
ORDERS: list[tuple[str, str, tuple[str, ...], dict[str, Any]]] = [
    ("홍길동", FIRST_BRAND, ("d1.png", "d2.png"), {}),
    ("김철수", OTHER_BRAND, ("d1.png",), {}),                       # 프리랜서의 주문
    ("이영희", OTHER_BRAND, ("d1.png", "gone.png"), {"phone": ""}),  # 도면 한 장이 저장소에 없고 받을 번호도 없다
    ("홍길동", OTHER_BRAND, (), {"is_regional": True}),              # 도면이 없는 지방 주문
    ("김철수", OTHER_BRAND, ("d1.png",), {"partner_org_id": 1}),
    ("이영희", FIRST_BRAND, ("d1.png",), {"status": "DELETED", "deleted_at": "2026-12-10 10:00:00"}),
    ("김철수", FIRST_BRAND, ("tall1.png", "tall2.png", "plan.pdf"), {}),    # 이어 붙이면 너무 큰 도면과 PDF
    ("이영희", OTHER_BRAND, (), {"status": "AS_RECEIVED", "erp_stage_code": "AS"}),
]
#: 최종본이 아닌 첨부: 주문 · 폴더/이름 · 칸 · 올린 사람 · 더할 칸. 앞의 도면 열 장 뒤로 번호가 이어진다.
FILES: list[tuple[int, str, str, str, dict[str, Any]]] = [
    (1, "attachments/m1.png", "measurement", "sales", {"item_index": 0}),   # 11 작은 그림이 있다
    (1, "attachments/m2.png", "measurement", "sales", {}),                  # 12 작은 그림이 없다
    (1, "attachments/m2.png", "measurement", "cs", {}),                     # 13 앞 줄과 같은 파일
    (1, "drawing/old.png", "drawing", "drawer", {}),                        # 14 바꾸기 전 도면
    (1, "attachments/bin1.png", "measurement", "sales", {"deleted": 1}),    # 15 지웠고 되살릴 수 있다
    (1, "attachments/bin2.png", "measurement", "sales", {"deleted": 9}),    # 16 기한이 지나 파일도 지웠다
    (1, "construction/c1.png", "construction", "installer", {}),            # 17
    (1, "drawing/memo.pdf", "drawing", "drawer", {}),                       # 18
    (2, "attachments/f1.png", "measurement", "freelancer", {}),             # 19
    (2, "legacy", "measurement", "sales", {}),                              # 20 옛 꼴의 열쇠
    (5, "partner_draft/p1.png", "drawing", "a1", {}),                       # 21 협력사 원본
    (8, "as/a1.png", "as", "installer", {"as_log_id": "al_1", "sort_order": 1}),  # 22
    (8, "as/a2.png", "as", "installer", {"as_log_id": "al_1", "sort_order": 2}),  # 23
    (8, "as/a3.png", "as", "sales", {}),                                    # 24 묶음이 없는 AS 사진
]
MANAGERS = {1: "시험영업", 2: "시험프리", 8: "시험영업"}  # 나머지는 시험상담. 프리랜서는 이름이 같은 주문을 자기 것으로 본다
LEGACY_KEY = "legacy/2/photo.png"
#: 첨부 줄이 없는 파일
LOOSE = ("orders/1/drawing/loose.png", "stray/none.png", "order-drafts/3/mine.png", "order-drafts/2/other.png",
         "orders/1/attachments/direct.png", "orders/1/drawing/direct.pdf", "orders/2/attachments/direct.png",
         *(f"orders/1/attachments/by-{who}.png"  # 사람마다 올리기를 끝내 볼 파일
           for who in ("guest", "viewer", "a1", "freelancer", "installer", "drawer", "sales", "manager", "admin")))


def picture(width: int = 640, height: int = 420, shade: int = 200) -> bytes:
    """회색 바탕에 네모 하나를 그린 그림."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (width, height), (shade, shade, shade))
    ImageDraw.Draw(image).rectangle((width // 4, height // 4, width // 2, height // 2), outline=(40, 40, 40), width=6)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def paper() -> bytes:
    """한 쪽짜리 PDF."""
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (300, 200), (230, 230, 230)).save(out, "PDF")
    return out.getvalue()


def put_file(key: str) -> int:
    """임시 폴더에 파일을 놓고 크기를 돌려준다."""
    name = Path(key).name
    if name.endswith(".pdf"):
        data = paper()
    elif name.startswith("tall"):
        data = picture(1600, 9000)
    else:
        data = picture(shade=120 + sum(name.encode()) % 100)  # 이름마다 조금 다른 그림
    path = Path(os.environ["UPLOAD_FOLDER"], key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)


def _details(number: int, brand: str, drawings: tuple[str, ...], phone: str) -> dict[str, Any]:
    """주문 한 건의 자세한 내용."""
    name = ORDERS[number - 1][0]
    current = [{"key": f"orders/{number}/drawing/{file}", "filename": f"도면 {file}"} for file in drawings]
    old = [{"key": "orders/1/drawing/old.png", "filename": "바꾸기 전.png"}] if number == 1 else []
    return {
        "workflow": {"stage": "AS" if number == 8 else "DRAWING"},
        "parties": {"customer": {"name": name, "phone": phone}, "orderer": {"name": brand},
                    "manager": {"name": MANAGERS.get(number, "시험상담")}},
        "site": {"address_full": "서울 어딘가 1"},
        "items": [{"product_name": "붙박이장", "spec": "2400*600*2300", "color": "흰색", "quantity": 1, "price": 1200000},
                  {"product_name": "신발장", "spec": "900*400*2300", "quantity": 2, "price": 300000}],
        "schedule": {"construction": {"date": "2026-12-28"}},
        "drawing_current_files": current,
        "drawing_transfer_history": [{"action": "TRANSFER", "files": old + current, "at": "2026-12-10T10:00:00"}],
        "shipment": {"as_log": [{"id": "al_1", "type": "reception", "content": "문이 잘 닫히지 않아요"}] if number == 8 else []},
    }


def _orders(ctx: Any) -> None:
    import models

    for number, (name, brand, drawings, more) in enumerate(ORDERS, 1):
        columns = {"phone": PHONE, "status": "DRAWING", "erp_stage_code": "DRAWING", **more}
        ctx.db_session.add(models.Order(
            received_date="2026-12-01", customer_name=name, address="서울 어딘가 1", product="붙박이장", is_erp_order=True,
            manager_name=MANAGERS.get(number, "시험상담"),
            structured_data=_details(number, brand, drawings, columns["phone"]), **columns))
        ctx.db_session.commit()


def _attachments(ctx: Any) -> None:
    """도면 최종본 → 나머지 첨부 차례로 넣는다. 번호가 주소 목록에 적혀 있으므로 차례를 바꾸지 않는다."""
    import models

    plan = [(number, f"drawing/{file}", "drawing", "drawer", {})
            for number, order in enumerate(ORDERS, 1) for file in order[2]]
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for order_id, name, category, owner, more in [*plan, *FILES]:
        more = dict(more)
        key = LEGACY_KEY if name == "legacy" else f"orders/{order_id}/{name}"
        days = more.pop("deleted", 0)
        gone = name.endswith("gone.png") or days > 7
        size = 1000 if gone else put_file(key)
        row = models.OrderAttachment(
            order_id=order_id, filename=Path(key).name, file_type="file" if key.endswith(".pdf") else "image",
            category=category, storage_key=key, file_size=size, user_id=ctx.users[owner].id, created_at=now, **more)
        if days:
            row.deleted_at, row.deleted_by_user_id = now - datetime.timedelta(days=days), ctx.user.id
        ctx.db_session.add(row)
        ctx.db_session.flush()
        if days:
            links.plan_removal(ctx.db_session, row, waiting=not gone)
        ctx.db_session.commit()
    for key in LOOSE:
        put_file(key)


def _small_pictures() -> None:
    from foms.services.files.list_thumb import create_list_thumb

    for key in ("orders/1/attachments/m1.png", "orders/1/production/check1.png", "orders/1/production/check2.png"):
        create_list_thumb(key)
    create_list_thumb("orders/1/attachments/m1.png", size=640)


def _inspect_photos(ctx: Any) -> None:
    """최종 검수 사진 둘. 둘째는 지웠고 파일만 남았다."""
    import models

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    for no in (1, 2):
        key = f"orders/1/production/check{no}.png"
        ctx.db_session.add(models.ProductionInspectPhoto(
            order_id=1, drawing_ident="orders/1/drawing/d1.png", drawing_key="orders/1/drawing/d1.png", factory=1,
            storage_key=key, filename=f"check{no}.png", file_size=put_file(key), created_by_user_id=ctx.user.id,
            created_by_name="시험생산", created_at=now, deleted_at=now if no == 2 else None))
    ctx.db_session.commit()


def _freelancer(ctx: Any) -> None:
    from foms.services.sales_commission.settings import save_freelancer

    person = ctx.users["freelancer"]
    rate = {"effective_month": "2026-01", "lahom_bp": 300, "haud_bp": 200, "personal_bp": 500}
    save_freelancer(ctx.db_session, person.id,
                    {"match_name": person.name, "start_month": "2026-01", "tax_type": "WITHHOLD_3_3", "active": True,
                     "rate": rate}, base_version=0, actor_user_id=ctx.user.id)
    ctx.users["sales"].sender_phone = "01000000301"
    ctx.db_session.commit()


def seed(ctx: Any) -> None:
    """바깥 자리에 가짜를 놓고, 사람 → 주문 → 파일 → 링크 차례로 심는다."""
    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-files-")
    links.stand_in(ctx.flask_app, local=os.environ.get("FOMS_QA_LOCAL_FILES") == "1")
    partner.people(ctx)
    _freelancer(ctx)
    _orders(ctx)
    _attachments(ctx)
    _inspect_photos(ctx)
    _small_pictures()
    links.add_links(ctx)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
