"""알림 준비물(`alerts.py`)이 심는 줄. 사람 이름 · 전화 · 주소는 모두 지어낸 것이다.

알림 번호는 `ALERTS` 에, 공지 번호는 `NOTICES` 에 적힌 차례대로 1 부터다. 주문 번호는 `ORDERS` 의 차례다.
시각은 모두 세계 표준시로 적는다. 견주기 도구의 '오늘'(12월 16일 낮 2시)은 표준시로 12월 16일 05시다.
"""
from __future__ import annotations

import base64
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from PIL import Image

NOW = datetime(2026, 12, 16, 4, 50)

#: 주문: 손님 · 단계 · 담당 · 주문 정보(`structured_data`)에 더할 칸 · 협력사 주문인지.
MEASURE = {"schedule": {"measurement": {"date": "2026-12-18", "time": "10:00"}}}
CONSTRUCTION = {"schedule": {"construction": {"date": "2026-12-19"}}}
SENT = {"alimtalk_measurement": {"sent_at": "2026-12-15T01:00:00", "to_masked": "010-****-0001", "message_id": "M4VTESTATA", "error": None}}
SENT_AS_TEXT = {"alimtalk_measurement": {"sent_at": "2026-12-15T01:00:00", "to_masked": "010-****-0001", "message_id": "M4VTESTLMS", "error": None}}
SENT_BEFORE = {"alimtalk_measurement": {**SENT["alimtalk_measurement"], "channel": "ATA", "channel_checked_at": "2026-12-15T01:02:00"}}
FAILED = {"alimtalk_measurement": {"sent_at": "2026-12-15T01:00:00", "message_id": None, "error": "balance"}}
ORDERS: tuple[tuple[str, str, str | None, str, dict[str, Any], bool], ...] = (
    ("시험손님하나", "MEASURE", "시험영업", "010-0000-0001", {**MEASURE, "parties": {"orderer": {"name": "라홈"}}}, False),
    ("시험손님둘", "DRAWING", "시험영업", "010-0000-0001", {**MEASURE, **SENT}, False),
    ("시험손님셋", "PRODUCTION", "시험프리", "010-0000-0001", {**CONSTRUCTION, **SENT_AS_TEXT}, False),
    ("시험손님넷", "CONSTRUCTION", None, "010-0000-0002", {**CONSTRUCTION, **FAILED}, False),
    ("시험손님다섯", "MEASURE", "시험영업", "", MEASURE, False),
    ("시험협력손님", "MEASURE", None, "010-0000-0001", MEASURE, True),
    ("시험손님일곱", "RECEIVED", "시험영업", "010-0000-0001", {}, False),
    ("시험손님여덟", "MEASURE", "시험영업", "010-0000-0002", {**MEASURE, **SENT_BEFORE}, False),
)

