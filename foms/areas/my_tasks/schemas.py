"""'내 할 일'이 화면과 주고받는 값의 모양.

날짜는 `YYYY-MM-DD`, 시각은 `YYYY-MM-DDTHH:MM` 이고 모두 한국 시각이다. 모르면 빈 글이다.
"""

from __future__ import annotations

from typing import Literal, TypedDict

__all__ = [
    "AsAction",
    "AsDrawing",
    "Build",
    "Confirm",
    "ConfirmAction",
    "ConfirmState",
    "Counts",
    "DrawingFile",
    "HoldCheck",
    "MyTasks",
    "PayInquiry",
    "Payment",
    "ScheduleKind",
    "ScheduleRow",
    "Step",
    "StepKey",
    "StepState",
    "Tag",
    "UndatedRow",
    "Unowned",
    "Unplanned",
    "Waiting",
    "WaitingKind",
]

#: 고객에게 보냈는지. 나갔는지 모름 · 보냄 · 링크만 만듦 · 더 온 도면을 안 보냄 · 실패 · 안 보냄.
ConfirmState = Literal["unsure", "sent", "link", "append", "failed", "unsent"]

#: 고객 컨펌 줄에서 누를 수 있는 일. 보내기 · 수정 요청 · 고객컨펌 완료.
ConfirmAction = Literal["send", "revise", "confirm"]

#: AS 도면 줄에서 누를 수 있는 일. 확인 · 수정 요청.
AsAction = Literal["confirm", "revise"]

#: 일정의 종류. 시공 · 실측 · AS.
ScheduleKind = Literal["construction", "measurement", "as"]

#: 도면팀이 그리는 도면의 종류. 시공 도면 · AS 도면.
WaitingKind = Literal["construction", "as"]

#: 일정 줄에 붙이는 딱지의 (색, 글). 색은 급함(risk) · 살펴볼 것(warn) 둘이다.
Tag = tuple[Literal["risk", "warn"], str]

#: 시공일까지 거치는 단계. 실측 · 도면 · 고객컨펌 · 생산 · 시공.
StepKey = Literal["measure", "drawing", "confirm", "production", "build"]

#: 단계의 모습. 끝남 · 지금 하는 중 · 아직.
StepState = Literal["done", "now", "todo"]


class DrawingFile(TypedDict):
    """도면 한 장.

    Attributes:
        no: 화면에 적는 차례(1부터).
        key: 저장된 파일의 열쇠. 수정 요청에서 고를 도면을 가리킬 때 쓴다.
        name: 파일 이름.
        thumb: 줄에 보일 작은 그림의 주소. PDF 면 PDF 그림의 주소다.
        view: 크게 볼 때의 주소.
        download: 내려받는 주소.
        pdf: PDF 파일인지.
    """

    no: int
    key: str
    name: str
    thumb: str
    view: str
    download: str
    pdf: bool


class Counts(TypedDict):
    """단추에 적을 숫자.

    Attributes:
        todo: 할 일의 수(AS 도면 확인 + 고객 컨펌 + 잔금 + 보류 확인 + 시공비 문의).
        late: 그 가운데 늦은 고객 컨펌과, 확인할 날이 지난 보류의 수.
        risky: 시공일에 맞추려면 이미 끝났어야 하는 단계가 남은 주문의 수.
    """

    todo: int
    late: int
    risky: int


class AsDrawing(TypedDict):
    """확인할 AS 도면 한 건.

    Attributes:
        round: 몇 번째 AS 도면인지('1차').
        came_at: 도면팀이 보낸 시각.
        what: 부탁한 글. 고쳐 달라고 한 뒤 다시 온 도면이면 그때 적은 글이다.
        visit: AS 방문일. 오늘 이후 가장 가까운 날이다.
        can: 이 사람이 누를 수 있는 일. 비었으면 지정된 담당자가 아니다.
    """

    id: int
    name: str
    phone: str
    round: str
    came_at: str
    what: str
    visit: str
    files: list[DrawingFile]
    can: list[AsAction]


