"""협력사 준비물의 바탕 — 협력사 셋과 계정, 단가표, 명세서 양식 정보, 빼는 폭 단추. 이름과 값은 모두 지어낸 것이다.

로그인 이름표
    admin(기본 관리자) · cs(명세서를 다루는 상담팀) · sales(권한 없는 영업) · shipment(출고팀)
    a1 · a2(협력사 가) · b1 · b2(협력사 나)
    standin(다른 관리자. 목록 첫 줄에서 `POST /switch-user/5` 로 협력사 가 화면에 대신 들어간다)
    guest(협력사 나의 셋째. 한 번 부른 뒤 관리자가 `POST /admin/partners/users/10/toggle` 로 끄면 로그인이 풀려,
          그다음부터는 로그인하지 않은 사람이 된다. 로그아웃은 저장되는 표지가 실행마다 달라 견줄 수 없다)
`off`(꺼 둔 협력사의 계정)와 `left`(꺼 둔 계정)는 로그인되지 않으니 목록에서 부르지 않는다.

번호: 협력사 가 1 · 나 2 · 꺼 둔 곳 3. 계정은 관리자 1번 다음에 `LOGINS` 차례대로 2번부터.
단가표는 협력사 가에만 있다(1번 옛 판 · 2번 지금 판). 빼는 폭 단추도 협력사 가에만 있다.
주문과 돈까지 있어야 하면 `partner_work` 를 쓴다.
실행: python -m tools.qa.fixtures.partner --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import serve

#: 협력사 역할은 소속 회사가 있어야 저장된다. 계정이 먼저 만들어지므로 `people` 이 회사를 만든 뒤 역할을 바꾼다.
LOGINS = {
    "cs": {"username": "qa_cs", "role": "STAFF", "team": "CS", "name": "시험상담"},
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "시험영업"},
    "shipment": {"username": "qa_shipment", "role": "STAFF", "team": "SHIPMENT", "name": "시험출고"},
    "a1": {"username": "qa_a1", "role": "STAFF", "team": None, "name": "가 직원"},
    "a2": {"username": "qa_a2", "role": "STAFF", "team": None, "name": "가 둘째"},
    "b1": {"username": "qa_b1", "role": "STAFF", "team": None, "name": "나 직원"},
    "b2": {"username": "qa_b2", "role": "STAFF", "team": None, "name": "나 둘째"},
    "off": {"username": "qa_off", "role": "STAFF", "team": None, "name": "꺼둔곳 직원"},
    "guest": {"username": "qa_guest", "role": "STAFF", "team": None, "name": "나갈 사람"},
    "standin": {"username": "qa_standin", "role": "ADMIN", "team": None, "name": "대신 들어갈 관리자"},
    "left": {"username": "qa_left", "role": "STAFF", "team": None, "name": "그만둔 직원"},
}
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0"}

#: 협력사 칸과 그 협력사에 딸린 계정(이름표 → 연락처)
ORGS: list[tuple[dict[str, Any], dict[str, str | None]]] = [
    ({"name": "시험협력사 가", "biz_reg_no": "000-00-00001", "contact_name": "가 담당", "contact_phone": "010-0000-0001"},
     {"a1": "010-0000-0011", "a2": None, "left": None}),
    ({"name": "시험협력사 나"}, {"b1": "010-0000-0021", "b2": "010-0000-0022", "guest": None}),
    ({"name": "시험협력사 꺼둠", "is_active": False}, {"off": None}),
]


def _row(key: str, name: str, price: int, **more: Any) -> dict[str, Any]:
    """단가표 한 줄. 적지 않은 칸은 개수로 세는 옵션 값이다."""
    item = {"key": key, "name_col": 0, "price_col": 1, "role": "option", "unit": "개", "kind": "count", "cond": {},
            "partner_label": "", "pick_names": [name], "for_products": [], "pickable": True, **more}
    return {"cells": [name, price], "items": [item]}


def _product(key: str, name: str, price: int, middle: str, big: str = "붙박이장", **more: Any) -> dict[str, Any]:
    """자로 값을 매기는 제품 줄."""
    return _row(key, name, price, role="product", kind="ja", unit="자", tree=[big, middle], **more)


def price_sheet(raised: int = 0) -> dict[str, Any]:
    """단가표 한 판. `raised` 는 제품 단가에 더할 돈이다(옛 판과 지금 판의 값이 다르게)."""
    products = [
        _product("r1", "여닫이 / 몰딩, 무몰딩", 90000 + raised, "여닫이", pick_names=["몰딩 여닫이", "무몰딩 여닫이"]),
        _product("r2", "슬라이딩", 98000 + raised, "슬라이딩"),
        _product("r3", "침대 붙박이장", 87000 + raised, "특수"),
        _product("r10", "드레스룸 ㄱ자", 81000 + raised, "ㄱ자", "드레스룸"),
    ]
    options = [
        _row("r4", "슬라이딩 거울 도어", 176000, unit="짝"),
        _row("r5", "측면 EP 마감 (폭 300mm 이하)", 31000, kind="band", pick_names=["측면 마감판(EP)"],
             cond={"dim": "depth", "max": 300, "group": "EP"}),
        _row("r6", "측면 EP 마감 (폭 301~800mm)", 62000, kind="band", pick_names=["측면 마감판(EP)"],
             cond={"dim": "depth", "min": 301, "group": "EP"}),
        _row("r7", "침대 프레임 Q", 765000, for_products=["침대 붙박이장"]),
        _row("r8", "라인 조명 추가 (1m 당)", 43000, unit="m"),
        _row("r9", "여닫이 통 추가 (한통)", 200000, unit="통", pickable=False),
    ]
    return {"schema": 1, "brand": "시험", "seq": 20, "retired": [], "tree_order": ["붙박이장", "드레스룸"], "categories": [
        {"id": "c0", "side": "left", "title": "기본 제품 가격", "headers": ["제품명", "자당 단가"],
         "types": ["text", "price"], "layout": {}, "rows": products},
        {"id": "c1", "side": "right", "title": "제품 추가 옵션", "headers": ["품목", "추가 금액"],
         "types": ["text", "price"], "layout": {}, "rows": options},
    ]}


PROFILE = {
    "supplier": {"name": "시험공급사", "ceo": "시험대표", "biz_no": "000-00-00000", "address": "서울 어딘가 1",
                 "biz_type": "제조", "biz_item": "가구", "phone": "02-000-0000",
                 "accounts": "시험은행 000-0000-0000\n가짜은행 111-1111-1111", "doc_prefix": "QA", "pay_deadline": "다음 달 10일",
                 "caution": "시험용 문서입니다."},
    "receiver": {"ceo": "가 대표", "address": "서울 어딘가 2", "biz_type": "도소매", "biz_item": "가구", "doc_prefix": "GA"},
}
WIDTH_PRESETS = [{"name": "스타일러 5벌", "minus": 680, "product": "슬라이딩"}, {"name": "기둥", "minus": 300, "product": ""}]


def keep_off_the_network() -> None:
    """바깥으로 가는 요청을 연결하기 전에 막는다. 무엇을 보내려 했는지는 비교 도구가 이미 적은 뒤다.

    준비물 서버의 바깥 막기는 이 컴퓨터 안으로 가는 연결을 놓아준다. 프록시가 이 컴퓨터 안에 있으면 바깥으로 가는
    요청도 안쪽 연결로 보여 그대로 나가므로, 요청이 가려는 주소를 보고 한 번 더 막는다.
    """
    from urllib3.connectionpool import HTTPConnectionPool

    connect = HTTPConnectionPool._get_conn

    def guarded(self: Any, *args: Any, **options: Any) -> Any:
        if self.host not in ("127.0.0.1", "localhost", "::1"):
            raise OSError(f"준비물: 바깥 연결 막음 {self.host}")
        return connect(self, *args, **options)

    HTTPConnectionPool._get_conn = guarded


def use_partial_unique_rules(db: Any) -> None:
    """"켜진 것만 하나" 같은 조건부 유일 규칙을 SQLite 에도 조건째로 다시 만든다.

    모델은 조건을 PostgreSQL 몫으로만 적어 두었다. SQLite 는 조건을 빼고 만들어서, 담당을 바꾸면 옛 담당 줄과 부딪쳐
    운영에서는 나지 않는 500 이 난다.
    """
    from db import Base

    bind = db.get_bind()
    if bind.dialect.name != "sqlite":
        return
    for table in Base.metadata.tables.values():
        for index in table.indexes:
            where = index.dialect_options["postgresql"]["where"]
            if index.unique and where is not None and index.dialect_options["sqlite"]["where"] is None:
                index.dialect_options["sqlite"]["where"] = where
                index.drop(bind)
                index.create(bind)


def _give_partners_token(app: Any) -> None:
    """협력사 계정의 첫 화면 답에도 저장할 때 쓰는 보안 토큰을 싣는다.

    비교 도구는 로그인한 뒤 `/` 의 글에서 토큰을 찾는데, 협력사는 거기서 `/partner` 로 보내져 토큰을 받지 못한다.
    토큰이 없으면 저장이 모두 토큰 검사에서 막혀, 협력사 문지기와 저장 코드를 하나도 견주지 못한다.
    """
    from flask import request
    from foms.services.request_write_guard import generate_csrf_token

    def add_token(response: Any) -> Any:
        if request.path == "/" and response.headers.get("Location", "").endswith("/partner"):
            response.set_data(response.get_data() + f'<meta name="csrf-token" content="{generate_csrf_token()}">'.encode())
        return response

    app.after_request(add_token)


def people(ctx: Any) -> None:
    """협력사를 만들고 계정을 잇는다. 꺼 둔 협력사와 꺼 둔 계정도 하나씩 둔다."""
    import models

    keep_off_the_network()
    use_partial_unique_rules(ctx.db_session)
    _give_partners_token(ctx.flask_app)
    db, users = ctx.db_session, ctx.users
    for columns, members in ORGS:
        org = models.PartnerOrg(**columns)
        db.add(org)
        db.flush()
        for label, phone in members.items():
            user = users[label]
            user.role, user.partner_org_id, user.contact_phone = "PARTNER", org.id, phone
    users["left"].is_active = False
    db.commit()


def price_and_profile(ctx: Any) -> None:
    """협력사 가의 단가표 두 판과 양식 정보, 빼는 폭 단추를 저장한다. 협력사 나에는 아무것도 없다."""
    from foms.services.partners.price_list import save_price_list
    from foms.services.partners.statement_profile import save_profile
    from foms.services.partners.width_presets import save_presets

    db = ctx.db_session
    old = save_price_list(db, 1, price_sheet(), label="10월판", effective_from="2026-10-01", base_id=None,
                          user_id=ctx.user.id)
    save_price_list(db, 1, price_sheet(1000), label="12월판", effective_from="2026-12-01", base_id=old.id,
                    user_id=ctx.user.id)
    save_profile(db, 1, PROFILE, base_version=0)
    save_presets(db, 1, WIDTH_PRESETS, base_version=0)
    db.commit()


def seed(ctx: Any) -> None:
    """사람과 단가표만 있고 주문은 없는 서버를 띄운다."""
    people(ctx)
    price_and_profile(ctx)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
