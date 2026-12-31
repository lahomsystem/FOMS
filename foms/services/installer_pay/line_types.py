"""설치 시공비 — 줄 만들기가 쓰는 까닭 글 · 상태 모음 · 넣는 자료 · 나오는 자료(``lines.py`` 에서 떼어 냄).

바깥에서는 계속 ``foms.services.installer_pay.lines`` 에서 불러 쓴다(거기서 다시 내보낸다).
순수 자료만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Mapping, Optional

from foms.services.installer_pay.classify import CATEGORY_NOT_INSTALL
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.sized import REASON_SIZE_CHECK
from foms.services.orders.as_done_visits import DoneVisit

# ── 확인 필요 까닭(화면 글) ───────────────────────────────
REASON_NO_WORKER = "시공자 없음"
REASON_ZERO_UNITS = "자수 0"
REASON_NO_CATEGORY = "분류를 못 찾음"
REASON_NO_RATE = "단가 없음"
REASON_NOT_INSTALL = "시공비 아님"
REASON_UNKNOWN_NAME = "설정에 없는 이름"
REASON_NAME_SPLIT_FAILED = "이름을 나누지 못함"
REASON_AS_NAME_ON_MAIN = "AS 기사님 이름이 본 시공에 적힘"
REASON_AS_CHECK = "AS 금액 · 기사님 확인"
REASON_ORPHAN_OVERRIDE = "짝을 잃은 고침"
REASON_NO_DATE = "시공일 없음"          # 같은 주문 다른 품목은 이 달에 시공하는데 이 품목만 날이 없다
REASON_NO_ITEMS = "품목 없음"           # 이 달 시공일이 있는데 살아 있는 품목이 하나도 없다
REASON_WORKERS_CHANGED = "시공자 바뀜"  # AS 접수 전 시공자와 지금 시공자 칸이 다르다(본 시공 줄을 지금 이름으로 못 센다)
REASON_AS_PAY_DECIDE = "유상 AS · 시공비 판단 필요"  # 월급 AS 기사님이 나간 유상 AS — 회계 담당자가 드릴지 정한다

#: 단가 · 금액을 직접 넣으면 풀리는 까닭(§5.1.3 · §5.1.7).
PRICE_REASONS = frozenset({REASON_NO_CATEGORY, REASON_NO_RATE, REASON_NOT_INSTALL, REASON_SIZE_CHECK})
#: 누가 갔는지가 흔들리는 까닭 — 이런 줄이 든 날은 운임도 보류한다(days 참고).
NAME_REASONS = frozenset({REASON_UNKNOWN_NAME, REASON_NAME_SPLIT_FAILED, REASON_AS_NAME_ON_MAIN, REASON_AS_CHECK,
                          REASON_WORKERS_CHANGED})

#: 출고 화면이 AS 방문을 싣는 상태(``shipment_dashboard_helpers.py:22``).
AS_STATUSES = frozenset({"AS", "AS_RECEIVED", "AS_COMPLETED"})
#: 옛 자료에 남았을 수 있는 취소 상태 글자(§5.1.1 주의 3).
CANCELLED_STATUSES = frozenset({"CANCELLED", "CANCELED"})


# ── 넣는 자료 ─────────────────────────────────────────────
@dataclass(frozen=True)
class AsCase:
    """AS 건 하나(``as_lifecycle.cycles[]``) — 그 건의 AS 줄이 시공 잘못 · 무상/유상 · 고객 금액 · 내용을 보인다."""

    cycle_id: Optional[str]          # 건 번호(건 표식이 없는 옛 AS 주문이면 없음 — 시공 잘못을 적을 수 없다)
    visit_date: Optional[str] = None
    fault: bool = False              # 시공 잘못(``as_fault.is_fault``)
    billing: str = ""                # 'free' | 'paid' | 'undecided' | ''(판정 기록 없음)
    customer_amount: Optional[int] = None   # 유상일 때 고객이 낸 금액
    content: str = ""                # AS 내용 앞부분
    current: bool = False            # 지금 건
    no_visit: bool = False           # 방문 없이 종료한 건(방문일은 기록으로만 — 시공비 · 운임 · 날 계산에서 뺀다)


@dataclass(frozen=True)
class Roster:
    """설정이 아는 이름.

    Args 뜻:
        names: 출고 설정 시공자 · AS 기사 · 별도 시공 상자 이름(보여 줄 글자).
        separate: 별도 시공 상자 ``{정규화 이름: 'partner' | 'outsource'}``(``separate_install.separate_map`` 결과).
        as_technicians: AS 기사 이름.
        aliases: 시공비 설정 기사님 줄의 옛 이름 ``{옛 이름: 지금 이름}`` — 한 사람으로 합친다(§5.2.6).
    """

    names: tuple[str, ...] = ()
    separate: Mapping[str, str] = field(default_factory=dict)
    as_technicians: tuple[str, ...] = ()
    aliases: Mapping[str, str] = field(default_factory=dict)

    def all_names(self) -> list[str]:
        """나누기에 쓰는 명단 — 아는 이름 전부와 옛 이름."""
        return [*self.names, *self.as_technicians, *self.separate.keys(), *self.aliases.keys()]

    def canon(self, name: str) -> str:
        """옛 이름이면 지금 이름으로."""
        alias = {norm_name(k): v for k, v in self.aliases.items()}
        return str(alias.get(norm_name(name), name)).strip()

    def is_separate(self, name: str) -> bool:
        return norm_name(name) in {norm_name(k) for k in self.separate}

    def is_known(self, name: str) -> bool:
        return norm_name(name) in {norm_name(n) for n in self.all_names()}

    def is_as_technician(self, name: str) -> bool:
        return norm_name(name) in {norm_name(n) for n in self.as_technicians}


@dataclass(frozen=True)
class ItemIn:
    """살아 있는 품목 하나(취소 품목은 넣지 않는다, 화면 차례).

    ``units`` 는 출고 화면 값(``item_spec_w300_value``) 그대로. ``workers_from_order`` 는 품목별 시공자 칸이 없어 주문
    시공자 칸을 물려받았는가 — 모르면 참(AS 기사님 이름 걸러 보기가 켜지는 보수 쪽).
    """

    ref: str
    name: str
    dates: tuple[str, ...]
    units: Any
    workers: tuple[str, ...]
    uid: Optional[str] = None
    workers_from_order: bool = True
    done: bool = False
    date_fallback: bool = False   # 품목 · 주문 칸 날이 없어 출고 화면처럼 ``order.scheduled_date`` 를 쓴 날
    height_mm: Optional[int] = None   # 규격 높이(mm) 가장 큰 값 — 읽을 수 없으면 없음(분류 높이 조건, classify.height_category)
    width_mm: Optional[int] = None    # 규격 가로(mm) — 하나로 읽힐 때만(크기별 값, sized.sized_price)


@dataclass(frozen=True)
class OrderIn:
    """그 달 셈에 드는 주문 하나."""

    order_id: int
    items: tuple[ItemIn, ...]
    status: str = ""
    regional_days: frozenset[str] = frozenset()   # 출고 화면이 지방 상차로 '별도' 처리하는 날(표시만)
    as_visit_date: Optional[str] = None             # ``schedule.as_visit.date``
    as_workers: tuple[str, ...] = ()                # AS 때 ``shipment.construction_workers``
    order_dates: tuple[str, ...] = ()               # 주문 시공일(주문 칸, 없으면 ``order.scheduled_date``)
    workers_changed: bool = False                   # AS 접수 전 시공자와 지금 시공자 칸이 다르다
    main_workers: tuple[str, ...] = ()              # 본 시공자 칸(``shipment.main_installers``, 없고 칸을 안 비웠으면 지금 칸) — 칸이 바뀐 옛 주문은 비움
    as_cases: tuple["AsCase", ...] = ()             # AS 건 표(AS 이력이 없으면 AS 상태 주문만 — :mod:`as_cases`)
    as_done: tuple["DoneVisit", ...] = ()           # 방문일 칸에 안 남은 지난 AS 방문(:mod:`foms.services.orders.as_done_visits`)
    remake_visits: tuple["RemakeVisit", ...] = ()   # 재시공 재방문(취소 건 뺌 — :mod:`remake_lines`)
    remake_items: frozenset[str] = frozenset()      # 재시공으로 접수된 품목 열쇠('uid:…' · 'ref:…') — 처음 시공비 절반


@dataclass(frozen=True)
class RemakeVisit:
    """재시공 건 하나의 재방문(``sd['remake'].cycles[].visit`` · ``pay``). ``amount`` 가 없으면 아직 안 정했다."""

    cycle_id: str
    no: int
    day: str
    workers: tuple[str, ...]
    amount: Optional[int] = None
    items: tuple[str, ...] = ()
    reason: str = ""
    first_day: str = ""
    first_workers: tuple[str, ...] = ()
    refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class RemakeLine:
    """재시공 재방문 줄(기사님 내역 목록의 '재시공' 줄). 정하기 전에는 합계에 안 들고 운임에는 든다."""

    worker: str
    day: str
    order_id: int
    cycle_id: str
    no: int
    amount: int = 0
    decided: bool = False
    items: tuple[str, ...] = ()
    reason: str = ""
    first_day: str = ""
    first_workers: tuple[str, ...] = ()
    refs: tuple[str, ...] = ()
    #: 금액이 실리는 사람(명단에 있는 첫 시공자). 이 사람 줄만 금액 칸 · [정하기]가 있다.
    payer: str = ""


@dataclass(frozen=True)
class LineOverride:
    """품목 줄 직접 고침(§5.1.7). ``amount`` 가 있으면 '금액 직접', 없으면 ``units`` · ``unit_price`` 로 다시 셈한다.

    ``item_name`` · ``item_units`` 는 고칠 때 적어 둔 품목 이름 · 자수(§5.6.6 끝 줄). 적어 두었는데 지금 품목과 다르면 고침을
    덮지 않고 그 줄을 '짝을 잃은 고침'으로 올린다(엉뚱한 품목에 붙지 않게). 안 적었으면(None) 견주지 않는다.
    """

    day: str
    worker: str
    order_id: int
    item_ref: str
    amount: Optional[int] = None
    units: Any = None
    unit_price: Optional[int] = None
    entry_id: Optional[int] = None
    item_name: Optional[str] = None
    item_units: Any = None

    @property
    def mode(self) -> str:
        return "AMOUNT" if self.amount is not None else "RATE_UNITS"


@dataclass(frozen=True)
class Dismissal:
    """[시공비 없음으로 확정](§5.1.9). 확정 때의 품목 이름 · 자수와 지금 값이 다르면 풀린다."""

    day: str
    order_id: int
    item_ref: str
    reason: str
    item_name: str
    item_units: Any
    entry_id: Optional[int] = None


@dataclass(frozen=True)
class AsConfirm:
    """AS 줄 확정(``kind='AS_VISIT'``, §5.1.10). ``slot_worker`` 는 자동 줄에 미리 채운 이름(빈 줄이면 "").

    ``absent`` 는 '이 기사님은 실제로 안 갔다' — 그 줄을 0원으로 닫고 그날 그분의 다녀온 곳(운임)에 넣지 않는다.
    """

    day: str
    order_id: int
    slot_worker: str
    worker: str
    amount: Optional[int] = None
    as_item_key: Optional[str] = None
    entry_id: Optional[int] = None
    absent: bool = False


# ── 나오는 자료 ───────────────────────────────────────────
@dataclass(frozen=True)
class Check:
    """확인 필요 한 건(줄이 없는 것 · 짝을 잃은 고침 같은 것)."""

    reason: str
    day: str
    order_id: Optional[int] = None
    item_ref: Optional[str] = None
    worker: Optional[str] = None
    item_name: Optional[str] = None
    entry_id: Optional[int] = None   # 짝을 잃은 고침이면 그 줄 입력 행 — 화면이 [지우기]에 쓴다
    target: Optional[str] = None     # 짝을 잃은 하루 고침이면 'FILL' | 'FREIGHT'
    item_units: Optional[str] = None  # 그 품목의 지금 자수(글, 예 '3' · '2.5') — 시공비 없음 확정의 snapshot 에 그대로


@dataclass(frozen=True)
class ClearedItem:
    """담당자가 시공자를 지워 시공비에서 뺀 품목(줄 입력 ``WORKER`` 의 ``cleared``). 줄 · 확인 필요는 없고 되돌릴 수 있게
    이것만 남는다. ``workers`` 는 출고 화면 시공자 칸에 원래 적힌 이름들(비었으면 빈 묶음)."""

    day: str
    order_id: int
    item_ref: str
    item_name: str
    item_units: str
    workers: tuple[str, ...]
    entry_id: Optional[int] = None


@dataclass(frozen=True)
class PendingItem:
    """자수를 못 읽어(0) 줄이 안 생긴 품목 — 그 품목의 시공자(우리 기사님)마다 하나. 내역 창이 '자수를 못 읽음' 줄로만 보인다.
    돈 셈 · 확인 필요 건수에는 들지 않는다(확인 필요 카드는 :class:`Check` 가 품목당 한 장으로 따로 낸다)."""

    worker_key: str
    day: str
    order_id: int
    item_ref: str
    item_name: str


@dataclass(frozen=True)
class ProductLine:
    """제품 시공 줄(기사님 · 날 · 주문 · 품목)."""

    worker: str
    day: str
    order_id: int
    item_ref: str
    item_uid: Optional[str]
    item_name: str
    item_units: Fraction           # 품목 자수(출고 화면 값)
    share: Fraction                # 자동 몫 자수(1/n)
    units: Fraction                # 하루 자수에 드는 자수 — 자수를 고쳤으면 고친 값
    category: Optional[str]
    unit_price: Optional[int]
    auto_amount: Optional[int]     # 자동 금액(고침 옆에 보일 '원래 금액')
    amount: Optional[int]          # 쓰는 금액. 모르면 None
    checks: tuple[str, ...] = ()
    done: bool = False             # '시공 끝' 아이콘
    with_outsource: bool = False   # 외주와 같이 한 품목
    regional: bool = False         # 지방 상차
    name_split: bool = False       # 이름 나눔
    name_sources: tuple[str, ...] = ()
    overridden: bool = False
    date_fallback: bool = False    # 시공일을 ``order.scheduled_date`` 에서 가져왔다(출고 화면 규칙)
    override_entry_id: Optional[int] = None   # 이 줄에 걸린 직접 고침 행(짝을 잃었어도 실어 [지우기]에 쓴다)
    override_mode: Optional[str] = None       # 'AMOUNT' | 'RATE_UNITS' — 덮었을 때만
    units_overridden: bool = False            # 자수를 고쳤다(하루 자수 합도 고친 자수로)
    # 시공자 · 분류 정하기(:mod:`item_picks`) — 정한 값을 썼으면 ``*_picked``, 입력 행은 못 썼어도 싣는다([되돌리기]용).
    workers_picked: bool = False
    worker_pick_entry_id: Optional[int] = None
    category_picked: bool = False
    category_pick_entry_id: Optional[int] = None
    price_label: Optional[str] = None         # 크기별 값으로 셈했으면 그 근거 글('가로 1800 · 기본 + 1자')
    remake_half: bool = False                 # 재시공 품목 — 처음 시공한 날 시공비는 절반(사장님 12-21, :mod:`remake_lines`)

    @property
    def countable(self) -> bool:
        """합계에 드는가 — 확인 필요가 없고 금액을 안다."""
        return not self.checks and self.amount is not None

    @property
    def counts_for_day(self) -> bool:
        """하루 5자 판정 · 채움 바탕에 드는가 — '시공비 아님'(철거비 같은 비용 줄)은 뺀다(2026-12-09 사장님 "빼고 계산").

        그 줄을 직접 고쳐도(단가 · 자수 · 금액 모두) 하루 자수에는 넣지 않는다 — 고친 돈만 드린다.
        """
        return self.category != CATEGORY_NOT_INSTALL


@dataclass(frozen=True)
class AsLine:
    """AS 방문 줄. 확정 전에는 0원 · 늘 확인 필요."""

    worker: str
    day: str
    order_id: int
    slot_worker: str
    amount: int = 0
    confirmed: bool = False
    checks: tuple[str, ...] = ()
    entry_id: Optional[int] = None   # 확정 행(``kind='AS_VISIT'``)
    absent: bool = False             # 안 간 것으로 닫은 줄(0원 · 운임에 안 듦)
    salaried: bool = False           # 월급 받는 AS 전담 기사님 줄 — 저절로 0원으로 닫는다(운임에는 든다)
    case: Optional[AsCase] = None    # 이 방문이 든 AS 건
    fault_own: bool = False          # 시공 잘못 건에 본 시공자가 나갔다 — 0원으로 닫는다(운임에는 든다)

    @property
    def countable(self) -> bool:
        return not self.checks


@dataclass
class LinesResult:
    """줄 만들기 결과. ``visits`` 는 운임만 셈하는 다녀온 날 ``{(기사 열쇠, 날): {주문 번호: 걸린 까닭들}}``."""

    month: str
    product_lines: list[ProductLine] = field(default_factory=list)
    as_lines: list[AsLine] = field(default_factory=list)
    remake_lines: list[RemakeLine] = field(default_factory=list)   # 재시공 재방문 줄(:mod:`remake_lines`)
    manual_lines: list[Any] = field(default_factory=list)   # 회계팀이 직접 넣은 줄(:mod:`manual_lines`)
    branch_money: list[tuple[str, int]] = field(default_factory=list)   # 지사 실측비 + 운영비용(:mod:`branch_pay`)
    visits: dict[tuple[str, str], dict[int, frozenset[str]]] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)   # 기사 열쇠 → 보여 줄 이름(처음 나온 것)
    cleared: list[ClearedItem] = field(default_factory=list)   # 시공자를 지워 시공비에서 뺀 품목
    pending: list[PendingItem] = field(default_factory=list)   # 자수를 못 읽어 줄이 안 생긴 품목(보이기만, 셈 밖)