class Confirm(TypedDict):
    """고객 컨펌을 기다리는 주문 한 건.

    Attributes:
        round: 몇 번째 도면인지('2차').
        state: 고객에게 보냈는지.
        since: 며칠째인지 세기 시작한 시각.
        days: 그날부터 오늘까지의 날수. 세는 날을 모르면 `None`.
        just_now: 세는 시각이 한 시간 안인지.
        late: 이틀이 지났는지.
        sub: 둘째 줄 글. 날수는 넣지 않는다.
        due: 시공일. 오늘 이후 가장 가까운 날이다.
        can: 이 사람이 누를 수 있는 일. 비었으면 지정된 담당자가 아니다.
    """

    id: int
    name: str
    phone: str
    round: str
    state: ConfirmState
    since: str
    days: int | None
    just_now: bool
    late: bool
    sub: str
    due: str
    files: list[DrawingFile]
    can: list[ConfirmAction]


class Payment(TypedDict):
    """잔금을 다 못 받은 주문 한 건.

    Attributes:
        amount: 남은 잔금('48만').
        due: 시공일. 시공이 끝난 주문이면 시공한 날이다.
        item: 품목('붙박이장 외 1').
    """

    id: int
    name: str
    phone: str
    amount: str
    due: str
    item: str


class HoldCheck(TypedDict):
    """다시 확인할 날이 된 보류 한 건.

    Attributes:
        item: 품목('붙박이장 외 1').
        reason: 보류한 까닭. 적지 않은 옛 보류면 빈 글이다.
        only: 일부 제품만 보류했으면 그 제품 이름들. 주문 전체를 보류했으면 비어 있다.
        memo: 직원이 적은 메모.
        check_date: 다시 확인하기로 한 날. 오늘이거나 지난 날이다.
        late: 그날이 지났는지.
        due: 시공일. 오늘 이후 가장 가까운 날이고, 없으면 마지막으로 지난 날이다.
        can: 이 사람이 더 기다리거나 보류를 풀 수 있는지.
    """

    id: int
    name: str
    phone: str
    item: str
    reason: str
    only: list[str]
    memo: str
    check_date: str
    late: bool
    due: str
    can: bool


class PayInquiry(TypedDict):
    """답을 기다리는 기사님의 시공비 문의 한 건.

    Attributes:
        id: 문의 번호. 주문 번호가 아니다.
        worker: 물은 기사님의 이름.
        month: 어느 달 시공비인지('2026-12').
        day: 물은 시공일. 달 전체를 물었으면 빈 글이다.
        customer: 그 주문의 고객 이름. 주문을 고르지 않았으면 빈 글이다.
        item: 물은 품목.
        reason: 기사님이 고른 까닭('자수가 다릅니다').
        message: 기사님이 적은 글. 없으면 빈 글이다.
        url: 그 문의의 시공비 줄로 바로 가는 주소.
    """

    id: int
    worker: str
    month: str
    day: str
    customer: str
    item: str
    reason: str
    message: str
    came_at: str
    url: str


class Waiting(TypedDict):
    """도면팀이 그리고 있는 주문 한 건. `days` 와 `just_now` 는 `Confirm` 과 같은 뜻이다.

    Attributes:
        kind: 무엇을 그리는지. 둘 다 그리면 날이 더 빠른 쪽이다.
        due: 시공일. AS 도면이면 AS 방문일이다.
    """

    id: int
    name: str
    days: int | None
    just_now: bool
    kind: WaitingKind
    due: str


class Step(TypedDict):
    """주문이 거치는 단계 하나.

    Attributes:
        day: 끝난 단계는 끝난 날, 실측과 시공은 가기로 한 날. 모르면 빈 글이다.
        by: 시공일에 맞추려면 끝나야 하는 날. 시공일이 없거나 시공 단계면 빈 글이다.
        late: 지금 단계가 `by` 를 며칠 넘겼는지. 넘기지 않았으면 0 이다.
        note: 지금 단계에 무엇이 걸려 있는지. 다른 단계는 빈 글이다.
    """

    key: StepKey
    state: StepState
    day: str
    by: str
    late: int
    note: str