#: 알림: 종류 · 주문 · 제목 · 몇 분 전 · 받는 쪽 · 사실 · 받은 사람들(이름표 → 상태). 상태가 빈 dict 면 안 읽음.
Alert = tuple[str, int | None, str, int, dict[str, Any], dict[str, Any] | None, dict[str, dict[str, Any]]]
READ, KEPT = {"read_at": NOW}, {"read_at": NOW, "archived_at": NOW}
OPENED = {"read_at": NOW, "last_opened_at": NOW, "last_delivery_status": "opened"}
FAILED_PUSH = {"last_delivery_status": "push_failed"}
TEAM = {"target_type": "TEAM"}
USER = {"target_type": "USER"}
ALERTS: tuple[Alert, ...] = (
    ("DRAWING_TRANSFERRED", 2, "도면 도착", 5, {"target_manager_name": "시험영업"},
     {"kind": "drawing_transferred", "actor_name": "시험도면", "count": 3}, {"sales": {}, "admin": {}, "two_devices": READ}),
    ("DRAWING_REVISION", 2, "도면 수정 요청", 12, {**TEAM, "target_team": "DRAWING"}, None, {"drawing": {}, "admin": READ}),
    ("SHIPMENT_ORDER_CHANGED", 3, "시공일이 바뀌었어요", 25, {**TEAM, "target_team": "SHIPMENT"},
     {"kind": "shipment_date_changed", "date_from": "2026-12-18", "date_to": "2026-12-19", "actor_name": "시험상담장"},
     {"shipment": FAILED_PUSH, "admin": {}}),
    ("PRODUCTION_ORDER_CHANGED", 3, "생산 주문 변경", 40, {**TEAM, "target_team": "PRODUCTION"},
     {"kind": "construction_date", "date_from": "2026-12-18", "date_to": "2026-12-19"}, {"production": {}, "admin": OPENED}),
    ("INSTALLER_ASSIGNED", 4, "시공이 배정됐어요", 55, USER, None, {"installer": {}}),
    ("CS_DRAFT_READY", None, "상담 초안이 준비됐어요", 58, {**TEAM, "target_team": "CS"}, None, {"cs_manager": {}}),
    ("URGENT_MENTION", 2, "급한 호출", 8, {**USER, "is_urgent": True, "message": "도면을 먼저 봐 주세요"},
     {"kind": "urgent_call", "actor_name": "시험상담장"}, {"sales": {}}),
    ("URGENT_MENTION", 3, "급한 호출", 70, {**USER, "is_urgent": True, "message": "출고 시간을 확인해 주세요"},
     {"kind": "urgent_call", "actor_name": "시험상담장"}, {"shipment": {"escalated_at": NOW - timedelta(minutes=30)}, "drawing": {"ack_at": NOW, "read_at": NOW}}),
    ("URGENT_ESCALATION", 3, "급한 호출을 아직 확인하지 않았어요", 30, {"target_type": "ROLE", "target_role": "MANAGER"},
     {"kind": "escalated", "minutes": 40, "owner_name": "시험출고", "source_type": "URGENT_MENTION"}, {"cs_manager": {}, "admin": {}}),
    ("ERP_ORDER_CHANGED", 2, "주문 내용이 바뀌었어요", 60 * 14, {**TEAM, "target_team": "DRAWING"},
     {"kind": "order_content_changed", "fields": ["치수", "색상"], "actor_name": "시험영업"}, {"drawing": {}, "admin": {}}),
    ("ERP_ORDER_CHANGED", 4, "담당이 빈 주문이 바뀌었어요", 60 * 15, {"target_manager_name": None}, None, {"admin": {}}),
    ("PARTNER_ORDER_CREATED", 6, "협력사 새 주문", 60 * 16, {**TEAM, "target_team": "CS"}, None, {"cs_manager": {}, "admin": KEPT}),
    ("PARTNER_CONSTRUCTION_DATE", 6, "시공일이 정해졌어요", 60 * 17, USER, None, {"partner": {}}),
    ("ANNOUNCEMENT", None, "내일 아침 회의가 있어요", 60 * 20, {"target_type": "ALL", "message": "아침 9시 1층 회의실"}, None,
     {"sales": {}, "drawing": READ, "admin": {}, "viewer": {}, "two_devices": {}}),
    ("DRAFT_NOT_REGISTERED", None, "아직 등록하지 않은 주문이 있어요", 60 * 26, USER,
     {"kind": "draft_not_registered", "draft_key": "new.0000000000000001", "step": 3}, {"sales": {}}),
    ("DRAWING_TRANSFERRED", 3, "받은 사람 줄이 없는 옛 알림", 60 * 24 * 6, {"target_manager_name": "시험프리"}, None, {}),
    ("DRAWING_TRANSFERRED", 2, "읽은 옛 알림", 60 * 24 * 7, {"target_manager_name": "시험영업", "is_read": True}, None, {}),
    ("PARTNER_NOTICE", None, "협력사 화면이 바뀌었어요", 60 * 2, {**USER, "message": "주문 넣는 화면이 새로워졌어요"}, None, {"partner": {}}),
)

