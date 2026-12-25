"""AS 접수 한 번에 오가는 값의 모양."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from models import Order


@dataclass(frozen=True)
class RegisterValues:
    """접수 요청에서 읽고 검사까지 마친 값.

    Attributes:
        as_content: 접수 내용(위험한 태그를 뺀 글). 비어 있어도 된다.
        billing_type: 비용 갈래.
        billing_amount: 유상일 때의 금액. 유상이 아니면 None.
        source_screen: 접수한 화면 이름.
        recurrence: 같은 하자가 또 났다는 표시. 새 건에만 남긴다.
        as_worker_names: 사무실 접수 창에서 고른 AS 기사. 기사 폰의 접수 창은 보내지 않는다.
        installer_fault: 시공자 잘못으로 난 AS 라는 표시. 새 건에만 남긴다.
        shipping: 지방 주문의 상차일(``YYYY-MM-DD``). 없으면 None.
        attachment_ids: 화면이 접수 직전에 올린 사진 번호(받은 그대로).
    """

    as_content: str
    billing_type: str
    billing_amount: Optional[int]
    source_screen: str
    recurrence: bool
    as_worker_names: List[str]
    installer_fault: bool
    shipping: Optional[str]
    attachment_ids: Any


@dataclass(frozen=True)
class RegisterOptions:
    """접수를 부르는 쪽이 정하는 것. 뜻은 ``register_as_from_payload`` 의 설명글에 있다."""

    drawing_round: Optional[Dict[str, Any]]
    actor_label: Optional[str]
    system_text: str
    reception_extra: Optional[Dict[str, Any]]
    keep_workers: bool
    undo_hook: Optional[Callable[[Dict[str, Any]], None]]


@dataclass(frozen=True)
class RegisterJob:
    """접수 한 번을 저장하는 데 필요한 것.

    Attributes:
        db: 요청 세션. 저장도 변경 기록도 이 세션 하나로 한다.
        order: 대상 주문.
        order_id: 부른 쪽이 준 주문 번호.
        user: 접수자. 못 찾으면 None.
        user_id: 접수자 번호.
        values: 요청에서 읽은 값.
        options: 부르는 쪽이 정한 것.
        as_stage: 저장하기 전에 본, AS 도면을 열 수 있는 단계인가.
        now: 저장 시각(UTC).
        today: 오늘 날짜(한국 시각).
        received_date: 접수일. 사진만 다시 올린 접수는 처음 접수일을 그대로 쓴다.
        reregistering: 열린 AS 건에 다시 접수하는가.
        photos_only: 시공 화면에서 내용 없이 사진만 다시 올린 접수인가.
        change_set_id: 이번 저장 한 번을 묶는 번호. 감사 기록과 변경 기록에 같은 값을 적어야
            관리자 감사 화면이 둘을 잇는다.
    """

    db: Session
    order: Order
    order_id: int
    user: Any
    user_id: Any
    values: RegisterValues
    options: RegisterOptions
    as_stage: bool
    now: datetime.datetime
    today: str
    received_date: str
    reregistering: bool
    photos_only: bool
    change_set_id: str


@dataclass
class RegisterOutcome:
    """저장하면서 알게 되는 것. 같은 요청이 다시 오면 저장이 돌지 않아 처음 값 그대로다.

    Attributes:
        new_cycle: 새 AS 건을 이번에 저장했는가. 같은 요청이 다시 왔을 때 배정 알림이 두 번 가지 않게 한다.
        reception_log_id: 이번 접수의 기록 번호. 접수 창이 올린 사진을 여기에 붙인다.
        prior_reception_log_id: 다시 접수하기 전의 접수 기록 번호.
        as_drawing: 도면 부탁의 결과. 부탁하지 않았으면 None.
    """

    new_cycle: bool = False
    reception_log_id: str = ""
    prior_reception_log_id: str = ""
    as_drawing: Optional[str] = None
