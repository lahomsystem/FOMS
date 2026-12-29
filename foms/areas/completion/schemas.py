"""완료 구역이 주고받는 값의 모양."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

__all__ = ["CompletionAsk", "CompletionRow", "PhotoRow", "SignatureRow", "UploaderSide"]

#: AS 사진을 올린 사람. 시공팀이면 installer, 그 밖이거나 모르면 as_staff.
UploaderSide = Literal["installer", "as_staff"]


@dataclass(frozen=True)
class CompletionAsk:
    """누가 무엇을 보려고 완료 목록을 열었는지.

    Attributes:
        view: 보는 사람에 따른 화면 갈래.
        today: 한국 날짜로 오늘.
        words: 찾는 말. 비어 있으면 찾지 않는다.
        focus_order_id: 이 주문 하나만 본다.
        mine_only: 자기가 맡은 주문만 볼 수 있는 사람이다.
        partner_org: 이 협력사 주문만 본다. 비어 있으면 모두 본다.
        period: recent 는 최근 한 달, older 는 그보다 지난 것. 그 밖은 기간을 가리지 않는다.
        worker: 관리자가 고른 시공 기사 이름.
        manager: 관리자가 고른 영업 담당 이름.
    """

    view: str
    today: datetime.date
    words: str
    focus_order_id: int | None
    mine_only: bool
    partner_org: str
    period: str
    worker: str
    manager: str


class PhotoRow(TypedDict):
    """사진 한 장.

    Attributes:
        uploader_side: AS 사진에만 있다. 시공 사진은 `None`.
        view_url: 원본을 보는 주소. 파일이 없으면 빈 글자.
        small_url: 목록에 띄우는 작은 그림. 그림이 아닌 파일은 `None`.
    """

    id: int
    filename: str
    file_type: str
    category: str
    uploader_side: UploaderSide | None
    storage_key: str | None
    view_url: str
    small_url: str | None
    download_url: str
    created_at: str | None


class SignatureRow(TypedDict):
    """고객이 완료 때 남긴 서명."""

    id: int
    view_url: str
    small_url: str | None
    signed_by_name: str


class CompletionRow(TypedDict):
    """완료 목록의 주문 한 줄.

    `construction_date` 는 주문 문서에 적힌 날이고 `construction_iso` 는 주문 표에 적힌 날이다.

    Attributes:
        product_summary: 품목 이름을 쉼표로 이은 것. 80자까지.
        items_label: 품목 이름을 가운뎃점으로 이은 것. 80자까지.
        photo_count: 시공 사진 수. 서명은 세지 않는다.
        as_photo_count: AS 사진 수.
        photo_groups: 둘 이상이 시공한 집에서 시공 사진을 사람마다 나눈 묶음. 혼자 시공한 집은 빈 목록.
        worker_items: 제품마다 시공자를 나눈 집에서 기사마다 맡은 제품. 나누지 않은 집은 빈 목록.
        as_workers: AS 를 맡은 기사.
        remake: 다시 만들고 있는 내용. 없으면 `None`.
    """

    id: int
    status: str
    is_self_measurement: bool | None
    construction_date: Any
    customer_name: str
    manager_name: str
    product_summary: str
    items_label: str
    as_content: Any
    as_content_text: str
    construction_fail_history: list[Any]
    construction_photos: list[PhotoRow]
    photo_groups: list[dict[str, Any]]
    signature: SignatureRow | None
    photo_count: int
    as_photo_count: int
    address: str
    phone: str
    workers: list[str]
    worker_count: int
    worker_items: list[dict[str, Any]]
    as_workers: list[str]
    completed_at: str
    main_done: bool
    completion_note: str
    remaining_summary: Any
    construction_iso: str
    construction_label: str
    as_received_date: str
    as_completed_date: str
    as_visit_date: str
    as_visit_label: str
    this_week: bool
    remake: dict[str, Any] | None
