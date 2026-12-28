"""도면 마감 알림 — 읽기만 하는 판(때 · 대상 주문 · 글 · 받는 사람). 쓰기는 :mod:`.drawing_deadline_alert` 가 한다.

설계서 ``docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md`` §9(2판 — §14 사장님 답 1 · 3 반영).

- 때(§9-1): 일하는 날 KST 아침 칸 08:00 ~ 10:59 에 하루 한 번. 오늘이 마감인 주문과, 마감이 지났는데 아직 안 내려온
  주문(§9-7)을 함께 본다 — 내려오거나 시공일이 지날 때까지(시공일 당일은 아직 안 지났다).
- 대상(§9-2): ERP · 지우지 않음 · 단계 ∈ :data:`TARGET_STAGE_CODES`(첫 화면 '기다림' 과 같은 단계) · 기준 출고일 ∈ 오늘 ~ 오늘 + 14일.
  기준 출고일 = 첫 화면과 같은 판정 날(:mod:`foms.services.production.ship_dates` — 지방 주문은 상차 예정일, 시공일 없이 희망일만
  있는 협력사 주문은 희망일, 시공일이 여럿이면 내일 이후 가장 가까운 날, 사장님 2026-11-25 "출고일 기준으로 바꾸기"). 후보는
  화면 경계와 같은 출처(``ship_dates.window_condition``)로 넉넉히 고르고 파이썬이 정확한 날을 센다. 아래 글의 '시공일' 은 이 날이다.
- 마감 · 까닭 · 담당 이름은 :mod:`foms.services.production.drawing_arrival` 그대로 — 화면과 알림이 늘 같은 말을 한다.
- 받는 사람(§9-3): 도면 담당(켜진 우리 직원) + 영업 쪽(도면 전달 알림과 같은 규칙). 닿는 도면 담당이 없으면 도면팀 전원 +
  관리자(ADMIN)를 더한다(답 1). 담당이 있으면 관리자를 넣지 않는다(영업 쪽 규칙의 '양산' 관리자 처리는 그대로).
  사람이 쓰지 않는 계정(:meth:`PeopleCache.not_people`)은 어느 길로 와도 뺀다 — 이 알림에서만.
- 글(§9-4): 한 사람에게 걸린 주문을 모아 한 줄(:func:`dues_by_person` · :func:`bundle_text`).

주문 행은 칸만 골라 읽는다(ORM 주문 객체를 만들지 않는다) — 이 판은 주문 ``structured_data`` 를 쓸 길이 없다(§9-6).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from sqlalchemy import func, or_

from foms.services.auth.partner_scope import is_partner_sd
from foms.services.common.business_calendar import business_days_between
from foms.services.erp_permissions import ADMIN_EXTRA_MINE_MANAGER_NAME
from foms.services.integrations.naver_commerce.constants import OWNER_USERNAME
from foms.services.notifications.drawing_deadline_push import TITLE_LATE, TITLE_MORNING, bundle_title
from foms.services.notifications.drawing_notice_target import drawing_notice_target, notice_target_user_ids
from foms.services.notifications.recipients import broad_recipient_ids, team_condition
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.manager_names import order_manager_label
from foms.services.production.drawing_arrival import day_md, drawing_blocker, drawing_deadline, drawing_people
from foms.services.production.separate_rows import has_workers, is_outsource_sd, stored_sep_map
from foms.services.production.ship_dates import due_day, kind_word, ship_dates, window_condition
from foms.services.production_dashboard_display import _production_first_item, _production_product_label
from models import Order, User

#: 첫 화면 '도면·컨펌 기다림'(``production_home_stage`` 보기 ``wait``)과 같은 단계 — 이 단계면 '아직 안 내려옴'.
TARGET_STAGE_CODES: Tuple[str, ...] = ('도면', 'DRAWING', '고객컨펌', 'CONFIRM')
#: 대상 시공일을 보는 날 수(오늘 ~ 오늘 + 이 날).
LOOKAHEAD_DAYS = 14
KIND_MORNING = 'am'
KIND_LATE = 'late'
#: 아침 칸(시작 시, 끝 시) — 끝 시는 들어가지 않는다(08:00 ~ 10:59).
MORNING_HOURS: Tuple[int, int] = (8, 11)
#: 모은 알림의 본문에 한 줄씩 적는 주문 수(넘으면 '그 밖에 N건').
BUNDLE_LINES = 5
#: 화면 빠르기를 재는 봇 계정 — 관리자 권한이라, 빼지 않으면 관리자에게 가는 알림이 함께 간다.
MEASURE_BOT_USERNAME = 'perfgate_ci'
_KST = datetime.timezone(datetime.timedelta(hours=9))
_WEEKDAY_KO = '월화수목금토일'


@dataclass
class DueAlert:
    """오늘 알릴 주문 하나."""

    order_id: int
    key: str
    kind: str
    day: datetime.date
    deadline: datetime.date
    sd: Dict[str, Any] = field(repr=False)
    customer: str = ''
    product: str = ''
    sales_label: str = ''
    partner: bool = False
    #: 고른 날(KST) — 보내기 직전 다시 보기가 같은 날로 기준 출고일을 다시 센다.
    today: Optional[datetime.date] = None
    #: 글의 날 이름 — 놓인 날의 종류(``ship_dates.kind_word`` — PC 늦음 줄과 같은 함수): '시공' · '상차' · '희망일'.
    word: str = '시공'


def to_kst(now: datetime.datetime) -> datetime.datetime:
    """주입한 시각 → KST 시각. 시간대가 없으면 이미 KST 라고 본다(시험은 KST 로 넣는다)."""
    if now.tzinfo is None:
        return now.replace(tzinfo=_KST)
    return now.astimezone(_KST)


def in_morning(now_k: datetime.datetime) -> bool:
    """지금이 아침 칸인가(KST 시각을 넣는다)."""
    start, end = MORNING_HOURS
    return start <= now_k.hour < end


def _kind_for(day: datetime.date, today: datetime.date) -> Optional[Tuple[str, datetime.date]]:
    """그 시공일 주문이 오늘 아침에 받을 알림 (종류, 마감) — 없으면 None. 오늘은 영업일이라고 본다."""
    deadline = drawing_deadline(day)
    if deadline == today:
        return KIND_MORNING, deadline
    if deadline < today <= day:
        return KIND_LATE, deadline
    return None


def alert_key(order_id: int, kind: str, deadline: datetime.date, today: datetime.date) -> str:
    """기록 열쇠 — 마감 날 ``<id>:<마감>:am``, 늦음 ``<id>:<그날>:late``. 어느 쪽이든 보내는 날의 날짜를 품는다(§9-6)."""
    day = today if kind == KIND_LATE else deadline
    return f"{int(order_id)}:{day.isoformat()}:{kind}"


def ship_due_word(row: Any, today: datetime.date) -> Tuple[Optional[datetime.date], str]:
    """주문 행(칸만 읽은 행)의 (기준 출고일, 날 이름) — 첫 화면 행과 같은 ``ship_dates.due_day`` · ``kind_word``.

    Args:
        row: ``structured_data`` · ``is_regional`` · ``shipping_scheduled_date`` · ``partner_org_id`` · ``erp_stage_code`` 를 가진 행.
        today: KST 오늘.
    """
    sd = row.structured_data if isinstance(row.structured_data, dict) else {}
    ship = ship_dates(sd, regional=bool(row.is_regional), loading_date=row.shipping_scheduled_date,
                      partner_org_id=row.partner_org_id, stage_code=row.erp_stage_code)
    return due_day((day for day, _kind in ship), today), kind_word(ship[0][1] if ship else None)


def ship_due(row: Any, today: datetime.date) -> Optional[datetime.date]:
    """주문 행의 기준 출고일(:func:`ship_due_word` 의 날)."""
    return ship_due_word(row, today)[0]


def _due_from_row(row: Any, today: datetime.date) -> Optional[DueAlert]:
    day, word = ship_due_word(row, today)
    if day is None or not today <= day <= today + datetime.timedelta(days=LOOKAHEAD_DAYS):
        return None
    hit = _kind_for(day, today)
    if hit is None:
        return None
    kind, deadline = hit
    sd = row.structured_data if isinstance(row.structured_data, dict) else {}
    customer = str((((sd.get('parties') or {}).get('customer') or {}).get('name')) or row.customer_name or '').strip()
    return DueAlert(order_id=int(row.id), key=alert_key(row.id, kind, deadline, today), kind=kind, day=day,
                    deadline=deadline, sd=sd, customer=customer,
                    product=_production_product_label(_production_first_item(sd)[1]),
                    sales_label=order_manager_label(sd), partner=is_partner_sd(sd) or row.partner_org_id is not None,
                    today=today, word=word)


def due_alerts(db: Any, today: datetime.date) -> Tuple[int, List[DueAlert]]:
    """오늘 아침에 알릴 주문 — 쿼리 1개(``ix_orders_erp_stage_code`` + 일정 표 EXISTS, 화면 경계와 같은 출처).

    Args:
        db: 세션(읽기만).
        today: KST 오늘(영업일이어야 한다 — 부르는 쪽이 본다).

    Returns:
        (본 후보 주문 수, 알림 목록 — 기준 출고일 · 번호 순).
    """
    ceil = today + datetime.timedelta(days=LOOKAHEAD_DAYS)
    rows = (
        db.query(Order.id, Order.erp_construction_date, Order.structured_data, Order.customer_name,
                 Order.partner_org_id, Order.is_regional, Order.shipping_scheduled_date, Order.erp_stage_code)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True),
                Order.erp_stage_code.in_(TARGET_STAGE_CODES),
                window_condition(today.isoformat(), ceil.isoformat()))
        .order_by(Order.id)
        .all()
    )
    dues = [due for due in (_due_from_row(r, today) for r in rows) if due is not None]
    return len(rows), sorted(dues, key=lambda d: (d.day, d.order_id))


def drop_outsource(db: Any, dues: List[DueAlert]) -> List[DueAlert]:
    """외주 시공 주문의 알림은 뺀다(설계서 2026-12-03-separate-install-count §2.1 — 사장님 답 §12-11 "보내지 않기": 우리 공장에서 안 만든다).

    보내기로 고른 뒤에만 부른다 — 1분 루프의 "후보 1" 쿼리 수를 지킨다. 시공자 이름이 든 알림이 없으면 쿼리 0,
    있으면 저장된 출고 설정 읽기 1(쓰기 없음 — ``production.separate_rows.stored_sep_map``). 판정은 읽은 칸만(``is_outsource_sd``).

    Args:
        db: 세션(읽기만).
        dues: 보낼 차례인 알림.

    Returns:
        외주 시공 주문을 뺀 알림(차례 그대로).
    """
    if not any(has_workers(due.sd) for due in dues):
        return dues
    sep_map = stored_sep_map(db)
    return [due for due in dues if not is_outsource_sd(due.sd, due.word, sep_map)]


def still_waiting(db: Any, dues: List[DueAlert]) -> List[DueAlert]:
    """보내기 직전 다시 보기(§9-2) — 아직 기다림 단계이고 기준 출고일이 그대로인 것만(쿼리 1개, 읽기만).

    기준 출고일은 고를 때와 같은 날(``due.today``)로 :func:`ship_due` 를 다시 센다.
    """
    if not dues:
        return []
    rows = (
        db.query(Order.id, Order.erp_stage_code, Order.structured_data, Order.is_regional,
                 Order.shipping_scheduled_date, Order.partner_org_id)
        .filter(Order.id.in_(sorted({d.order_id for d in dues})), Order.active_filter())
        .all()
    )
    by_id = {int(r.id): r for r in rows}
    out = []
    for due in dues:
        row = by_id.get(due.order_id)
        if row is None or row.erp_stage_code not in TARGET_STAGE_CODES:
            continue
        if ship_due(row, due.today or due.day) == due.day:
            out.append(due)
    return out


def _md_inline(day: datetime.date) -> str:
    """'11/23 월' — 괄호 안에 넣는 날 글(본문 '오늘(11/23 월)' · '마감(11/23 월)')."""
    return f"{day.month}/{day.day} {_WEEKDAY_KO[day.weekday()]}"


def status_text(due: DueAlert) -> str:
    """'지금:' 뒤 글 — 까닭 · 도면 담당 · 영업 담당(화면 기다림 칸 둘째 줄과 같은 말)."""
    blocker = drawing_blocker(due.sd)
    people = drawing_people(due.sd, due.sales_label)
    return ' · '.join(p for p in (blocker['label'], people['text']) if p)


def alert_text(due: DueAlert, today: datetime.date) -> Tuple[str, str]:
    """주문 하나짜리 알림의 (제목, 본문) — 해요체 · 금액 · 전화 · 주소 없음(§9-4 · §9-7).

    Args:
        due: 보낼 알림.
        today: KST 오늘.

    Returns:
        아침 ``#12 김가짜 · 붙박이장 — 11/25 (수) 시공이라 오늘(11/23 월)까지 …``, 늦음 ``#12 김가짜 도면이 마감(11/23 월)을
        1일 넘겼어요. …`` — 늦은 날 수는 영업일로 센다. '시공' 은 놓인 날의 이름
        (``due.word`` — 상차 예정일로 놓인 주문 '상차라' · '상차예요', 희망일 주문 '희망일이라' · '희망일이에요', 사장님 2026-11-25).
    """
    who = f"#{due.order_id} {due.customer}".strip()
    now = status_text(due)
    is_a, is_yo = _copula(due.word)
    if due.kind == KIND_MORNING:
        head = f"{who} · {due.product}" if due.product else who
        return TITLE_MORNING, (f"{head} — {day_md(due.day)} {due.word}{is_a} 오늘({_md_inline(today)})까지 "
                               f"도면이 생산으로 내려와야 해요. 지금: {now}")
    return TITLE_LATE, (f"{who} 도면이 마감({_md_inline(due.deadline)})을 {_days_over(due, today)}일 넘겼어요. "
                        f"{day_md(due.day)} {due.word}{is_yo}. 지금: {now}")


def _days_over(due: DueAlert, today: datetime.date) -> int:
    """마감을 넘긴 날 수(영업일)."""
    return max(1, business_days_between(due.deadline, today))


def _bundle_line(due: DueAlert, today: datetime.date) -> str:
    """모은 알림의 한 줄 — ``#12 김가짜 — 11/25 (수) 시공, 마감 1일 넘김. 지금: 까닭 · 담당``."""
    who = f"#{due.order_id} {due.customer}".strip()
    when = "오늘까지" if due.kind == KIND_MORNING else f"마감 {_days_over(due, today)}일 넘김"
    return f"{who} — {day_md(due.day)} {due.word}, {when}. 지금: {status_text(due)}"


