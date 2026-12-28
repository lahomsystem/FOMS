"""대기 장부 워커를 견줄 때 심는 자료 — 효과 종류마다, 장부 줄의 상태마다 하나씩.

줄 이름(`dedupe_key`)이 곧 붙잡는 갈래다(`qa:지우기-아홉번` = 아홉 번 실패한 뒤 한 번 더 하는 줄).
옛 코드와 새 코드 어느 쪽에서도 같은 자료가 되도록 `models` 말고는 부르지 않는다.
사람 이름 · 번호 · 주소는 모두 지어낸 것이다.
"""
from __future__ import annotations

import base64
import datetime
import uuid
from typing import Any

NAME, PHONE = "홍길동", "010-0000-0000"
#: 주소 글에 든 낱말로 가짜 카카오가 답을 고른다(`outside_answers`).
FOUND, NOWHERE, BROKEN = "서울 강남구 찾음로 1", "없는주소 1", "고장주소 1"
#: 지울 파일 이름에 든 낱말로 가짜 저장소가 답을 고른다.
FLAKY, DOWN, SLOW = "한번실패", "늘실패", "오래걸림"
PUSH_HOST = "push.example.test"
#: 처리기가 있는 효과 종류. 견주기는 이 종류마다 배달된 줄이 있는지 센다.
DELIVERED_TYPES = ("STORAGE_DELETE", "GEOCODE", "ALIMTALK_SEND", "REGIONAL_AUTO_SHARE", "MEAS_SAME_DAY_ALERT", "NOTIFICATION",
                   "CHANNEL_PUSH_RECORDED", "STAGE_NOTIFICATION", "LOGISTICS_NOTIFICATION", "HOLD_NOTIFICATION")


