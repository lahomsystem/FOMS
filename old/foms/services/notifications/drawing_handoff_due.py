"""시공일이 다가왔는데 아직 생산으로 안 넘긴 주문 알림 — 도면팀에게 하루 한 번(2026-12-16).

고객컨펌(CONFIRM)이 끝나도 단계는 고객컨펌에 머물고, 생산으로 넘기는 일은 도면팀이 최종 도면을 올린 뒤 직접 한다.
그 손이 늦으면 공장은 시공일 직전까지 그 주문을 모른다. 그래서 시공일이 오늘 ~ 모레(:data:`DAYS_AHEAD`)인데 아직
고객컨펌 단계인 주문을 도면팀에게 알린다.

* 받는 사람: 도면 담당자(``assignments.drawing_assignee_user_ids``). 담당이 없으면 도면팀 전체.
* 때: KST :data:`SEND_HOUR` 시 이후 첫 바퀴. 워커 알림 루프(1분, ``run_notification_escalation``)에 얹는다 — 새 서비스 · cron 없음.
* 한 번만: 주문마다 하루 한 번. 알린 열쇠(``주문id:날짜``)는 SystemSetting :data:`STATE_KEY` 에 남기고, 그 줄을 잠근 같은
  트랜잭션에서 알림을 만든다(워커가 둘이어도 두 번 안 간다). 다음 날에도 아직 안 넘겼으면 다시 알린다.
* 푸시 링크는 도면 작업실 그 주문(``link_target.open_target``).
"""
from __future__ import annotations

import copy
import datetime
import re
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_kst
from foms.services.notifications.facts import make_facts
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from models import Notification, Order, SystemSetting

STATE_KEY = "drawing_handoff_due_state"
NOTIFICATION_TYPE = "DRAWING_HANDOFF_DUE"
TITLE = "아직 생산으로 안 넘긴 주문"
SEND_HOUR = 9
#: 시공일이 오늘부터 이 날 수 뒤까지인 주문을 알린다(오늘 · 내일 · 모레).
DAYS_AHEAD = 2
#: 알린 열쇠를 남겨 두는 날 수(지난 열쇠는 지운다).
KEEP_DAYS = 7
#: 고객컨펌 단계 코드(``drawing_workbench_read_model.CONFIRM_STAGE_CODES`` 와 같은 값).
CONFIRM_STAGE_CODES = ("CONFIRM", "고객컨펌")
_SKIP_STATUSES = ("CANCELLED", "DELETED", "ON_HOLD", "DRAFT")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def _customer_name(order: Any) -> str:
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    customer = parties.get("customer") if isinstance(parties, dict) else None
    return str(customer.get("name") or "").strip() if isinstance(customer, dict) else ""


def build_message(order: Any, on_date: datetime.date) -> str:
    """알림 본문 — "시공일이 12/17인데 아직 생산으로 넘기지 않았어요 · 반올림건축 #6385"."""
    customer = _customer_name(order)
    tail = f"{customer} #{order.id}" if customer else f"#{order.id}"
    return f"시공일이 {on_date.month}/{on_date.day}인데 아직 생산으로 넘기지 않았어요 · {tail}"


def _candidates(db: Any, today: datetime.date) -> list[tuple[Order, datetime.date]]:
    floor, ceil = today.isoformat(), (today + datetime.timedelta(days=DAYS_AHEAD)).isoformat()
    orders = db.query(Order).filter(
        Order.active_filter(),
        Order.is_erp_order.is_(True),
        Order.erp_stage_code.in_(CONFIRM_STAGE_CODES),
        Order.erp_construction_date >= floor,
        Order.erp_construction_date <= ceil,
    ).all()
    out = []
    for order in orders:
        raw = str(order.erp_construction_date or "").strip()
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        meta = sd.get("meta") if isinstance(sd.get("meta"), dict) else {}
        if order.status in _SKIP_STATUSES or meta.get("draft") is True or not _DATE_RE.match(raw):
            continue
        out.append((order, datetime.date.fromisoformat(raw)))
    return sorted(out, key=lambda pair: (pair[1], pair[0].id))


#: 알림 사실 칸 종류 — ``facts.FACT_KINDS`` 에 이 이름이 올라오기 전에는 칸을 못 적고(None) 알림만 만든다.
_FACT_KIND = "drawing_handoff_due"


def _facts(on_date: datetime.date) -> Optional[dict]:
    """알림 사실 칸(시공일). 못 적어도 알림은 만든다."""
    try:
        return make_facts(_FACT_KIND, date=on_date.isoformat())
    except ValueError:
        return None


def _rows_for(order: Order, message: str, on_date: datetime.date) -> list[Notification]:
    customer = _customer_name(order)
    title = f"{TITLE} — {customer}" if customer else TITLE  # 종 목록 제목 '무슨 일 — 고객 이름'
    common = dict(order_id=order.id, notification_type=NOTIFICATION_TYPE, title=title, message=message,
                  facts=_facts(on_date), created_by_name="FOMS", is_read=False)
    assignee_ids = get_assignee_ids(order, "DRAWING_DOMAIN")
    if assignee_ids:
        return [Notification(target_type="USER", target_user_id=uid, **common) for uid in dict.fromkeys(assignee_ids)]
    return [Notification(target_type="ORDER", target_team="DRAWING", **common)]


def remind_confirm_orders_near_construction(db: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """알릴 주문에 도면팀 알림을 만든다(커밋은 부르는 쪽). → ``{checked, reminded, created_notification_ids, recipient_user_ids}``.

    ``reminded`` 는 알린 주문 수, ``created_notification_ids`` 는 만든 알림 줄 id(담당이 여럿이면 주문 하나에 여러 줄).
    """
    now = now or now_kst()
    result: dict[str, Any] = {"checked": 0, "reminded": 0, "created_notification_ids": [], "recipient_user_ids": []}
    if now.hour < SEND_HOUR:
        return result
    today = now.date()
    row = db.get(SystemSetting, STATE_KEY, populate_existing=True, with_for_update=True)
    state = copy.deepcopy(row.setting_value) if row is not None and isinstance(row.setting_value, dict) else {}
    alerted = dict(state.get("alerted") or {})
    pairs = _candidates(db, today)
    result["checked"] = len(pairs)
    recipients: set[int] = set()
    reminded = 0
    for order, on_date in pairs:
        key = f"{order.id}:{today.isoformat()}"
        if key in alerted:
            continue
        notes = _rows_for(order, build_message(order, on_date), on_date)
        for note in notes:
            db.add(note)
        db.flush()
        for note in notes:
            recipients.update(int(s.user_id) for s in fan_out_new_notification(db, note, actor_user_id=None))
            result["created_notification_ids"].append(note.id)
        alerted[key] = today.isoformat()
        reminded += 1
    if not reminded:
        return result
    floor = (today - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    state["alerted"] = {k: v for k, v in alerted.items() if str(v) >= floor}
    if row is None:
        row = SystemSetting(setting_key=STATE_KEY, description="생산으로 안 넘긴 주문 알림 — 알린 주문 · 날짜", version=1)
        db.add(row)
    row.setting_value = state
    flag_modified(row, "setting_value")
    db.flush()
    result["reminded"] = reminded
    result["recipient_user_ids"] = sorted(recipients)
    return result