def bundle_text(dues: List[DueAlert], today: datetime.date) -> Tuple[str, str]:
    """한 사람이 받을 알림의 (제목, 본문) — 하나면 :func:`alert_text` 그대로, 여럿이면 한 주문에 한 줄.

    Args:
        dues: 그 사람에게 걸린 주문(기준 출고일이 가까운 차례, 하나 이상).
        today: KST 오늘.
    """
    if len(dues) == 1:
        return alert_text(dues[0], today)
    due_today = sum(due.kind == KIND_MORNING for due in dues)
    late = len(dues) - due_today
    counts = [f"{label} {count}건" for label, count in (("오늘 마감", due_today), ("마감 지난 것", late)) if count]
    lines = [' · '.join(counts) + '이에요.', *(_bundle_line(due, today) for due in dues[:BUNDLE_LINES])]
    if len(dues) > BUNDLE_LINES:
        lines.append(f"그 밖에 {len(dues) - BUNDLE_LINES}건이 더 있어요.")
    return bundle_title(len(dues)), '\n'.join(lines)


def dues_by_person(plans: Iterable[Tuple[DueAlert, Iterable[int]]]) -> Dict[int, List[DueAlert]]:
    """(주문, 받을 사람들) 목록 → 사람마다 걸린 주문(주문 차례 그대로, 사람은 번호 순)."""
    out: Dict[int, List[DueAlert]] = {}
    for due, user_ids in plans:
        for uid in user_ids:
            out.setdefault(int(uid), []).append(due)
    return dict(sorted(out.items()))


