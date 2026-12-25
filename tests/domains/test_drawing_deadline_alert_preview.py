"""도면 마감 알림 미리 보기 명령(``tools/ops/drawing_deadline_alert_preview.py``) — 읽기만(설계서 2026-11-22 §9-8 · §11)."""
from __future__ import annotations

import datetime
import json
import re
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.notifications import drawing_deadline_alert as alert
from tests.domains.test_loop_heartbeat_wiring import _REPO_ROOT, _load
from tests.support.drawing_deadline_seed import at, enable, make_order, rows, run, seed_world, state, statements


@pytest.fixture
def world(app):
    return seed_world()


# --------------------------------------------------------------------------- #
# 미리 보기 명령 — 읽기만
# --------------------------------------------------------------------------- #
def test_미리_보기는_아무것도_쓰지_않는다(world, monkeypatch, capsys):
    preview = _load(_REPO_ROOT / "tools" / "ops" / "drawing_deadline_alert_preview.py")
    monkeypatch.delenv(alert.ENABLED_ENV, raising=False)  # 스위치와 상관없이 돈다
    monkeypatch.setenv(alert.ONLY_USERS_ENV, str(world["sales"]))
    has = make_order("카가짜", "2026-11-25", assignees=((world["draw"], "장가짜"),))
    none = make_order("타가짜", "2026-11-25", status="PENDING")
    late = make_order("파가짜", "2026-11-24", assignees=((world["draw"], "장가짜"),))  # 마감 11/20 지남
    with statements() as seen:
        got = preview.build_preview(db_session, datetime.date(2026, 11, 23))
    assert seen and not [s for s in seen if not s.startswith("SELECT")]
    assert rows() == [] and state() == {}
    kinds = sorted((i["order_id"], i["kind"]) for i in got["items"])
    assert kinds == sorted([(has, "am"), (none, "am"), (late, "late")])
    item = next(i for i in got["items"] if i["order_id"] == none)
    assert item["fallback"] and item["admins"] == ["관가짜"] and item["drawing"] == ["도가짜", "장가짜"]
    assert item["skipped"] == ["관가짜", "도가짜", "장가짜"] and item["status"] == "도면 담당 없음 · 영업 이가짜"
    text = preview.render_report(got)
    assert f"#{none} 오늘 마감" in text and "카가짜" not in text and "010" not in text
    # 허용 목록의 한 사람이 주문 셋을 알림 하나로 받는다
    assert [(m["to"], m["orders"], m["title"]) for m in got["messages"]] == [("이가짜", 3, "도면이 안 내려온 주문 3건")]
    assert "→ 이가짜 · 주문 3건이 든 알림 하나 · 도면이 안 내려온 주문 3건" in text
    monkeypatch.setattr(preview, "_make_readonly_session",
                        lambda url: (db_session, SimpleNamespace(dispose=lambda: None)))
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    assert preview.main(["--date", "2026-11-23", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["date"] == "2026-11-23"
    assert preview.main(["--date", "2026-11-28"]) == 0 and "영업일이 아니라" in capsys.readouterr().out
    assert rows() == [] and state() == {}


def test_미리_보기의_글은_실제로_보낸_글과_고객_이름만_다르다(world, monkeypatch):
    preview = _load(_REPO_ROOT / "tools" / "ops" / "drawing_deadline_alert_preview.py")
    enable(monkeypatch)
    for customer, day in (("카가짜", "2026-11-25"), ("타가짜", "2026-11-24")):
        make_order(customer, day, assignees=((world["draw"], "장가짜"),))
    make_order("파가짜", "2026-11-25", assignees=((world["draw2"], "도가짜"),), manager="영가짜")
    before = preview.build_preview(db_session, datetime.date(2026, 11, 23))
    assert before["already_sent"] is False
    run(at("2026-11-23", 8, 2))
    sent = [(n.title, re.sub("[카타파]가짜", "(고객)", n.message)) for n in rows()]
    assert [(m["title"], m["body"]) for m in before["messages"]] == sent and len(sent) == 4
    after = preview.build_preview(db_session, datetime.date(2026, 11, 23))
    assert after["already_sent"] is True and "오늘 알림은 이미 나갔어요" in preview.render_report(after)
