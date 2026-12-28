"""환경 값으로 켜고 끄는 기능과, 사람마다 다르게 켜는 기능을 읽는다.

환경 값은 부를 때마다 읽는다. 서비스(web · WORKER · FOMS-cron · SIDEFX)마다 값이 다를 수 있고,
떠 있는 프로세스는 뜰 때의 값을 들고 있어서 값을 바꾸면 다시 배포해야 켜지거나 꺼진다.

사람마다 켜는 기능은 값이 둘이다. ``…_ENABLED`` 가 참이고 ``…_COHORT`` 에 사람 번호가 있어야 켜진다.
"""

from __future__ import annotations

import os

from flask import g, has_request_context

__all__ = [
    "env_bool",
    "env_bool_or_mobile_v2",
    "env_id_list",
    "is_cohort_all",
    "is_drawing_board_b4_enabled",
    "is_enabled_for_user",
    "is_item_construction_done_enabled",
    "is_mobile_v2_shell",
    "is_naver_bulk_dispatch_enabled",
    "is_naver_cancel_approve_enabled",
    "is_naver_partial_claim_enabled",
    "is_naver_return_approve_enabled",
    "is_naver_return_reject_enabled",
    "is_naver_workbench_enabled",
    "is_production_date_split_enabled",
    "resolve_shell_variant",
    "resolve_shell_variant_cached",
    "wizard_new_order_enabled",
]

_TRUTHY = frozenset({"true", "1", "yes", "y", "on"})
_COHORT_ALL_TOKENS = frozenset({"all", "*"})


def env_bool(key: str, default: bool = False) -> bool:
    """환경 값이 켜짐(true · 1 · yes · y · on)인가. 값이 아예 없을 때만 ``default`` 를 쓴다.

    빈 글은 '없음'이 아니라 꺼짐이다. 기본이 켜짐인 기능도 빈 글을 넣으면 꺼진다.
    """
    raw = os.getenv(key, str(default))
    return raw.strip().lower() in _TRUTHY


def env_bool_or_mobile_v2(key: str, *, mobile_v2_active: bool = False) -> bool:
    """환경 값이 있으면 그 값, 없거나 비었으면 모바일 새 화면을 쓰는 사람인지로 정한다.

    모바일 새 화면을 쓰는 사람은 값을 따로 넣지 않아도 켜지고, ``0`` 을 넣으면 그 사람도 꺼진다.
    """
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return mobile_v2_active
    return raw.strip().lower() in _TRUTHY


def env_id_list(key: str) -> set[int]:
    """쉼표로 이은 사람 번호를 읽는다. 숫자가 아닌 토막은 버린다."""
    raw = os.getenv(key, "")
    return {int(part) for part in raw.split(",") if part.strip().isdigit()}


def is_cohort_all(key: str) -> bool:
    """사람 목록에 '모두'를 뜻하는 토막(``all`` · ``*``)이 하나라도 있는가."""
    raw = os.getenv(key, "")
    for part in raw.split(","):
        if part.strip().lower() in _COHORT_ALL_TOKENS:
            return True
    return False


def is_enabled_for_user(
    flag: str,
    user_id: int | None = None,
    cohort_key: str | None = None,
) -> bool:
    """이 사람에게 기능이 켜져 있는가.

    사람 목록이 비어 있으면 스위치가 켜져 있어도 아무에게도 켜지지 않는다. 로그인하지 않은 사람에게는
    목록이 ``all`` 이어도 켜지지 않는다.

    Args:
        flag: 스위치 이름. 뒤의 ``_ENABLED`` 는 붙여도 되고 빼도 된다.
        user_id: 사람 번호. 로그인하지 않았으면 None.
        cohort_key: 사람 목록의 환경 값 이름. 없으면 ``<스위치 이름>_COHORT``.
    """
    enabled_key = flag if flag.endswith("_ENABLED") else f"{flag}_ENABLED"
    if not env_bool(enabled_key):
        return False
    base = flag[:-8] if flag.endswith("_ENABLED") else flag
    ck = cohort_key or f"{base}_COHORT"
    if is_cohort_all(ck):
        return user_id is not None
    cohort = env_id_list(ck)
    if not cohort:
        return False
    return user_id is not None and user_id in cohort


def resolve_shell_variant(user_id: int | None) -> str:
    """이 사람이 받을 화면 틀. 모바일 새 화면을 쓰는 사람이면 ``"v2"``, 아니면 ``"legacy"``.

    환경 값 이름에 ``V3`` 이 들어 있지만 v2 를 받을 사람의 목록이다. Railway 에 이 이름으로 걸려 있다.
    """
    if is_enabled_for_user(
        "ERP_MOBILE_V2_ENABLED", user_id, cohort_key="FOMS_V3_SHELL_COHORT"
    ):
        return "v2"
    return "legacy"


def is_naver_workbench_enabled(user_id: int | None) -> bool:
    """네이버 워크벤치에서 네이버로 보내거나 주문을 바꾸는 일을 할 수 있는 사람인가.

    화면은 이 값과 상관없이 열린다. 꺼져 있으면 취소 · 반품 같은 주소만 막힌다.
    """
    return is_enabled_for_user(
        "FOMS_NAVER_WORKBENCH_ENABLED", user_id, cohort_key="FOMS_NAVER_WORKBENCH_COHORT"
    )


def is_naver_partial_claim_enabled(user_id: int | None) -> bool:
    """네이버 취소 · 반품에서 상품주문을 골라 일부만 처리할 수 있는 사람인가.

    화면과 주소가 모두 이 값을 본다. 한쪽만 열면 열린 화면이 403 을 받는다.
    """
    return is_enabled_for_user(
        "FOMS_NAVER_PARTIAL_CLAIM_ENABLED", user_id,
        cohort_key="FOMS_NAVER_PARTIAL_CLAIM_COHORT",
    )