def _copula(word: str) -> Tuple[str, str]:
    """날 이름 뒤 '이라' · '이에요'(받침 있음 — 시공 · 희망일) 또는 '라' · '예요'(받침 없음 — 상차)."""
    last = word[-1:] or '공'
    batchim = '가' <= last <= '힣' and (ord(last) - ord('가')) % 28 != 0
    return ('이라', '이에요') if batchim else ('라', '예요')


class PeopleCache:
    """한 바퀴 안에서 도면팀 · 관리자 · 사람이 쓰지 않는 계정 명단을 한 번만 읽는다."""

    def __init__(self, db: Any) -> None:
        self.db = db
        self._team: Optional[Set[int]] = None
        self._admins: Optional[Set[int]] = None
        self._not_people: Optional[Set[int]] = None

    def drawing_team(self) -> Set[int]:
        """켜진 우리 직원 가운데 도면팀(협력사 · 켜진 프리랜서 뺌)."""
        if self._team is None:
            self._team = broad_recipient_ids(self.db, team_condition('DRAWING'))
        return self._team

    def admins(self) -> Set[int]:
        """켜진 관리자(ADMIN) 계정."""
        if self._admins is None:
            self._admins = broad_recipient_ids(self.db, func.upper(User.role) == 'ADMIN')
        return self._admins

    def not_people(self) -> Set[int]:
        """사람이 쓰지 않는 계정 — 네이버 미배정 보류함 · 빠르기 재는 봇(아이디) · 양산지사(표시 이름)."""
        if self._not_people is None:
            rows = self.db.query(User.id).filter(or_(User.username.in_((OWNER_USERNAME, MEASURE_BOT_USERNAME)),
                                                     User.name == ADMIN_EXTRA_MINE_MANAGER_NAME))
            self._not_people = {int(uid) for (uid,) in rows}
        return self._not_people


