"""승인 대기 '지식이 없는 질문' 요약 — 서버는 저장된 요약 한 줄을 싣고(없으면 None), 화면 글은 많은 순 세 묶음 한 줄."""
from __future__ import annotations

import datetime

from db import db_session
from models import SystemSetting
from foms.services.brain import inbox as inbox_mod
from foms.services.brain.case_link import SUMMARY_KEY
from foms.services.brain.scope import viewer_of
from tests.domains.test_brain_review_js import NODE, _node
from tests.support.brain_review_support import review_world
from tests.support.brain_support import NOW

LATER = NOW + datetime.timedelta(minutes=5)
SUMMARY = {"total": 132, "groups": [{"label": "설치 일정", "count": 31, "last": "2026-12-12"},
                                    {"label": "색상 변경", "count": 22, "last": "2026-12-11"},
                                    {"label": "AS", "count": 9, "last": "2026-12-02"},
                                    {"label": "배송", "count": 5, "last": "2026-12-01"}]}


def test_inbox_carries_stored_summary(app):
    admin = review_world(db_session)["people"]["admin"]
    db_session.add(SystemSetting(setting_key=SUMMARY_KEY, setting_value=SUMMARY))
    db_session.commit()
    assert inbox_mod.inbox(db_session, viewer_of(admin), now=LATER)["no_knowledge"] == SUMMARY


def test_inbox_without_summary_row_is_none(app):
    admin = review_world(db_session)["people"]["admin"]
    assert inbox_mod.inbox(db_session, viewer_of(admin), now=LATER)["no_knowledge"] is None


@NODE
def test_no_knowledge_text_keeps_server_order_top_three():
    got = _node("[r.noKnowledgeText(data.s), r.noKnowledgeText(null), r.noKnowledgeText({total: 0, groups: []})]", {"s": SUMMARY})
    assert got == ["지식이 없는 질문 132건 · 설치 일정 31건 · 색상 변경 22건 · AS 9건", "", ""]
