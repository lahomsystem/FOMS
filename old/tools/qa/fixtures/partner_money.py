"""협력사 준비물 가운데 명세서 · 입금 · 문의 · 공지. `partner_work` 가 주문을 다 심은 뒤 부른다.

명세서 번호: 1 = 10번 주문의 초안(금액이 빈 줄 있음), 2 = 11번 발행본(빼는 폭 · 문의 둘 · 덜 받음), 3 = 12번 발행본(다 받음,
협력사가 확인함), 4 = 13번 발행본(지난달), 5 · 6 = 14번 발행본과 고치는 중인 수정본, 7 · 8 = 15번 취소된 옛 것과 수정본,
9 = 16번 취소, 10 = 24번 발행본(협력사 나), 11 = 17번 초안(출고일 없음).
문의 번호: 1 = 답한 것, 2 = 답을 기다리는 것(둘 다 명세서 2). 입금 번호: 1 = 명세서 3에 맞춰 받은 것, 2 = 명세서를 고르지 않아
여러 장에 나뉘는 것, 3 = 지운 것, 4 = 협력사 나의 것.
공지 번호: 1 = 전체에게 뜨는 창, 2 = 가에게만 목록으로, 3 = 나에게만, 4 = 직원에게만, 5 = 가가 이미 확인한 것.
"""
from __future__ import annotations

import copy
import datetime
from typing import Any

#: 창으로 뜨고 확인을 눌러야 하는 공지와 목록에만 있는 공지
NOTICES = [
    {"title": "연말 출고 안내", "body": "31일은 오전에만 출고합니다.", "audience": {"partner_all": True}, "display_mode": "POPUP"},
    {"title": "가만 보는 안내", "body": "새 단가표를 봐 주세요.", "audience": {"partner_org_ids": [1]}, "display_mode": "LIST",
     "pinned": True},
    {"title": "나만 보는 안내", "body": "사업자 정보를 알려 주세요.", "audience": {"partner_org_ids": [2]}, "display_mode": "POPUP"},
    {"title": "직원 회식", "body": "금요일 저녁입니다.", "audience": {"staff_all": True}, "display_mode": "LIST"},
    {"title": "이미 본 안내", "body": "지난 안내입니다.", "audience": {"partner_org_ids": [1]}, "display_mode": "POPUP"},
]


def _lines(stmt: Any, wanted: Any) -> list[str]:
    """`wanted(줄)` 이 참인 줄의 자리("묶음-줄")."""
    return [f"{g}-{n}" for g, group in enumerate(stmt.groups, 1) for n, line in enumerate(group["lines"], 1) if wanted(line)]


def _issue(db: Any, order_id: int, staff: int, width: int = 0) -> Any:
    """초안을 열어 빈 금액을 채우고 발행한다. `width` 를 주면 첫 줄의 가로에서 그만큼 뺀다."""
    import models
    from foms.services.partners import statements

    draft = statements.open_draft(db, db.get(models.Order, order_id), staff)
    edits: list[dict[str, Any]] = [{"ref": ref, "amount": 50000} for ref in _lines(draft, lambda line: line.get("amount") is None)]
    if width:
        edits.append({"ref": "1-1", "width_minus": width, "width_reason": "기둥"})
    if edits:
        statements.save_draft(db, draft.id, edits, draft.version)
    issued = statements.issue(db, draft.id, staff)
    db.commit()
    return issued


def seed_money(db: Any, people: dict[str, tuple[int, str, str]]) -> None:
    """명세서를 상태마다 한 장씩, 입금과 문의를 갈래마다 한 건씩 심는다."""
    import models
    from foms.services.partners import payments, statement_partner, statements

    staff, maker = people["cs"][0], people["a1"][0]
    statements.open_draft(db, db.get(models.Order, 10), staff)
    db.commit()
    owing, paid, _old, fixing = (_issue(db, 11, staff, width=300), _issue(db, 12, staff), _issue(db, 13, staff),
                                 _issue(db, 14, staff))
    statements.start_revision(db, fixing.id, staff, "단가를 잘못 넣었습니다")
    db.commit()
    wrong = _issue(db, 15, staff)
    fixed = statements.start_revision(db, wrong.id, staff, "선반 금액을 고쳤습니다")
    statements.issue(db, fixed.id, staff)
    db.commit()
    statements.void(db, _issue(db, 16, staff).id, staff, "두 번 나갔습니다")
    db.add(models.PartnerStatement(
        partner_org_id=2, order_id=24, doc_no="QB-20261210-01", statement_date=datetime.date(2026, 12, 10), status="ISSUED",
        groups=copy.deepcopy(owing.groups), total=owing.total, supply=owing.supply, vat=owing.vat, prev_balance=0,
        after_balance=owing.total, issued_at=datetime.datetime(2026, 12, 10, 5), issued_by=staff, created_by=staff))
    db.commit()
    statements.open_draft(db, db.get(models.Order, 17), staff)
    db.commit()

    asked = statement_partner.ask(db, owing, maker, "1-1", "가로가 왜 줄었나요?")
    statement_partner.answer(db, asked.id, staff, "기둥만큼 뺐습니다.")
    statement_partner.ask(db, owing, maker, None, "합계를 다시 봐 주세요.")
    statement_partner.mark_viewed(paid)
    statement_partner.ack(paid, maker)
    for org_id, raw in ((1, {"paid_on": "2026-12-05", "amount": paid.total, "memo": "12월분", "statement_id": paid.id}),
                        (1, {"paid_on": "2026-12-14", "amount": owing.total // 2 + 700000, "memo": "나눠 받음"}),
                        (1, {"paid_on": "2026-12-15", "amount": 10000, "memo": "잘못 적음"}),
                        (2, {"paid_on": "2026-12-11", "amount": 100000, "memo": "나 입금"})):
        last = payments.record_payment(db, org_id, raw, staff)
        if raw["memo"] == "잘못 적음":
            payments.void_payment(db, last.id, staff, "다른 회사 입금")
    db.commit()


def seed_notices(db: Any, people: dict[str, tuple[int, str, str]]) -> None:
    """협력사 종에 뜨는 알림과 공지를 심는다. 마지막 공지는 가의 첫 계정이 이미 확인했다.

    가의 둘째 계정은 모두 확인했다. 안 읽은 글은 창으로 떠서 화면을 덮으므로, 단추를 누르는 장면은 이 계정으로 본다.
    """
    import models
    from foms.services.notices.admin import create_notice
    from foms.services.partners.notices import ack_partner_notice, create_partner_notice, pending_partner_notices

    admin = db.get(models.User, people["admin"][0])
    create_partner_notice(db, title="새 화면 안내", message="도면을 화면에서 확인할 수 있습니다.", actor_user_id=admin.id,
                          actor_name=admin.name, apply=True)
    made = [create_notice(db, admin, notice) for notice in NOTICES]
    seen = datetime.datetime(2026, 12, 15, 1)
    db.add(models.NoticeAck(notice_id=made[-1].id, user_id=people["a1"][0], read_at=seen, ack_at=seen))
    reader = db.get(models.User, people["a2"][0])
    db.add_all(models.NoticeAck(notice_id=notice.id, user_id=reader.id, read_at=seen, ack_at=seen) for notice in made)
    for notice in pending_partner_notices(db, reader):
        ack_partner_notice(db, reader, notice["id"])
    db.commit()