class Build(TypedDict):
    """고객 한 줄. 주문이 어디까지 왔는지와 여기서 할 수 있는 일.

    고객 컨펌을 기다리는 주문의 단추는 같은 번호의 `Confirm` 을 본다.

    Attributes:
        due: 시공일. 여러 날이면 오늘 이후 가장 가까운 날이고, 아직 없으면 빈 글이다.
        also: `due` 뒤에 또 시공하러 가는 날.
        soon: 시공일이 코앞(쉬는 날 빼고 사흘 안)인지.
        balance: 남은 잔금('48만'). 없으면 빈 글이다.
        steps: 실측부터 시공까지 다섯 단계.
        can_measure: 이 자리에서 [실측 완료]를 누를 수 있는지.
        can_set: 이 자리에서 시공일을 넣을 수 있는지.
    """

    id: int
    name: str
    phone: str
    item: str
    address: str
    due: str
    also: list[str]
    soon: bool
    balance: str
    steps: list[Step]
    can_measure: bool
    can_set: bool


class ScheduleRow(TypedDict):
    """실측 · AS 일정이나 시공일이 지난 주문 한 줄.

    Attributes:
        item: 시공 · 실측은 품목, AS 는 접수 내용 첫 줄, 영업이 전달하는 AS 는 '영업 전달'.
        tags: 시공은 남은 일을 모두, AS 는 확인할 도면이 있을 때만 적는다. 실측은 늘 비어 있다.
    """

    date: str
    kind: ScheduleKind
    id: int
    name: str
    phone: str
    item: str
    address: str
    tags: list[Tag]


class UndatedRow(TypedDict):
    """AS 방문일을 아직 못 정한 주문 한 줄."""

    kind: ScheduleKind
    id: int
    name: str
    item: str


class Unplanned(TypedDict):
    """실측한 지 한 달이 넘도록 시공일이 없는 주문 한 건.

    Attributes:
        measured: 실측한 날. 자가실측이라 날이 없으면 지금 단계가 된 날이다.
    """

    id: int
    name: str
    phone: str
    measured: str
    item: str


class Unowned(TypedDict):
    """시공이 안 끝났는데 챙길 담당이 없는 주문 한 건.

    Attributes:
        manager: 담당 칸에 적힌 이름. 비었으면 빈 글이다.
        due: 다가오는 시공일. 없으면 마지막으로 지난 시공일이고, 그것도 없으면 빈 글이다.
    """

    id: int
    name: str
    manager: str
    due: str


class MyTasks(TypedDict):
    """'내 할 일' 창 하나에 담는 것 전부.

    Attributes:
        payments: 곧 시공인데 잔금이 남은 주문.
        holds: 오늘 다시 확인할 보류와 확인할 날이 지난 보류. 주문 보류를 켜지 않았으면 늘 비어 있다.
        pay_inquiries: 답을 기다리는 시공비 문의. 회계팀과 관리자에게만 준다.
        builds: 시공하러 갈 날이 남은 주문. 시공일이 빠른 순이다.
        unbuilt: 시공일을 아직 못 잡은 주문.
        overdue: 시공일이 지났는데 시공이 안 끝난 주문. 제품마다 시공일이 다르면 `builds` 에도 함께 나올 수 있다.
        unpaid_after: 시공은 끝났는데 잔금이 남은 주문.
        schedule: 오늘부터 잡힌 실측 · AS 일정.
        undated: AS 방문일을 아직 못 정한 주문.
        unplanned: 실측한 지 한 달이 넘도록 시공일이 없는 주문.
        unowned: 누구의 창에도 안 나오는 주문. 관리자에게만 준다.
    """

    today: str
    counts: Counts
    as_drawings: list[AsDrawing]
    confirms: list[Confirm]
    payments: list[Payment]
    holds: list[HoldCheck]
    pay_inquiries: list[PayInquiry]
    waiting: list[Waiting]
    builds: list[Build]
    unbuilt: list[Build]
    overdue: list[ScheduleRow]
    unpaid_after: list[Payment]
    schedule: list[ScheduleRow]
    undated: list[UndatedRow]
    unplanned: list[Unplanned]
    unowned: list[Unowned]
