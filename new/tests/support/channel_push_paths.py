"""채널톡 보내기 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

import inspect
import re
from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.channel"
_API = "foms.api.channel.channel_integration"

_NEW = "foms.areas.channel_push"
_AS_MESSAGE = f"{_NEW}.service.as_message"
_MEASURE = f"{_NEW}.service.measure_message"
_AS_CYCLE = f"{_NEW}.service.as_push_cycle"
_AS_FILES = f"{_NEW}.service.as_attachments"
_POLICY = f"{_NEW}.service.policy"
_DISPATCH = f"{_NEW}.service.dispatch"
_ROOM = f"{_NEW}.service.manager_room"
_DRAFT = f"{_NEW}.service.draft_push"
_PREVIEW = f"{_NEW}.service.preview"
_CHECKS = f"{_NEW}.service.push_checks"
_FILES = f"{_NEW}.service.push_files"
_RECORD = f"{_NEW}.service.push_record"
_MANUAL = f"{_NEW}.service.manual_push"
_QUOTE = f"{_NEW}.service.quote_image"
_SLOT = f"{_NEW}.queries.push_slot"
_LIMITS = f"{_NEW}.schemas.limits"


def _same(name: str, old_module: str, new_module: str) -> tuple[str, str]:
    """이름은 그대로이고 모듈만 바뀐 자리."""
    return f"{old_module}:{name}", f"{new_module}:{name}"


CODE = {
    # 모듈째 쓰는 것
    "policy": (f"{_OLD}_policy", _POLICY),
    "dispatch": (f"{_OLD}_dispatch", _DISPATCH),
    "measure_message": (f"{_OLD}_measure_message", _MEASURE),
    "push_checks": (_API, _CHECKS),
    "push_files": (_API, _FILES),
    # 본문과 첨부
    "build_message_blocks": _same("build_message_blocks", f"{_OLD}_policy", _POLICY),
    "build_as_push_text": _same("build_as_push_text", f"{_OLD}_as_message", _AS_MESSAGE),
    "format_schedule_date_korean": _same("format_schedule_date_korean", f"{_OLD}_as_message", _AS_MESSAGE),
    "build_measure_push_text": _same("build_measure_push_text", f"{_OLD}_measure_message", _MEASURE),
    "slice_for_channel_push": _same("slice_for_channel_push", f"{_OLD}_measure_message", _MEASURE),
    "_items_block": _same("_items_block", f"{_OLD}_measure_message", _MEASURE),
    "compose_as_push": _same("compose_as_push", f"{_OLD}_as_push_cycle", _AS_CYCLE),
    "judge_as_push": _same("judge_as_push", f"{_OLD}_as_push_cycle", _AS_CYCLE),
    "last_pushed_max_attachment_id": _same("last_pushed_max_attachment_id", f"{_OLD}_as_attachments", _AS_FILES),
    "select_as_push_attachments": _same("select_as_push_attachments", f"{_OLD}_as_attachments", _AS_FILES),
    "_infer_mime": _same("_infer_mime", f"{_OLD}_draft_push", _DRAFT),
    # 담당자 개인방
    "ManagerRoomLookup": _same("ManagerRoomLookup", f"{_OLD}_manager_room", _ROOM),
    "normalize_channel_group_id": _same("normalize_channel_group_id", f"{_OLD}_manager_room", _ROOM),
    "resolve_manager_room": _same("resolve_manager_room", f"{_OLD}_manager_room", _ROOM),
    # 보내기 길
    "run_manual_push": _same("run_manual_push", _API, _MANUAL),
    "push_estimate_flow": (f"{_API}:api_channel_push_estimate", f"{_QUOTE}:push_quote_image"),
    "_drawing_room_preview_payload": _same("_drawing_room_preview_payload", _API, _PREVIEW),
    "_rename_drawing_room_files": _same("_rename_drawing_room_files", _API, _FILES),
    "_attachment_disposition": _same("_attachment_disposition", _API, _FILES),
    "_record_push_metadata": _same("_record_push_metadata", _API, _RECORD),
    "_try_claim_push_slot": _same("_try_claim_push_slot", _API, _SLOT),
    "_PUSH_EVENT_TYPE": _same("_PUSH_EVENT_TYPE", _API, _RECORD),
    "_PUSH_KIND_CONFIG": _same("_PUSH_KIND_CONFIG", _API, _RECORD),
    "_ESTIMATE_PUSH_HISTORY_KEY": _same("_ESTIMATE_PUSH_HISTORY_KEY", _API, _QUOTE),
    "_PUSH_SLOT_BUSY_MESSAGE": _same("_PUSH_SLOT_BUSY_MESSAGE", _API, _LIMITS),
}

PATCHES = {
    # 손으로 보내기
    "is_configured": _same("is_configured", _API, _CHECKS),
    "get_storage": _same("get_storage", _API, _FILES),
    "dispatch_order_event": _same("dispatch_order_event", _API, _MANUAL),
    # 견적 그림 보내기
    "estimate_is_configured": _same("is_configured", _API, _QUOTE),
    "estimate_get_storage": _same("get_storage", _API, _QUOTE),
    "estimate_dispatch_order_event": _same("dispatch_order_event", _API, _QUOTE),
    # 미리 보기 (도면방은 주소 쪽, AS 는 서비스 쪽에서 보관함을 부른다)
    "preview_get_storage": _same("get_storage", _API, f"{_NEW}.routes.preview"),
    "as_preview_get_storage": _same("get_storage", _API, _PREVIEW),
    # 그 밖
    "get_rq_runtime_status": _same("get_rq_runtime_status", _API, f"{_NEW}.service.readiness"),
    "is_retired_channel_group_id": _same("is_retired_channel_group_id", f"{_OLD}_manager_room", _ROOM),
    "run_manual_push_route": _same("run_manual_push", _API, f"{_NEW}.routes.push"),
}

#: 옛 코드는 한 모듈에 바꿔 끼우면 보내기 · 견적 그림 · 미리 보기에 다 먹는다. 새 코드는 쓰는 모듈마다 끼워야 한다.
_SPOTS = {
    "is_configured": ("is_configured", "estimate_is_configured"),
    "get_storage": ("get_storage", "estimate_get_storage", "preview_get_storage", "as_preview_get_storage"),
    "dispatch_order_event": ("dispatch_order_event", "estimate_dispatch_order_event"),
    "get_rq_runtime_status": ("get_rq_runtime_status",),
}

#: 소스 글자를 읽는 시험이 찾는 글. 새 코드는 값을 job 에 담아 넘겨서 글자가 다르다.
_WORDS = AreaPaths(area="channel_push", code={}, patches={}, files={
    "manual_resend": ("is_resend = bool(prev_push", "is_resend = bool(previous"),
    "estimate_resend": ("is_resend = bool(prev_push", "is_resend = bool(history"),
    "compose_as": ("compose_as_push(order)", "compose_as_push(job.order)"),
    "stop_call": ("_manager_room_stop_message(db, order)", "_manager_room_stop_message(job.db, job.order)"),
    "room_loop": ("for room_group_id in lookup.group_ids", "for group_id in lookup.group_ids"),
    "room_note": ("manager_room_note = (", "rooms.note = ("),
})

_TABLE = AreaPaths(area="channel_push", code=CODE, patches=PATCHES, files={})


def patch_target(name: str) -> tuple[Any, str]:
    """바꿔치기할 (모듈, 속성 이름)."""
    return _TABLE.patch_target(name)


def patch_push(monkeypatch: Any, name: str, value: Any) -> None:
    """``name`` 을 부르는 모든 자리에 ``value`` 를 끼운다."""
    for spot in _SPOTS[name]:
        monkeypatch.setattr(*patch_target(spot), value)


def word(name: str) -> str:
    """지금 시험하는 코드의 소스에서 찾을 글."""
    return _WORDS.get(name)


def flow_source(name: str) -> str:
    """함수의 소스. ``job`` 을 넘겨받는 단계 함수는 부른 자리 바로 뒤에 그 소스를 끼워 넣는다.

    새 코드는 보내기를 단계 함수로 나눴다. 부른 순서대로 펼쳐야 '무엇이 무엇보다 먼저인가' 를
    옛 코드처럼 글자 위치로 확인할 수 있다. 옛 코드에는 그런 호출이 없어 소스가 그대로다.
    """
    return _expand(_TABLE.get(name), set())


def _expand(function: Any, seen: set[str]) -> str:
    source = inspect.getsource(function)
    module = inspect.getmodule(function)

    def _inline(call: re.Match[str]) -> str:
        step = getattr(module, call.group(1), None)
        if call.group(1) in seen or not inspect.isfunction(step):
            return call.group(0)
        seen.add(call.group(1))
        return f"{call.group(0)}\n{_expand(step, seen)}\n"

    return re.sub(r"(?<!def )\b(\w+)\(job(?=[,)])[^\n]*", _inline, source)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
