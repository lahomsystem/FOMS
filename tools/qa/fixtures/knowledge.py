"""회사 지식(지식 카드 · 승인 대기 · 물어보기 · 문장으로 고치기 · 온톨로지) 준비물.

여는 사람이 갈리는 구역이라 계정이 많다. 화면은 모두 새 화면(`BRAIN_UI`)이다. 문장으로 고치기와 주문 칸 스위치는
`SWITCHED_ON` 에 든 사람만 켠다. `plain_admin` 과 `plain_manager` 는 끈 채로 둔다. 로그인하지 않은 사람은 `guest` 로 들어가 나온 뒤 부른다(주소 목록 첫머리의 `POST /logout`).

항목과 연결은 `knowledge_items.py`, 제안 · 질문 · 고치기 묶음은 `knowledge_changes.py`, 가짜 AI 와 가짜 임베딩은
`knowledge_fakes.py` 가 만든다.
실행: python -m tools.qa.fixtures.knowledge --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import json
import os
from typing import Any

from tools.qa.fixtures import knowledge_fakes

LOGINS = {
    "cs_manager": {"username": "qa_kn_cs", "role": "MANAGER", "team": "CS", "name": "시험상담장"},
    "drawing_manager": {"username": "qa_kn_drawing", "role": "MANAGER", "team": "DRAWING", "name": "시험도면장"},
    "plain_manager": {"username": "qa_kn_production", "role": "MANAGER", "team": "PRODUCTION", "name": "시험생산장"},
    "plain_admin": {"username": "qa_kn_admin", "role": "ADMIN", "team": None, "name": "시험관리"},
    "staff": {"username": "qa_kn_staff", "role": "STAFF", "team": "CS", "name": "시험상담"},
    "sales": {"username": "qa_kn_sales", "role": "MANAGER", "team": "SALES", "name": "시험영업장"},
    "partner": {"username": "qa_kn_partner", "role": "STAFF", "team": None, "name": "시험협력직원"},
    "guest": {"username": "qa_kn_guest", "role": "STAFF", "team": "CS", "name": "시험손님"},
}
ENV = {**knowledge_fakes.KEYS, **knowledge_fakes.NO_RELAY}
SWITCHES = ("ACTIONS", "BRAIN_CHANGE_REQUEST", "CELL_PC", "CELL_TABLET", "CELL_MOBILE")
SWITCHED_ON = ("cs_manager", "drawing_manager", "staff", "guest")
#: 이 환경 변수를 주면 새 화면만 켜고 나머지 접목판 스위치는 모두 끈다.
ONLY_SCREENS = "KNOWLEDGE_ONLY_SCREENS"
#: 주문까지 읽는 답은 관리자 · 상담팀장 · 직원만 켠다. 도면팀장은 끈 채로 둔다.
ORDER_READERS = ("cs_manager", "staff", "guest")
PARTNER_NAME = "시험협력사"


def _people(ctx: Any) -> None:
    """협력사 소속을 채우고, 접목판 스위치를 켤 사람을 정한다. 스위치는 요청마다 환경 변수에서 읽는다."""
    import models

    org = models.PartnerOrg(name=PARTNER_NAME)
    ctx.db_session.add(org)
    ctx.db_session.flush()
    ctx.users["partner"].role, ctx.users["partner"].partner_org_id = "PARTNER", org.id
    ctx.db_session.commit()
    os.environ.update(FOMS_GRAFT_BRAIN_UI_ENABLED="1", FOMS_GRAFT_BRAIN_UI_COHORT="all")
    for names, labels in ((SWITCHES, SWITCHED_ON), (("ERP_READ",), ORDER_READERS)):
        cohort = ",".join(str(user.id) for user in (ctx.user, *(ctx.users[label] for label in labels)))
        for name in names:
            os.environ[f"FOMS_GRAFT_{name}_ENABLED"], os.environ[f"FOMS_GRAFT_{name}_COHORT"] = "1", cohort


def _steady_sessions() -> None:
    """로그인 표지를 늘 같은 값으로 만든다. 로그아웃하면 표지가 사용자 줄에 남아, 무작위 값이면 옛 줄과 새 줄이 늘 다르다."""
    from foms.services.security import session_guard

    session_guard.new_session_id = lambda: "qa-session"


def _settings(db: Any) -> None:
    """물어보기를 직원 모두에게 열고 비용 한도를 넣는다. 의미 검색도 켠다."""
    from foms.services.brain.chat_settings import DEFAULTS, SETTINGS_KEY
    from models import SystemSetting

    value = {**DEFAULTS, "enabled": True, "stage": "all", "daily_cap_usd": "5.00", "gap_enabled": True,
             "brain_embeddings_enabled": True, "embed_daily_cap_usd": "1.00"}
    db.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value=value, description="준비물"))
    db.commit()


def seed(ctx: Any) -> None:
    """계정 → 항목 → 제안 → 질문 → 고치기 묶음 → 벡터 차례로 심고 번호를 로그에 적는다."""
    from foms.services.datetime_kst import now_utc_naive
    from tools.qa.fixtures import knowledge_changes, knowledge_items

    knowledge_fakes.install()
    knowledge_fakes.steady_clocks()
    _steady_sessions()
    _people(ctx)
    _settings(ctx.db_session)
    now = now_utc_naive().replace(second=0, microsecond=0)
    seeder = knowledge_items.Seeder(ctx.db_session, ctx.user, now)
    knowledge_items.calculator(now)
    knowledge_items.items(seeder)
    numbers = {"proposals": knowledge_changes.proposals(seeder),
               "questions": knowledge_changes.questions(seeder, ctx.users),
               "requests": knowledge_changes.requests(seeder, ctx.users),
               "vectors": knowledge_items.vectors(ctx.db_session, now)}
    if os.environ.get(ONLY_SCREENS):
        os.environ.update({f"FOMS_GRAFT_{name}_ENABLED": "0" for name in (*SWITCHES, "ERP_READ")})
    print("KNOWLEDGE " + json.dumps(numbers, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
