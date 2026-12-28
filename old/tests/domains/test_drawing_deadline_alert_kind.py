"""도면 마감 알림 종류(``DRAWING_DEADLINE_DUE``) 등록 — 폰 P1 · 빠른 배달 · 링크 두 곳(폰 · 벨 목록) · 배너 글(설계서 2026-11-22 §9-5)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from foms.services.notifications import drawing_deadline_alert as alert
from foms.services.notifications import push_sender
from foms.services.notifications.drawing_deadline_push import drawing_deadline_push_text
from foms.services.notifications.link_target import open_target

# --------------------------------------------------------------------------- #
# 종류 등록 — 폰 P1 · 빠른 배달 · 링크 두 곳 · 배너 글
# --------------------------------------------------------------------------- #
def test_폰_P1_목록과_링크_두_곳(app):
    from foms.api.notifications import _resolve_notification_deep_link as bell_link

    assert alert.NOTIFICATION_TYPE == "DRAWING_DEADLINE_DUE" and alert.NOTIFICATION_TYPE in push_sender._DEFAULT_P1_TYPES
    notif = SimpleNamespace(id=5, notification_type="DRAWING_DEADLINE_DUE", is_urgent=False, order_id=7,
                            title="오늘 도면 마감이에요", message="#7 김가짜 · 붙박이장 — 가짜시 010-1234-5678")
    assert push_sender._should_push(notif) and push_sender._urgency(notif) == "high"
    assert open_target(notif, None, None, phone=True).url == "/erp/drawing-workbench/7"
    assert bell_link(notif, {})["deep_link_url"] == "/erp/drawing-workbench/7"
    payload = push_sender._build_payload(notif, "김가짜")
    assert payload["title"] == "오늘 도면 마감입니다"
    assert payload["body"] == "김가짜 #7 · 오늘까지 도면이 생산으로 내려와야 합니다"  # 합니다체 · 이름 번호가 본문 맨 앞(2026-12-17)
    assert payload["data"]["deep_link"] == "/erp/notifications/5/open"  # 폰은 열람 길로(다른 일꾼 몫 push_sender 의 링크 규칙)
    notif.title = "아무 글 010-0000-0000"  # 알려진 제목이 아니면 일반 제목(알림 글은 배너에 안 싣는다)
    assert push_sender._build_payload(notif, "")["title"] == "도면 마감 알림"
    assert "010" not in json.dumps(push_sender._build_payload(notif, ""), ensure_ascii=False)


def test_모은_알림은_주문_번호_없이_작업실_목록을_연다(app):
    from foms.api.notifications import _resolve_notification_deep_link as bell_link

    notif = SimpleNamespace(id=6, notification_type="DRAWING_DEADLINE_DUE", is_urgent=False, order_id=None,
                            title="도면이 안 내려온 주문 12건", message="오늘 마감 12건이에요.\n#7 김가짜 — 010-1234-5678")
    assert open_target(notif, None, None, phone=True).url == "/erp/drawing-workbench"
    assert open_target(notif, None, None, phone=False).url == "/erp/drawing-workbench"
    assert bell_link(notif, {})["deep_link_url"] == "/erp/drawing-workbench"
    payload = push_sender._build_payload(notif, "")
    assert payload["title"] == "도면이 안 내려온 주문 12건"
    assert payload["body"] == "오늘 마감이거나 마감이 지났습니다. 눌러서 도면 작업실을 여세요"
    assert "김가짜" not in json.dumps(payload, ensure_ascii=False)


@pytest.mark.parametrize("title", ["도면이 안 내려온 주문 3건 010-0000-0000", "김가짜 도면이 안 내려온 주문 3건",
                                   "도면이 안 내려온 주문 3건\n", "도면이 안 내려온 주문 0건", "도면이 안 내려온 주문 건"])
def test_모은_제목은_정해진_꼴일_때만_폰에_싣는다(title):
    assert drawing_deadline_push_text(title, None, "")[0] == "도면 마감 알림"
