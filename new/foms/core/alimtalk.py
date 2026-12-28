"""손님에게 카카오 알림톡을 보내는 문. 실측 예약 안내와 시공일 안내가 있다.

알림 구역의 새 코드는 이 문을 부르지 않는다. 옛 알림톡 파일의 주인이 알림 구역이라, 그 구역을 켜면
옛 이름이 새 코드를 부른다. 그 새 코드가 다시 이 문을 부르면 끝없이 돈다.
"""

from __future__ import annotations

from foms.core.old_place import look_up_each_time
from foms.services import kakao_alimtalk, kakao_alimtalk_construction
from foms.services.kakao_alimtalk_construction import GATE_CODES

__all__ = [
    "GATE_CODES",
    "block_reason",
    "build_dedupe_key",
    "build_draft_dedupe_key",
    "build_draft_history_entry",
    "build_draft_schedule_signature",
    "construction_day",
    "draft_ineligible_reason",
    "ineligible_reason",
    "is_configured",
    "last_record",
    "maybe_send_measure_alimtalk",
    "normalize_measure_schedule",
    "order_block",
    "render_preview",
    "send_alimtalk",
    "send_alimtalk_for_sd",
    "send_construction_alimtalk",
    "sent_for",
    "valid_dates",
]

build_dedupe_key = look_up_each_time(kakao_alimtalk, kakao_alimtalk.build_dedupe_key)
build_draft_dedupe_key = look_up_each_time(kakao_alimtalk, kakao_alimtalk.build_draft_dedupe_key)
build_draft_history_entry = look_up_each_time(kakao_alimtalk, kakao_alimtalk.build_draft_history_entry)
build_draft_schedule_signature = look_up_each_time(kakao_alimtalk, kakao_alimtalk.build_draft_schedule_signature)
draft_ineligible_reason = look_up_each_time(kakao_alimtalk, kakao_alimtalk.draft_ineligible_reason)
ineligible_reason = look_up_each_time(kakao_alimtalk, kakao_alimtalk._ineligible_reason)
is_configured = look_up_each_time(kakao_alimtalk, kakao_alimtalk.is_configured)
maybe_send_measure_alimtalk = look_up_each_time(kakao_alimtalk, kakao_alimtalk.maybe_send_measure_alimtalk)
normalize_measure_schedule = look_up_each_time(kakao_alimtalk, kakao_alimtalk.normalize_measure_schedule)
render_preview = look_up_each_time(kakao_alimtalk, kakao_alimtalk.render_preview)
send_alimtalk = look_up_each_time(kakao_alimtalk, kakao_alimtalk.send_alimtalk)
send_alimtalk_for_sd = look_up_each_time(kakao_alimtalk, kakao_alimtalk.send_alimtalk_for_sd)
valid_dates = look_up_each_time(kakao_alimtalk, kakao_alimtalk._valid_dates)
block_reason = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.block_reason)
construction_day = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.construction_day)
last_record = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.last_record)
order_block = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.order_block)
send_construction_alimtalk = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.send_construction_alimtalk)
sent_for = look_up_each_time(kakao_alimtalk_construction, kakao_alimtalk_construction.sent_for)