def _sales_side(db: Any, due: DueAlert, not_people: Set[int]) -> Set[int]:
    """영업 쪽 받는 사람 — 담당이 사람이 쓰지 않는 계정뿐이면 담당이 빈 주문과 똑같이 고른다."""
    def reach(label: str) -> Set[int]:
        target = drawing_notice_target(db, label, partner=due.partner, order_id=due.order_id)
        return notice_target_user_ids(db, target, due.order_id)

    named = reach(due.sales_label)
    if named and named <= not_people:
        named = reach('')
    return named - not_people


def recipients_for(db: Any, due: DueAlert, cache: PeopleCache) -> Dict[str, Any]:
    """받는 사람(§9-3) — ``{'drawing', 'sales', 'admins', 'fallback', 'all'}`` (id 집합, ``fallback`` = 닿는 담당 없음).

    Args:
        db: 세션(읽기만).
        due: 알림 하나.
        cache: 한 바퀴의 도면팀 · 관리자 · 사람이 쓰지 않는 계정 명단.

    Returns:
        도면 담당 · 영업 쪽 · (담당 없을 때) 도면팀 + 관리자. ``all`` 은 겹침을 지운 합. 사람이 쓰지 않는 계정은 없다.
    """
    not_people = cache.not_people()
    ids = get_assignee_ids(SimpleNamespace(structured_data=due.sd), 'DRAWING_DOMAIN')
    drawing = (broad_recipient_ids(db, User.id.in_(sorted(set(ids)))) if ids else set()) - not_people
    sales = _sales_side(db, due, not_people)
    admins: Set[int] = set()
    fallback = not drawing
    if fallback:
        drawing = cache.drawing_team() - not_people
        admins = cache.admins() - not_people
    return {'drawing': drawing, 'sales': sales, 'admins': admins, 'fallback': fallback,
            'all': drawing | sales | admins}


def user_names(db: Any, user_ids: Set[int]) -> Dict[int, str]:
    """id → 표시 이름(쿼리 1개). 이름이 없으면 ``#id``."""
    if not user_ids:
        return {}
    rows = db.query(User.id, User.name).filter(User.id.in_(sorted(user_ids))).all()
    names = {int(uid): str(name or '').strip() for uid, name in rows}
    return {uid: names.get(uid) or f"#{uid}" for uid in user_ids}


__all__ = [
    "BUNDLE_LINES",
    "DueAlert",
    "KIND_LATE",
    "KIND_MORNING",
    "LOOKAHEAD_DAYS",
    "MORNING_HOURS",
    "PeopleCache",
    "TARGET_STAGE_CODES",
    "alert_key",
    "alert_text",
    "bundle_text",
    "drop_outsource",
    "due_alerts",
    "dues_by_person",
    "in_morning",
    "recipients_for",
    "status_text",
    "still_waiting",
    "to_kst",
    "user_names",
]