def is_drawing_board_b4_enabled(user_id: int | None) -> bool:
    """도면 작업실 PC 첫 화면을 날짜 판으로 보는 사람인가."""
    return is_enabled_for_user("FOMS_DRAWING_BOARD_B4_ENABLED", user_id, cohort_key="FOMS_DRAWING_BOARD_B4_COHORT")


def is_naver_bulk_dispatch_enabled() -> bool:
    """네이버 일괄 발송처리를 실행할 수 있는가. 값이 없으면 꺼짐.

    사람 목록을 두지 않는다. 워크벤치와 실측 화면 두 곳에서 부르는데, 워크벤치 목록을 쓰면 목록 밖의
    실측 담당자가 막힌다. 누가 누를 수 있는지는 권한(ADMIN · MANAGER)이 정한다. WORKER 의 자동 발송도 이 값을 읽는다.
    """
    return env_bool("FOMS_NAVER_BULK_DISPATCH_ENABLED")


def is_naver_return_reject_enabled() -> bool:
    """네이버 반품 거부를 쓸 수 있는가. 값이 없으면 꺼짐.

    거부는 되돌릴 수 없고 적은 문장이 구매자에게 그대로 간다. web 만 이 값을 읽는다. 대기열에 들어온 일은
    web 이 이미 확인한 것이라 WORKER 는 보지 않는다. 그러니 WORKER 에는 값을 넣지도, 이 값 때문에 WORKER 를 다시
    배포하지도 않는다. WORKER 는 한 대라 다시 배포하는 동안 대기열이 멈춘다.
    """
    return env_bool("FOMS_NAVER_RETURN_REJECT_ENABLED")


def is_naver_cancel_approve_enabled() -> bool:
    """네이버 취소 요청을 승인할 수 있는가. 값이 없으면 꺼짐.

    승인하면 환불이 확정되고 되돌리는 길이 없다. 반품 승인과 스위치를 따로 두어, 하나씩 켜 보고 어느 쪽이
    잘못됐는지 가릴 수 있게 한다. web 만 이 값을 읽으니 WORKER 는 건드리지 않는다(:func:`is_naver_return_reject_enabled`).
    """
    return env_bool("FOMS_NAVER_CANCEL_APPROVE_ENABLED")


def is_naver_return_approve_enabled() -> bool:
    """네이버 반품 승인 단추를 따로 보여 주는가. 값이 없으면 꺼짐.

    끄면 고객이 먼저 낸 반품에 '반품 거부' 단추만 남아 잘못 누르기 쉽다.
    반품 접수 창의 '승인까지 한 번에'는 이 값과 상관없이 움직인다. web 만 이 값을 읽으니 WORKER 는 건드리지 않는다
    (:func:`is_naver_return_reject_enabled`).
    """
    return env_bool("FOMS_NAVER_RETURN_APPROVE_ENABLED")


def is_mobile_v2_shell(variant: str) -> bool:
    """:func:`resolve_shell_variant` 의 답이 모바일 새 화면인가."""
    return variant == "v2"


def resolve_shell_variant_cached(user_id: int | None) -> str:
    """:func:`resolve_shell_variant` 의 답을 요청 하나 동안 사람마다 기억한다.

    한 요청에서 화면 틀과 뷰가 여러 번 묻기 때문이다. 요청 밖(뒤에서 도는 일)에서는 기억하지 않는다.
    """
    if not has_request_context():
        return resolve_shell_variant(user_id)
    cache = getattr(g, "_foms_shell_variant_cache", None)
    if cache is None:
        cache = {}
        g._foms_shell_variant_cache = cache
    if user_id not in cache:
        cache[user_id] = resolve_shell_variant(user_id)
    return cache[user_id]


def wizard_new_order_enabled(user_id: int | None = None) -> bool:
    """단계별 주문 등록을 쓸 수 있는가. 모두에게 켜져 있거나, 모바일 새 화면을 쓰는 사람이면 참.

    등록 화면을 실제로 단계별로 그릴지는 기기까지 보고 정한다
    (:func:`foms.core.flags.device.should_render_new_order_wizard`).
    """
    if env_bool("FOMS_WIZARD_NEW_ORDER_ENABLED"):
        return True
    return is_enabled_for_user(
        "ERP_MOBILE_V2_ENABLED", user_id, cohort_key="FOMS_V3_SHELL_COHORT"
    )


def is_item_construction_done_enabled() -> bool:
    """제품마다 '시공 끝'을 표시할 수 있는가. 값이 없으면 켜짐.

    단계를 넘기는 코드가 읽으므로 서비스마다 같은 값을 둔다. 끄면 주문 한 건으로만 시공 완료를 다룬다.
    값을 넣지 않은 서비스도 켜져 있으니 끄려면 ``0`` 을 넣는다. 기본값을 바꾸면 그 서비스들이 한꺼번에 꺼진다.
    """
    return env_bool("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", default=True)


def is_production_date_split_enabled() -> bool:
    """생산 탭에서 한 주문을 제품 시공일마다 나눠 보고 날짜마다 완료할 수 있는가. 값이 없으면 켜짐.

    밤에 도는 자동 넘김도 읽으므로 서비스마다 같은 값을 둔다. 끄면 이미 적어 둔 날짜별 완료 표시는 보지 않는다.
    끄는 법과 기본값은 :func:`is_item_construction_done_enabled` 와 같다.
    """
    return env_bool("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", default=True)