#: 공지: 제목 · 받는 쪽 · 그 밖의 칸 · 사람마다 본 것(이름표 → r 읽음, a 확인).
#: 관리자 · 영업 · 상담장은 창으로 뜨는 공지를 모두 확인했다. 창이 떠 있으면 그 밑의 단추를 누를 수 없다. 창은 나머지 사람으로 본다.
Post = tuple[str, dict[str, Any], dict[str, Any], dict[str, str]]
DAY = timedelta(days=1)
NOTICES: tuple[Post, ...] = (
    ("모두에게 띄우는 공지", {"audience_staff_all": True}, {"display_mode": "POPUP", "push_sent_at": NOW - DAY}, {"sales": "a", "drawing": "r", "admin": "a", "cs_manager": "a"}),
    ("위에 붙인 목록 공지", {"audience_staff_all": True}, {"pinned": True}, {"sales": "r"}),
    ("상담팀 공지", {"audience_staff_teams": ["CS", "DRAWING"]}, {"display_mode": "POPUP", "body": "첫 줄\n둘째 줄 <b>굵게</b> https://example.com/"}, {"cs_manager": "a"}),
    ("협력사 모두 공지", {"audience_partner_all": True}, {"display_mode": "POPUP"}, {}),
    ("한 협력사 공지", {"audience_partner_org_ids": [1]}, {}, {"partner": "a"}),
    ("기간이 지난 공지", {"audience_staff_all": True, "audience_partner_all": True}, {"ends_at": NOW - DAY}, {"sales": "a"}),
    ("아직 시작 전 공지", {"audience_staff_all": True}, {"starts_at": NOW + DAY, "ends_at": NOW + 5 * DAY, "display_mode": "POPUP"}, {}),
    ("지운 공지", {"audience_staff_all": True}, {"deleted_at": NOW}, {}),
    ("사진 공지", {"audience_staff_all": True}, {"display_mode": "POPUP", "_photos": 3}, {"sales": "a", "admin": "a", "cs_manager": "a"}),
)
PUSH_HOST = "push.example.com"
PHOTO_KEY = "notices/images/202612/{0:032x}.png"

#: 못 보낸 알림톡: 주문 · 종류 · 까닭 · 대기열 상태(없으면 None) · 더할 칸. 화면이 두 쪽이 되도록 뒤에 같은 것을 더 넣는다.
MISSES: tuple[tuple[int, str, str, str | None, dict[str, Any]], ...] = (
    (1, "ALIMTALK_FAILED", "network", "PENDING", {}), (4, "ALIMTALK_FAILED", "balance", "DEAD", {}),
    (5, "ALIMTALK_FAILED", "no_valid_phone", None, {"manual": True}), (2, "ALIMTALK_FAILED", "template_mismatch", "PROCESSING", {}),
    (2, "SHARE_ALIMTALK", "invalid_phone", None, {"kind": "drawing"}), (3, "SHARE_SMS", "auth", None, {"kind": "estimate"}),
    (3, "SHARE_SMS", "in_flight", None, {"kind": "bundle"}), (7, "ALIMTALK_FAILED", "처음 보는 까닭", None, {}),
)


def seed_orders(db: Any) -> None:
    """주문 여덟. 여섯째만 협력사 주문이다."""
    import models

    for customer, stage, manager, phone, extra, is_partner in ORDERS:
        parties = {"customer": {"name": customer, "phone": phone}, **extra.get("parties", {})}
        data = {"workflow": {"stage": stage}, **extra, "parties": {"manager": {"name": manager}, **parties}}
        db.add(models.Order(received_date="2026-12-10", customer_name=customer, phone=phone, address="서울 어딘가 1", product="붙박이장",
                            status=stage, is_erp_order=True, erp_stage_code=stage, manager_name=manager, structured_data=data,
                            partner_org_id=1 if is_partner else None))
        db.flush()


def seed_alerts(db: Any, users: dict[str, Any]) -> None:
    """알림과, 사람마다의 읽음 · 보관 · 확인."""
    import models

    for kind, order_id, title, minutes, target, facts, states in ALERTS:
        sent_at, target = NOW - timedelta(minutes=minutes), dict(target)
        if target.get("target_type") == "USER":
            target["target_user_id"] = users[next(iter(states))].id
        row = models.Notification(notification_type=kind, order_id=order_id, title=title, facts=facts, created_at=sent_at,
                                  created_by_user_id=users["cs_manager"].id, created_by_name=users["cs_manager"].name,
                                  **{"message": f"{title} 본문", **target})
        db.add(row)
        db.flush()
        source = {"USER": "target_user", "TEAM": "target_team", "ROLE": "target_role", "ALL": "target_all"}.get(row.target_type, "target_manager_name")
        for label, state in states.items():
            db.add(models.NotificationUserState(notification_id=row.id, user_id=users[label].id, recipient_source=source,
                                                created_at=sent_at, updated_at=sent_at, **state))
            db.flush()


