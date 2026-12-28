"""공지 쓰기 화면이 보낸 값을 다듬은 결과와 거절하는 차례가 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import itertools

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.notice_board.service import payload as new
from foms.services.notices import payload as old
from models import PartnerOrg
from tests.support.db_fixture import db  # noqa: F401 — 시험이 이름으로 받는 준비물

GOOD = {"title": " 안내 ", "body": " 글 \n", "audience": {"staff_all": True}, "display_mode": " popup ", "pinned": "on"}
MISSING = object()
#: 칸마다 넣어 볼 값. 둘씩 함께 틀리게 넣어 어느 거절이 먼저 나는지도 본다.
VALUES = {
    "title": [MISSING, None, "  ", "가" * 200, "가" * 201, 7],
    "body": [MISSING, None, "가" * 20000, "가" * 20001],
    "audience": [MISSING, None, [], "글", {}, {"staff_all": "1", "staff_teams": "글", "partner_org_ids": "글"}, {"staff_teams": ["SALES", "MEASURE", "CS"]},
                 {"staff_teams": ["없는팀"], "partner_org_ids": ["글"]}, {"staff_teams": "글"}, {"partner_all": True, "partner_org_ids": [999]},
                 {"partner_org_ids": [1, "1", 2]}, {"partner_org_ids": [999]}, {"partner_org_ids": ["글"]}, {"partner_org_ids": 1}],
    "display_mode": [MISSING, None, "LIST", "x"],
    "pinned": [MISSING, "0", 1],
    "starts_at": [None, "", "2026-12-18T09:00", "글"],
    "ends_at": [None, "2026-12-18T09:00", "2026-12-18T08:59", "2026-12-18T09:01", "글"],
    "images": [None, [], "글", [{"key": "x"}], [1], [{}] * 30],
}


@pytest.fixture
def both(db):  # noqa: F811 — 불러온 준비물을 이름으로 받는다
    """값 하나를 옛 코드와 새 코드에 넣고 답(또는 거절하는 글)과 오간 SQL 을 견준다."""
    db_session.add_all([PartnerOrg(name="가나가구"), PartnerOrg(name="다라가구")])
    db_session.commit()

    def told(home, value):
        said = []

        def note(conn, cursor, statement, parameters, *rest):
            said.append((statement, str(parameters)))

        event.listen(engine, "before_cursor_execute", note)
        try:
            return home.parse_notice_payload(db_session, value), said
        except home.NoticeInputError as error:
            return str(error), said
        finally:
            event.remove(engine, "before_cursor_execute", note)

    def compare(value):
        before, after = told(old, value), told(new, value)
        assert after == before, value
        if isinstance(after[0], dict):
            assert list(after[0]) == list(before[0])
        return after[0]

    return compare


def _with(*changes) -> dict:
    out = dict(GOOD)
    for name, value in changes:
        out.pop(name, None)
        if value is not MISSING:
            out[name] = value
    return out


def test_every_value_and_pair_same(both):
    singles = [(name, value) for name, values in VALUES.items() for value in values]
    answers = [both(_with(one)) for one in singles]
    answers += [both(_with(a, b)) for a, b in itertools.combinations(singles, 2) if a[0] != b[0]]
    refused = {one for one in answers if isinstance(one, str)}
    assert len(refused) >= 12 and any(isinstance(one, dict) for one in answers), refused


@pytest.mark.parametrize("value", [None, [], "글", 1, {}])
def test_shape_same(both, value):
    assert isinstance(both(value), str)
