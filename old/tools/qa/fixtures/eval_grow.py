"""'고친 답 시험 문제' 확인 화면의 준비물 — 지어낸 상담 차례 다섯 줄(여쭘 3 · 넣은 문제 2)을 심고 ADMIN 으로 AI 직원 탭을 연다.

설계서 docs/specs/2026-12-15-ai-eval-grow-from-corrections_SPEC.md U3. 글은 모두 지어낸 것이다(실제 손님 글 없음).
실행: python -m tools.qa.fixtures.eval_grow --db <파일> --egress-log <파일> [--port N]  →  /brain?tab=agents 에서 상담 AI 를 고른다.
"""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import serve
from tools.qa.fixtures.brain_ask import seed as brain_seed

ROWS = (  # (질문, AI 초안, 직원 답, 판정 코드 · 상태)
    ("실측은 무료인가요?", "네, 주문 주시면 실측 방문 드립니다. 실측 뒤 취소하시면 예약금은 돌려 드리지 않습니다.",
     "최소 수량 5개를 구매하시거나 아래 번호로 전화 예약을 주시면 실측 방문을 진행해 드립니다.\n[전화]", "fail_conflict,pass", "pending"),
    ("문은 몇 개로 들어가나요?", "7도어와 8도어 두 가지로 안내드린 견적입니다. 골라 주시면 됩니다.",
     "기본은 7도어이고, 8도어일 때도 함께 안내드렸습니다. 결정은 실측 날 해 주시면 됩니다.", "fail_promise,fail_unanswered", "pending"),
    ("이 사진처럼 만들 수 있나요?", "네, 가능합니다. 원하시는 크기를 알려 주세요.",
     "(사진 · 파일 첨부)\n이 모양이면 가능합니다.", "fail_unanswered,photo", "pending"),
    ("붙박이장과 화장대는 어떻게 주문하나요?", "문 방식이 여닫이인지 슬라이딩인지 알려 주시겠어요?",
     "3000mm 면 원하시는 모델을 30cm 단위로 10개 구매해 주시면 됩니다.", "fail_unanswered", "auto"),
    ("옵션 빼면 금액이 달라지나요?", "실측 뒤 최종 금액이 정해집니다.",
     "요청하신 대로 정확하게 견적을 안내드렸습니다. 어떤 부분이 궁금하신지 알려 주시겠어요?", "fail_conflict", "auto"),
)


def seed(ctx: Any) -> None:
    from foms.services.ai_staff import evals as store
    from foms.services.ai_staff import evals_grow
    from foms.services.cs_agent import settings as cs_settings
    from models import CsAgentTurn, SystemSetting

    brain_seed(ctx)
    db = ctx.db_session
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    items, added = [], []
    for n, (question, draft, staff, code, state) in enumerate(ROWS, start=1):
        row = CsAgentTurn(brand="LAHOM", chat_id=f"qa-grow-{n}", last_user_message_id=f"qa-grow-m-{n}", state="posted",
                          masked_question=question, masked_context="지어낸 앞 대화", masked_draft=draft, staff_reply_masked=staff,
                          outcome="edited", created_at=now - datetime.timedelta(hours=n))
        db.add(row)
        db.flush()
        items.append({"id": row.id, "state": state, "code": code, "at": now.isoformat()})
        if state == "auto":
            added.append(row.id)
    db.merge(SystemSetting(setting_key=evals_grow.POOL_KEY, setting_value={"items": items, "day": "", "checks": 0, "done": False}))
    db.merge(SystemSetting(setting_key=store.SETTINGS_KEY, setting_value={
        "cap_usd": "10", "past_size": 3, "risk_size": 3, "past_target_pct": 50, "added_ids": added}))
    db.merge(SystemSetting(setting_key=cs_settings.SETTINGS_KEY, setting_value=dict(cs_settings.DEFAULTS)))
    db.commit()


if __name__ == "__main__":
    serve(seed)