def push_keys(number: int) -> tuple[str, str, str]:
    """정해진 수에서 만든 웹푸시 열쇠 셋(비밀 값 · 공개 값 · auth). 파일에 열쇠를 글자로 두지 않으려고 그때그때 만든다."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    def plain(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    point = ec.derive_private_key(number, ec.SECP256R1()).public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return plain(number.to_bytes(32, "big")), plain(point), plain(number.to_bytes(16, "big"))


class Ledger:
    """장부 줄과 그 줄이 가리키는 것을 만든다. `now` 는 시간대 없는 UTC."""

    def __init__(self, db: Any, now: datetime.datetime) -> None:
        self.db, self.now = db, now

    def add(self, row: Any) -> Any:
        self.db.add(row)
        self.db.flush()
        return row

    def ago(self, **span: float) -> datetime.datetime:
        return self.now - datetime.timedelta(**span)

    def order(self, address: str = FOUND, structured: dict | None = None, **columns: Any) -> int:
        """주문 하나를 넣고 번호를 돌려준다."""
        import models

        made = {"received_date": datetime.date(2026, 12, 6), "customer_name": NAME, "phone": PHONE, "address": address,
                "product": "가구", "status": "ERPORDER", "is_erp_order": True, "created_at": self.ago(days=3),
                "structured_data": {"parties": {"customer": {"name": NAME, "phone": PHONE}},
                                    "items": [{"product_name": "여닫이", "quantity": 1, "price": 100000}], **(structured or {})}}
        return self.add(models.Order(**{**made, **columns})).id

    def event(self, order_id: int, name: str = "QA", /, **payload: Any) -> int:
        import models

        return self.add(models.OrderEvent(order_id=order_id, event_type=name, payload=payload, created_at=self.ago(hours=1))).id

    def put(self, name: str, effect: str, payload: dict | None = None, *, source: dict[str, int] | None = None,
            domain: str = "ORDER_EVENT", due: float = 0, **columns: Any) -> int:
        """장부 줄 하나. `due` 는 지금부터 몇 초 뒤에 할 일인지, `source` 는 부른 곳을 가리키는 칸."""
        import models

        source = source or {"order_event_id": self.event(self.some_order)}
        base = {"status": "PENDING", "attempts": 0, "created_at": self.ago(minutes=30), "schema_version": 1,
                "available_at": self.now + datetime.timedelta(seconds=due)}
        return self.add(models.DomainSideEffectOutbox(
            source_domain=domain, effect_type=effect, payload=payload or {}, dedupe_key=f"qa:{name}", **source, **{**base, **columns})).id

    @property
    def some_order(self) -> int:
        """부른 곳만 있으면 되는 줄이 함께 쓰는 주문."""
        if not hasattr(self, "_some_order"):
            self._some_order = self.order()
        return self._some_order


def leased(seconds: float, now: datetime.datetime, number: int) -> dict[str, Any]:
    """다른 워커가 빌려 간 줄의 칸. `seconds` 가 음수면 빌린 시간이 이미 지났다."""
    return {"status": "PROCESSING", "lease_owner_hash": f"{number:064x}", "lease_token": str(uuid.UUID(int=number)),
            "lease_expires_at": now + datetime.timedelta(seconds=seconds)}


def plant_storage(book: Ledger) -> None:
    """파일 지우기 — 되는 것 · 한 번 넘어지는 것 · 늘 넘어지는 것 · 마지막 차례 · 다시 쓰는 파일."""
    import models

    def delete(name: str, key: str, **more: Any) -> None:
        book.put(name, "STORAGE_DELETE", {"object_key": key}, **more)

    delete("지우기", "orders/1/attachments/plain.pdf")
    delete("지우기-목록그림", "orders/1/attachments/photo.jpg")
    book.put("지우기-이름없음", "STORAGE_DELETE")
    delete("지우기-한번실패", f"orders/1/{FLAKY}.pdf")
    delete("지우기-늘실패", f"orders/1/{DOWN}.pdf")
    delete("지우기-여덟번", f"orders/1/{DOWN}-8.pdf", attempts=8, last_error="옛 실패")
    delete("지우기-아홉번", f"orders/1/{DOWN}-9.pdf", attempts=9, last_error="옛 실패")
    used = "orders/1/attachments/used.pdf"
    kept = book.order(structured={"attachments": [{"key": used}]}, blueprint_image_url=used)
    book.add(models.OrderAttachment(order_id=kept, filename="used.pdf", file_type="file", storage_key=used))
    book.put("지우기-다시쓰는파일", "STORAGE_DELETE", {"object_key": used, "order_id": kept})
    draft = book.add(models.DrawingWizardPending(
        order_id=kept, owner_user_id=book.staff[0], object_key="wizard/1.png", state="DELETE_PENDING", expires_at=book.ago(hours=1)))
    book.put("지우기-도면임시", "STORAGE_DELETE", {"object_key": "wizard/1.png"}, domain="WIZARD_PENDING",
             source={"wizard_pending_id": draft.id})


def plant_geocode(book: Ledger) -> None:
    """주소를 좌표로 — 찾음 · 못 찾음 · 카카오 고장 · 주문 없음."""
    for name, address in (("좌표", FOUND), ("좌표-못찾음", NOWHERE), ("좌표-고장", BROKEN), ("좌표-주소없음", "")):
        order = book.order(address)
        book.put(name, "GEOCODE", {"order_id": order}, source={"order_event_id": book.event(order)})
    book.put("좌표-번호없음", "GEOCODE")
    book.put("좌표-없는주문", "GEOCODE", {"order_id": 999999})


def plant_messages(book: Ledger) -> None:
    """손님에게 가는 알림톡과 지방 자동 보내기. 받는 번호 끝자리로 가짜 발송사가 답을 고른다."""
    import models

    def visit(phone: str = PHONE, **more: Any) -> dict[str, Any]:
        return {"parties": {"customer": {"name": NAME, "phone": phone}},
                "schedule": {"measurement": {"date": "2026-12-18", "time": "10:00"}}, **more}

    for name, phone in (("알림톡", PHONE), ("알림톡-거절", "010-0000-0400"), ("알림톡-발송사고장", "010-0000-0500"),
                        ("알림톡-막힘", "010-0000-0999"), ("알림톡-번호없음", "")):
        order = book.order(structured=visit(phone), phone=phone)
        book.put(name, "ALIMTALK_SEND", {"order_id": order, "kind": "measure"}, provider_idempotency_key=f"qa:{name}")
    book.put("알림톡-일정없음", "ALIMTALK_SEND", {"order_id": book.order(), "kind": "measure"})
    book.add(models.SystemSetting(setting_key="regional_auto_share", setting_value={"enabled": True}, updated_at=book.now))
    for name, regional, status in (("지방", True, None), ("지방-아님", False, None), ("지방-보냄", True, "sent"),
                                   ("지방-보내다멈춤", True, "in_flight")):
        order = book.order(is_regional=regional)
        row = book.put(name, "REGIONAL_AUTO_SHARE", {"order_id": order, "trigger": "drawing_transfer"})
        if status:
            book.event(order, "SHARE_ALIMTALK", kind="bundle", outbox_id=row, status=status)


def plant_alerts(book: Ledger) -> None:
    """직원에게 가는 것 — 당일 실측 방 알림과 휴대폰 알림."""
    import models

    for name, day in (("당일실측", "2026-12-16"), ("당일실측-지난날", "2026-12-15"), ("당일실측-바뀜", "2026-12-16")):
        order = book.order(structured={"schedule": {"measurement": {"date": "2026-12-20" if "바뀜" in name else day}}})
        book.put(name, "MEAS_SAME_DAY_ALERT", {"order_id": order, "date": day, "notification_id": None})
    for name, minutes in (("폰알림", 2), ("폰알림-늦음", 45)):
        notice = book.add(models.Notification(
            order_id=book.some_order, notification_type="URGENT_MANUAL", target_type="USER", target_user_id=book.staff[0],
            is_urgent=True, title="긴급", message="확인해 주세요", is_read=False, created_at=book.ago(minutes=minutes)))
        for user in book.staff:
            book.add(models.NotificationUserState(notification_id=notice.id, user_id=user, recipient_source="USER"))
        event = book.add(models.NotificationEvent(notification_id=notice.id, event_type="CREATED", created_at=book.now))
        book.put(name, "NOTIFICATION", {"notification_id": notice.id}, domain="NOTIFICATION_EVENT",
                 source={"notification_event_id": event.id})
    book.put("폰알림-없는알림", "NOTIFICATION", {"notification_id": 999999})
    _, public, auth = push_keys(6789)
    for user, answer in zip(book.staff, ("201", "410", "500")):
        book.add(models.NotificationPushSubscription(user_id=user, endpoint=f"https://{PUSH_HOST}/{answer}/{user}", p256dh=public, auth=auth))
    book.add(models.Notice(title="쉬는 날 안내", body="금요일은 쉽니다", audience_staff_all=True, starts_at=book.ago(minutes=-6)))
    book.add(models.Notice(title="지난 안내", body="끝났습니다", audience_staff_all=True, starts_at=book.ago(days=2), ends_at=book.ago(days=1)))


def plant_states(book: Ledger) -> None:
    """장부 줄의 상태마다 하나씩 — 기록만 하는 것 · 처리기 없는 것 · 아직 때가 아닌 것 · 빌려 간 것 · 끝난 것 · 죽은 것."""
    for effect in DELIVERED_TYPES[-4:]:
        book.put(f"기록만-{effect}", effect, {"order_id": book.some_order})
    book.put("처리기없음", "CACHE_INVALIDATE", {"key": "a"})
    book.put("처리기없음-아홉번", "CACHE_INVALIDATE", {"key": "b"}, attempts=9)
    note = "CHANNEL_PUSH_RECORDED"
    book.put("이분뒤", note, due=120)
    book.put("빌려감-남음", note, attempts=1, **leased(90, book.now, 1))
    book.put("빌려감-지남", note, attempts=3, **leased(-5, book.now, 2))
    book.put("빌려감-지남-열번", note, attempts=10, **leased(-5, book.now, 3))
    for name, days in (("끝남", 1), ("끝남-28일", 28), ("끝남-31일", 31)):
        book.put(name, note, status="DONE", attempts=1, created_at=book.ago(days=days), completed_at=book.ago(days=days))
    for name, days in (("죽음-179일", 179), ("죽음-181일", 181)):
        book.put(name, note, status="DEAD", attempts=10, last_error="옛 실패", created_at=book.ago(days=days), dead_at=book.ago(days=days))


def plant_expired(book: Ledger) -> None:
    """만료 훑기가 새 줄을 만드는 것 — 올리다 만 파일과 저장하지 않은 초안. 아직 남은 것도 하나씩."""
    import models

    for name, hours in (("late", 1), ("fresh", -48)):
        book.add(models.UploadTicket(order_id=book.some_order, object_key=f"uploads/{name}.jpg", filename=f"{name}.jpg",
                                     file_type="image", state="ISSUED", expires_at=book.ago(hours=hours)))
        book.add(models.UploadDraft(order_id=book.some_order, kind="as_cycle", state="DRAFT",
                                    object_keys=[f"drafts/{name}-1.jpg", f"drafts/{name}-2.jpg"], expires_at=book.ago(hours=hours)))


#: 다른 워커가 남긴 살아 있음(종류 · 몇 초 전 · 함께 적은 것). 멎은 것 · 살아 있는 것 · 오래전에 없앤 것 · 쉬는 시간을 스스로 알린 것.
#: NAVER_ORDER_SYNC 는 알린 시간의 두 배는 넘고 세 배는 안 되며, NAVER_SETTLE_SYNC 는 아무리 묵어도 없앤 것으로 치지 않는 종류다.
OTHER_WORKERS = (
    ("NAVER_ORDER_SYNC", 4500, {"interval_seconds": 1800}), ("RQ_WORKER", 5, {}), ("CS_IMAGE_READ", 8 * 86400, {}), ("NOTIFICATION_ESCALATION", 86400, {}),
    ("NAVER_AUTO_DISPATCH", 5, {"interval_seconds": 20}), ("GEOCODE_SWEEP", 86400, {"interval_seconds": 60}), ("NAVER_SETTLE_SYNC", 9 * 86400, {}),
    ("CS_LOOP", 86400, {}), ("CS_REALTIME", 86400, {"interval_seconds": "모름"}),
    ("NIGHTLY_CRON", 80000, {"started_at": "2026-12-15T02:00:00+09:00"}))
#: 준비됨 판단에 주는 인자. 이 워커만 볼 때 · 답을 글로 받을 때 · 죽은 줄을 봐줄 때 · 다른 워커까지 볼 때 · 모르는 이름을 줄 때.
ASK = (("--json",), (), ("--json", "--max-dead", "99"), ("--json", "--kinds", ",".join(kind for kind, *_ in OTHER_WORKERS)),
       ("--json", "--kinds", "없는이름"))


def plant_heartbeats(book: Ledger) -> None:
    """다른 워커가 남긴 살아 있음. 이 워커의 것은 비워 둔다."""
    import models

    for kind, seconds, note in OTHER_WORKERS:
        at = book.ago(seconds=seconds)
        book.add(models.SideEffectWorkerHeartbeat(worker_kind=kind, last_heartbeat_at=at, metadata_json=note, updated_at=at))


def plant_all(db: Any, now: datetime.datetime) -> None:
    """모든 자료를 심는다."""
    import models

    book = Ledger(db, now)
    book.staff = [book.add(models.User(username=f"qa_worker_{n}", password="-", role="ADMIN", team="CS", name=f"시험직원{n}",
                                       is_active=True)).id for n in range(3)]
    for plant in (plant_storage, plant_geocode, plant_messages, plant_alerts, plant_states, plant_expired, plant_heartbeats):
        plant(book)
    db.commit()


def plant_crowd(db: Any, now: datetime.datetime, count: int) -> None:
    """워커 둘이 나눠 가질 파일 지우기 줄 `count` 개."""
    book = Ledger(db, now)
    for n in range(count):
        book.put(f"둘이-{n:02d}", "STORAGE_DELETE", {"object_key": f"crowd/{n:02d}.pdf"})
    db.commit()


def plant_slow(db: Any, now: datetime.datetime, name: str) -> None:
    """지우는 동안 빌린 시간이 지나 버리는 줄 `name` 과, 그 뒤에 기다리던 줄."""
    book = Ledger(db, now)
    book.put(name, "STORAGE_DELETE", {"object_key": f"slow/{name}-{SLOW}.pdf"})
    book.put(f"{name}-뒤", "STORAGE_DELETE", {"object_key": f"slow/{name}-next.pdf"})
    db.commit()


def take_over(db: Any, now: datetime.datetime, name: str) -> None:
    """줄 `name` 을 다른 워커가 방금 빌려 간 것으로 적는다."""
    import models

    db.query(models.DomainSideEffectOutbox).filter_by(dedupe_key=f"qa:{name}").update({"status": "PROCESSING", **leased(60, now, 9)})
    db.commit()
    db.remove()