def seed_devices(db: Any, users: dict[str, Any]) -> None:
    """알림을 켠 휴대폰. 한 사람은 둘, 한 사람은 끊겼고, 나머지는 켜지 않았다."""
    import models

    devices = (("admin", "android", None), ("sales", "ios", None), ("two_devices", "android", None), ("two_devices", "desktop", None),
               ("cut_off", "android", NOW - DAY), ("shipment", "android", None))
    for number, (label, platform, revoked_at) in enumerate(devices, 1):
        db.add(models.NotificationPushSubscription(
            user_id=users[label].id, endpoint=f"https://{PUSH_HOST}/send/{number}", p256dh=device_key(number),
            auth=base64.urlsafe_b64encode(bytes([number]) * 16).decode().rstrip("="), platform=platform, browser="chrome",
            device_label=f"시험 기기 {number}", permission_state="granted", last_seen_at=NOW - timedelta(hours=number),
            revoked_at=revoked_at, created_at=NOW - 3 * DAY, updated_at=NOW - DAY))
        db.flush()


def device_key(number: int) -> str:
    """휴대폰이 보내는 것과 꼴이 같은 공개 열쇠. 같은 번호면 늘 같다."""
    point = ec.derive_private_key(1000 + number, ec.SECP256R1()).public_key()
    return base64.urlsafe_b64encode(point.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)).decode().rstrip("=")


def seed_notices(db: Any, users: dict[str, Any], admin: Any) -> None:
    """공지와, 사람마다의 읽음 · 확인."""
    import models

    for number, (title, audience, more, seen) in enumerate(NOTICES):
        more = dict(more)
        written_at, photos = NOW - timedelta(days=9 - number), more.pop("_photos", 0)
        notice = models.Notice(title=title, created_by_user_id=admin.id, created_by_name=admin.name, created_at=written_at,
                               updated_at=written_at, images=[_photo(n) for n in range(1, photos + 1)],
                               **{"body": f"{title} 본문", **audience, **more})
        db.add(notice)
        db.flush()
        for label, mark in seen.items():
            db.add(models.NoticeAck(notice_id=notice.id, user_id=users[label].id, read_at=NOW, ack_at=NOW if mark == "a" else None,
                                    created_at=NOW))
            db.flush()


def copy_seen(db: Any, of: Any, to: Any) -> None:
    """한 사람이 받은 알림과 본 공지를 다른 사람에게도 똑같이 넣는다."""
    import models

    for table in (models.NotificationUserState, models.NoticeAck):
        for row in db.query(table).filter_by(user_id=of.id).order_by(table.id).all():
            kept = {column.name: getattr(row, column.name) for column in table.__table__.columns if column.name not in ("id", "user_id")}
            db.add(table(user_id=to.id, **kept))
            db.flush()


def _photo(number: int) -> dict[str, Any]:
    """사진과 작은 그림을 올리는 폴더에 그려 두고 공지에 적을 칸을 돌려준다."""
    key = PHOTO_KEY.format(number)
    small, height = key.replace(".png", "_thumb.png"), 400 + 40 * number
    for name, size in ((key, (640, height)), (small, (160, height // 4))):
        path = Path(os.environ["UPLOAD_FOLDER"], name)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, (60 * number, 120, 200)).save(path)
    return {"key": key, "thumb_key": small, "name": f"시험사진{number}.png", "width": 640, "height": height, "size": 1000 * number}


def seed_misses(db: Any, sender: Any) -> None:
    """못 보낸 알림톡과, 그것을 다시 보내려고 기다리는 줄."""
    import models

    repeated = tuple((1, "ALIMTALK_FAILED", "network", "DEAD", {"manual": n % 2 == 0}) for n in range(60))
    for number, (order_id, kind, why, waiting, more) in enumerate(MISSES + repeated):
        key, at = f"alimtalk:test:{number}", NOW - timedelta(hours=3 * number + 1)
        payload = {"dedupe_key": key, **({"error": why} if kind == "ALIMTALK_FAILED" else {"status": "failed", "error": why}), **more}
        if why == "in_flight":
            payload["status"] = why
        event = models.OrderEvent(order_id=order_id, event_type=kind, payload=payload, created_by_user_id=sender.id, created_at=at)
        db.add(event)
        db.flush()
        if waiting:
            db.add(models.DomainSideEffectOutbox(
                source_domain="ORDER_EVENT", order_event_id=event.id, effect_type="ALIMTALK_SEND", payload={"order_id": order_id},
                provider_idempotency_key=key, dedupe_key=key, status=waiting, attempts=1, available_at=at, created_at=at,
                dead_at=at if waiting == "DEAD" else None))
            db.flush()
