"""협력사 준비물 — 바탕(`partner`)에 주문 · 명세서 · 입금 · 공지 · AS 를 얹는다. 이름과 값은 모두 지어낸 것이다.

로그인 이름표와 협력사 번호는 `partner` 와 같다. 주문 번호는 `ORDERS` 차례대로 1번부터이고, 갈래는 그 옆에 적었다.
품목 고유 번호는 끝 여섯 자리가 "주문 번호 세 자리 + 몇째 품목 세 자리"다(3번 주문의 둘째 품목 =
`00000000-0000-4000-8000-000000003002`). 명세서 · 입금 · 문의 · 공지 번호는 `partner_money` 에 있다.
첨부 번호: 1 · 2 = 3번 주문의 현장 사진과 초안 도면, 3 · 4 = 11번 주문의 완공 사진, 5 · 6 = 12번 주문의 완공 사진.
AS 접수 줄 번호: 12번 주문은 `al_12`, 13번(끝난 건)은 `al_13`.

협력사 나에는 옛 주문 `CROWD` 건이 더 있어, 한 화면에 다 보여 주지 못하는 목록을 볼 수 있다.
채널톡에는 거짓 열쇠를 쓴다. 보내려던 글은 바깥 요청 장부에 적히고 실제로는 막힌다. 막힌 요청은 보낸 것으로 쳐서
"다시 보내기" 화면까지 볼 수 있게 하고, 고객 이름이 `전송실패` 로 시작하는 주문만 보내지 못한 채로 둔다.
실행: python -m tools.qa.fixtures.partner_work --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import io
import json
import os
import re
import tempfile
import uuid
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from tools.qa.fixtures import partner, partner_money, serve

LOGINS = partner.LOGINS
ENV = {**partner.ENV, "STORAGE_TYPE": "local", "CHANNEL_APP_SECRET": "qa", "CHANNEL_ID": "qa",
       "CHANNEL_GROUP_MEASUREMENT": "qa-measure", "CHANNEL_GROUP_DRAWING": "qa-drawing", "CHANNEL_GROUP_AS": "qa-as",
       "FOMS_BASE_URL": "https://foms.invalid"}
#: 협력사 나의 옛 주문 수. 목록이 한 번에 보여 주는 200건을 넘긴다.
CROWD = 205
#: 이 이름으로 시작하는 고객의 글은 채널톡에 보내지 못한다.
SEND_FAILS = "전송실패"

SLIDING = {"product_name": "슬라이딩", "spec_rows": [{"spec_width": "3700", "spec_depth": "620", "spec_height": "2290"}],
           "options": {"lines": [{"key": "r4", "qty": 2}], "customs": []}}
HINGED = {"product_name": "몰딩 여닫이", "spec_rows": [{"spec_width": "1800", "spec_depth": "600", "spec_height": "2300"}],
          "options": {"state": "none"}}
LATER = {**HINGED, "options": {"state": "later"}}
CUSTOM = {**SLIDING, "options": {"lines": [{"key": "r8", "qty": 3}], "customs": [{"text": "선반 하나 더"}]}}
NO_WIDTH = {"product_name": "침대 붙박이장", "spec_rows": [], "options": {"lines": [{"key": "r7", "qty": 1}], "customs": []}}
BEFORE_PRICES = {"product_name": "슬라이딩", "spec_rows": SLIDING["spec_rows"], "option_detail": "거울 도어 둘"}


@dataclass(frozen=True)
class Plan:
    """주문 하나. `stage` 가 비면 협력사가 보낸 그대로 둔다."""

    name: str
    who: str = "a1"
    stage: str = ""
    drawing: str = ""  # RETURNED(고치는 중) · TRANSFERRED(보냄) · CONFIRMED(확인함)
    day: str = ""  # 우리가 정한 시공일
    wish: str = ""  # 협력사가 바라는 시공일
    items: tuple[dict[str, Any], ...] = field(default=(SLIDING,))
    measured: str = "2026-12-01"


#: 단가표를 저장하기 전에 보내 옵션 줄이 없는 주문
OLD_ORDERS = [
    Plan("옛 실측손님", items=(BEFORE_PRICES,)),  # 1 옵션이 빔, 확정 전
    Plan("옛 제작손님", stage="PRODUCTION", drawing="CONFIRMED", day="2026-12-28",
         items=(BEFORE_PRICES, {**BEFORE_PRICES, "product_name": "옛 이름 장"})),  # 2 옵션이 빔, 확정 뒤
]
ORDERS = [
    *OLD_ORDERS,
    Plan("실측 끝난손님", wish="2026-12-30", items=(SLIDING, HINGED)),  # 3 도면을 요청할 수 있음, 사진 · 도면 붙음
    Plan("실측 전손님", measured="2026-12-20", items=(NO_WIDTH,)),  # 4 아직 요청할 수 없음, 희망일 없음
    Plan("도면 기다리는손님", stage="DRAWING", wish="2026-12-31"),  # 5
    Plan("도면 고치는손님", stage="DRAWING", drawing="RETURNED", wish="2027-01-01"),  # 6 수정 요청함
    Plan("도면 온손님", stage="DRAWING", drawing="TRANSFERRED", items=(SLIDING, LATER)),  # 7 확인할 차례
    Plan("도면 확인한손님", stage="CONFIRM", drawing="CONFIRMED", wish="2026-12-30"),  # 8 "이대로 만들어 주세요" 차례
    Plan("제작 중손님", stage="PRODUCTION", drawing="CONFIRMED", day="2026-12-30", items=(CUSTOM, HINGED)),  # 9 금액 빈 줄
    Plan("시공 앞둔손님", stage="CONSTRUCTION", drawing="CONFIRMED", day="2026-12-24", items=(CUSTOM,)),  # 10 명세서 초안
    Plan("끝난손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-10", items=(SLIDING, HINGED)),  # 11 발행 · 문의 · 덜 받음
    Plan("AS 열린손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-01"),  # 12 발행 · 다 받음 · AS 진행 중
    Plan("AS 끝난손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-11-30"),  # 13 지난달 발행, AS 끝남
    Plan("고치는 중손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-11"),  # 14 발행본 + 수정본 초안
    Plan("고쳐 낸손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-11", items=(CUSTOM,)),  # 15 옛 것 취소 + 수정본
    Plan("취소된손님", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-12"),  # 16 취소한 명세서
    Plan("날짜 없는손님", stage="PRODUCTION", drawing="CONFIRMED"),  # 17 출고일이 없어 발행하지 못함
    Plan("새해손님", stage="PRODUCTION", drawing="CONFIRMED", day="2027-01-01"),  # 18 한꺼번에 발행할 것
    Plan("둘째 담당손님", who="a2", stage="DRAWING", wish="2026-12-30"),  # 19 담당이 다른 직원
    Plan(f"{SEND_FAILS} 실측", wish="2026-12-30"),  # 20
    Plan(f"{SEND_FAILS} 완료", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-09"),  # 21 명세서 없음
    Plan("나 실측손님", who="b1", wish="2026-12-30", items=(BEFORE_PRICES,)),  # 22 협력사 나
    Plan("나 도면손님", who="b1", stage="DRAWING", drawing="TRANSFERRED", items=(BEFORE_PRICES,)),  # 23
    Plan("나 끝난손님", who="b1", stage="COMPLETED", drawing="CONFIRMED", day="2026-12-10", items=(BEFORE_PRICES,)),  # 24 발행본
]


class Desk:
    """화면이 부르는 저장 주소로 주문을 만들고 옮긴다."""

    def __init__(self, ctx: Any) -> None:
        self.app, self.db, self.users = ctx.flask_app, ctx.db_session, ctx.users
        self.people = {key: (u.id, u.username, u.role) for key, u in {**ctx.users, "admin": ctx.user}.items()}

    def post(self, who: str, url: str, body: dict[str, Any] | None = None, method: str = "POST",
             **form: Any) -> dict[str, Any]:
        """`who` 가 저장한 답의 자료. `form` 을 주면 폼으로 보낸다. 실패하면 멈춘다."""
        client = self.app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"], sess["username"], sess["role"] = self.people[who]
        resp = client.open(url, method=method, **({"data": form} if form else {"json": body or {}}))
        if resp.status_code != 200:
            raise RuntimeError(f"{url} {resp.status_code} {resp.get_data(as_text=True)[:300]}")
        return resp.get_json()["data"]

    def send(self, number: int, plan: Plan) -> None:
        """주문을 보내고 계획한 단계로 옮긴다.

        품목 번호는 주문마다 새로 센다. 요청 목록에 미리 적을 수 있고, 주문이 늘어도 다른 주문의 번호가 그대로다.
        """
        body = {"customer_name": plan.name, "customer_phone": f"010-0000-{number:04}", "address": f"서울 어딘가 {number}",
                "measured_on": plan.measured if plan.stage else "", "measured_time": "오전 10시", "memo": "현관 좁음",
                "requested_construction_date": plan.wish, "requested_construction_time": "오전" if plan.wish else "",
                "items": list(plan.items)}
        numbers = count(int(f"{number}000", 16))
        with mock.patch.object(uuid, "os", SimpleNamespace(urandom=lambda size: next(numbers).to_bytes(size, "big"))):
            order_id = self.post(plan.who, "/api/partner/orders", body)["order_id"]
        if order_id != number:
            raise RuntimeError(f"{plan.name}: {number}번이어야 하는데 {order_id}번으로 만들어졌다")
        if plan.stage:
            self._move(order_id, plan)
        else:  # 실측일이 지난 채로 보내면 곧바로 도면 단계로 넘어간다. 실측 예정으로 남게 보낸 뒤에 채운다
            self.post(plan.who, f"/api/partner/orders/{order_id}/info",
                      {key: body[key] for key in ("customer_name", "customer_phone", "address")}
                      | {"measured_on": plan.measured, "measured_time": "오전 10시"}, method="PUT")

    def _move(self, order_id: int, plan: Plan) -> None:
        import models
        from foms.services.partners.item_options import confirm_partner_options

        order = self.db.get(models.Order, order_id)
        data = {**order.structured_data, "workflow": {"stage": plan.stage}}
        if plan.drawing:
            files = [{"key": f"orders/{order_id}/drawing/final_{no}.png", "filename": f"최종도면{no}.png"} for no in (1, 2)]
            for file in files:
                write_picture(file["key"])
            history = [{"action": "TRANSFER", "at": f"2026-12-{2 + order_id % 10:02}T10:00:00", "files": files}]
            if plan.drawing == "RETURNED":
                history.append({"action": "REQUEST_REVISION", "partner_org_id": order.partner_org_id,
                                "note": "가로를 10cm 줄여 주세요", "at": "2026-12-14T09:00:00", "by_user_name": "가 직원"})
            data |= {"drawing_status": plan.drawing, "drawing_current_files": files, "drawing_transfer_history": history,
                     "last_drawing_transfer": {"transferred_at": history[0]["at"]}}
        if plan.day:
            data["schedule"] = {"construction": {"date": plan.day, "time": "오전"}}
            order.erp_construction_date = plan.day
            self.db.add(models.OrderScheduleDate(order_id=order_id, kind="construction", date=plan.day, source="beta_schedule"))
        order.structured_data = data
        order.status = order.erp_stage_code = plan.stage
        self.db.flush()
        if plan.stage in ("PRODUCTION", "CONSTRUCTION", "COMPLETED"):
            confirm_partner_options(self.db, order, {}, None)
        self.db.commit()


def png(shade: int = 200) -> bytes:
    """작은 회색 그림."""
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (640, 420), (shade, shade, shade)).save(out, "PNG")
    return out.getvalue()


def write_picture(key: str) -> None:
    """올린 파일을 두는 임시 폴더에 그림을 놓는다."""
    path = Path(os.environ["UPLOAD_FOLDER"], key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png())


def _use_temp_uploads() -> None:
    """올린 파일이 저장소 폴더에 남지 않게 임시 폴더에 두게 한다."""
    import foms.services.storage as storage

    os.environ["UPLOAD_FOLDER"] = tempfile.mkdtemp(prefix="foms-qa-partner-")
    storage._storage_instance = None  # 먼저 만들어졌으면 새 폴더로 다시 만들게


def _hide_port_in_qr() -> None:
    """명세서 QR 에 든 주소에서 서버 번호를 뺀다. 그림이라 비교 도구가 번호를 가리지 못한다."""
    import segno

    make = segno.make
    segno.make = lambda content, **options: make(re.sub(r"(?<=127\.0\.0\.1):\d+", "", content), **options)


def _number_uploads_in_turn() -> None:
    """올린 파일의 저장 이름에 붙는 무작위 번호를 차례대로 매긴다.

    도면 수정 요청의 지문은 파일 이름까지 넣어 만든다. 이름이 무작위면 같은 코드로 두 번 돌려도 지문이 달라진다.
    """
    from foms.services import storage

    turn = count(1)
    storage.uuid = SimpleNamespace(uuid4=lambda: SimpleNamespace(hex=f"{next(turn):032x}"[::-1]))


def _pretend_channel_accepts() -> None:
    """채널톡 요청은 그대로 내보내 장부에 적히게 하고, 막혀서 실패하면 보낸 것으로 친다.

    받은 글 번호로 같은 글을 두 번 적었는지 가리므로, 보낼 때마다 다른 번호를 준다.
    """
    from foms.services import channel_client

    send, numbers = channel_client._put_native_function, count(1)
    for channel in ("", "qa"):
        channel_client._token_cache[channel] = ("qa-token", 4102444800.0)

    def put(payload: dict[str, Any], token: str) -> dict[str, Any]:
        try:
            return send(payload, token)
        except Exception:
            if SEND_FAILS in json.dumps(payload, ensure_ascii=False):
                raise
            return {"result": {"message": {"id": f"qa-message-{next(numbers)}"}}}

    channel_client._put_native_function = put


def _files(desk: Desk) -> None:
    """현장 사진 · 초안 도면은 협력사가 올리고, 완공 사진은 시공팀이 올린 것으로 바로 넣는다."""
    import models

    for form in ({"kind": "photo", "item_index": "0"}, {"kind": "draft"}):
        desk.post("a1", "/api/partner/orders/3/files", **form, file=(io.BytesIO(png()), f"{form['kind']}.png"))
    for order_id in (11, 12):
        for no in (1, 2):
            key = f"orders/{order_id}/construction/done_{no}.png"
            write_picture(key)
            desk.db.add(models.OrderAttachment(order_id=order_id, filename=f"완공{no}.png", file_type="image",
                                               category="construction", storage_key=key, file_size=1000))
            desk.db.commit()


def _repairs(desk: Desk, admin_id: int) -> None:
    """AS 를 두 건 접수하고 하나는 끝낸다. AS방에는 아직 보내지 않은 채로 둔다."""
    import models
    from foms.services.orders.as_cycle_service import AS_IN_PROGRESS, AS_RECEIVED, complete_as_cycle

    for order_id, text in ((12, "문이 잘 닫히지 않아요"), (13, "손잡이가 흔들려요")):
        desk.post("a1", f"/api/partner/orders/{order_id}/as", {"content": text, "defer_push": True})
        order = desk.db.get(models.Order, order_id)
        old = next(row["id"] for row in order.structured_data["shipment"]["as_log"] if row.get("type") == "reception")
        order.structured_data = json.loads(
            json.dumps(order.structured_data, ensure_ascii=False).replace(old, f"al_{order_id}"))
        desk.db.commit()
    complete_as_cycle(desk.db, order_id=13, actor_user_id=admin_id, note="손잡이를 새로 달았습니다", scope_hash="qa",
                      request_hash="qa", completed_date="2026-12-08", allow_from=(AS_RECEIVED, AS_IN_PROGRESS))
    desk.db.commit()


def _crowd(db: Any) -> None:
    """협력사 나의 옛 주문. 맨 뒤에 넣어 다른 주문의 번호가 밀리지 않게 한다."""
    import models

    db.add_all([models.Order(
        received_date="2026-01-02", customer_name=f"많은손님{n:03}", phone="010-0000-0000", address="서울 어딘가 1",
        product="붙박이장", status="COMPLETED", erp_stage_code="COMPLETED", is_erp_order=True, partner_org_id=2,
        erp_construction_date=f"2026-{1 + n % 6:02}-{1 + n % 28:02}",
        structured_data={"workflow": {"stage": "COMPLETED"}, "items": [],
                         "parties": {"customer": {"name": f"많은손님{n:03}", "phone": "010-0000-0000"}}})
        for n in range(CROWD)])
    db.commit()


def seed(ctx: Any) -> None:
    """사람 → 옵션이 빈 옛 주문 → 단가표 → 나머지 주문 → 파일 · AS · 돈 · 공지 차례로 심는다."""
    from foms.services.partners.logo import save_partner_logo
    from foms.services.storage import get_storage
    from werkzeug.datastructures import FileStorage

    import models

    _use_temp_uploads()
    _hide_port_in_qr()
    _number_uploads_in_turn()
    _pretend_channel_accepts()
    admin_id = ctx.user.id
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만. 서버를 돌리기 전에 되돌린다
    partner.people(ctx)
    desk = Desk(ctx)
    for number, plan in enumerate(ORDERS, 1):
        if number == len(OLD_ORDERS) + 1:
            ctx.db_session.add_all([ctx.user, *ctx.users.values()])
            partner.price_and_profile(ctx)
        desk.send(number, plan)
    _files(desk)
    _repairs(desk, admin_id)
    save_partner_logo(get_storage(), desk.db.get(models.PartnerOrg, 1),
                      FileStorage(io.BytesIO(png(90)), filename="logo.png"))
    desk.db.commit()
    partner_money.seed_money(desk.db, desk.people)
    partner_money.seed_notices(desk.db, desk.people)
    _crowd(desk.db)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    ctx.db_session.add_all([ctx.user, *ctx.users.values()])


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
