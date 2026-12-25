"""주문 문서를 통째로 저장할 때 단계 사이에 들고 다니는 값."""

from __future__ import annotations

import datetime
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

#: 저장 주소의 답: 본문 · 상태 번호 · 덧붙일 머리글.
PutAnswer = tuple[dict[str, Any], int, Mapping[str, str]]


@dataclass(frozen=True)
class PutCaller:
    """누가 어디서 저장을 눌렀는지. 주소가 요청에서 읽어 넘긴다."""

    user: Any
    user_id: Any
    username: Any
    ip: Any
    endpoint: Any
    if_match: Any
    user_agent: Any
    idempotency_key: Any
    #: 본문은 주문을 찾은 뒤에 읽는다.
    read_payload: Callable[[], Any]
    #: 판 번호를 꼭 받을지는 저장하기 바로 앞에서 묻는다.
    if_match_enforced: Callable[[], bool]


@dataclass
class PutForm:
    """화면이 보낸 값과, 살피면서 정한 값."""

    payload: Any
    structured_data: Any
    raw_order_text: Any
    schema_version: Any
    confidence: Any
    received_date: Any
    received_time: Any
    notes: Any
    is_self_measurement: Any
    is_regional: Any
    construction_type: Any
    shipping_scheduled_date: Any
    factory2_editable: bool = True
    #: None 은 그대로 둠, (참 · 거짓, 구분)은 둘 다 씀, ('__ct_only__', 구분)은 구분만 씀.
    regional_set: Optional[tuple] = None
    #: 화면이 고른 단계. 저장하면서 서버 값으로 덮이므로 먼저 적어 둔다.
    requested_stage: str = ''
    had_measurement_date: bool = False
    now: Optional[datetime.datetime] = None
    expected_versions: Optional[Mapping[int, int]] = None
    idempotency_key: Optional[str] = None


@dataclass
class SaveNotes:
    """주문 줄을 잠근 동안 적어 두었다가 커밋 뒤에 쓰는 값. 같은 요청이 다시 오면 잠그지 않으므로 처음 값 그대로다."""

    draft_cleared: bool = False
    address_changed: bool = False
    #: 바뀐 칸의 비교. 저장하고 나면 옛 값이 없어 잠근 동안에만 만들 수 있다.
    diff: Any = None
    #: 문서 밖 칸(지방주문 · 접수일 · 비고 따위)의 바뀜. 문서 비교와 한 묶음으로 남긴다.
    flat_changes: list = field(default_factory=list)
    drawing_notif: Any = None
    drawing_notif_created: bool = False
    prod_notif: Any = None
    prod_notif_created: bool = False
    #: 저장 전 캐시 자리. 비어 있으면 캐시를 넓게 비운다.
    cache_axes_before: Any = None
    #: 시공자 칸의 저장 전 · 뒤 이름. 새로 넣은 사람에게만 알린다.
    installer_names: Optional[tuple] = None
