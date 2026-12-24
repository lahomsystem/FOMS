"""정산 · 완료 준비물이 함께 쓰는 계정. 이름은 모두 지어낸 것이다.

준비물 모듈은 `LOGINS = people.LOGINS` 를 내놓고, `seed` 맨 앞에서 `people.finish(ctx)` 를 부른다.
`LOGINS` 칸만으로 못 만드는 것(협력사 소속 · 프리랜서 요율 · AS 담당 · 꺼진 계정)은 `finish` 가 채운다.
관리자는 준비물 틀이 따로 만든다.
"""
from __future__ import annotations

from typing import Any

LOGINS = {
    "accounting": {"username": "qa_accounting", "role": "MANAGER", "team": "ACCOUNTING", "name": "시험회계장"},
    "accounting_staff": {"username": "qa_accounting_staff", "role": "STAFF", "team": "ACCOUNTING", "name": "시험회계"},
    "cs_manager": {"username": "qa_cs_manager", "role": "MANAGER", "team": "CS", "name": "시험상담장"},
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "시험영업"},
    "production": {"username": "qa_production", "role": "STAFF", "team": "PRODUCTION", "name": "시험생산"},
    "installer": {"username": "qa_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": "시험시공"},
    "as_installer": {"username": "qa_as_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": "시험기사"},
    "freelancer": {"username": "qa_freelancer", "role": "STAFF", "team": "SALES", "name": "시험프리"},
    "viewer": {"username": "qa_viewer", "role": "VIEWER", "team": None, "name": "시험보기"},
    "partner": {"username": "qa_partner", "role": "STAFF", "team": None, "name": "시험협력직원"},
    "inactive": {"username": "qa_inactive", "role": "STAFF", "team": "SALES", "name": "시험퇴사"},
}
PARTNER_NAME = "시험협력사"
FREELANCER_START = "2026-01"


def finish(ctx: Any) -> None:
    """계정마다 `LOGINS` 에 없는 칸을 채우고 저장한다."""
    import models
    from foms.services.sales_commission.settings import save_freelancer

    db, users = ctx.db_session, ctx.users
    org = models.PartnerOrg(name=PARTNER_NAME)
    db.add(org)
    db.flush()
    users["partner"].role, users["partner"].partner_org_id = "PARTNER", org.id
    users["as_installer"].as_installer = True
    users["inactive"].is_active = False
    db.commit()
    rate = {"effective_month": FREELANCER_START, "lahom_bp": 300, "haud_bp": 200, "personal_bp": 500}
    save_freelancer(db, users["freelancer"].id,
                    {"match_name": users["freelancer"].name, "start_month": FREELANCER_START,
                     "tax_type": "WITHHOLD_3_3", "active": True, "rate": rate},
                    base_version=0, actor_user_id=ctx.user.id)
    db.commit()


def seed(ctx: Any) -> None:
    """계정만 있는 서버를 띄운다."""
    finish(ctx)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
