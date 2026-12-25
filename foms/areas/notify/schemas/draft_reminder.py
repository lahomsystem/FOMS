"""쓰다 만 주문을 되새기는 때와 글."""

from __future__ import annotations

from foms.services.order_draft_service import SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE

NOTIFICATION_TYPE = "DRAFT_SENT_NOT_REGISTERED"
TITLE = "주문 등록이 안 됐어요"
REMINDER_KEY = "draft_send_reminder"
OWNER_AFTER_MINUTES = 30
ADMIN_AFTER_MINUTES = 120

# 안 보낸 초안(고객명·연락처까지 적고 등록 없이 떠난 것) — 2026-10-26 설계서
# docs/plans/2026-10-26-wizard-unsent-draft-reminder-spec.md. 고객에게 나간 것이 없어 발송한
# 초안보다 느리게(60분), 작성자에게만 알린다.
IDLE_NOTIFICATION_TYPE = "DRAFT_NOT_REGISTERED"
IDLE_REMINDER_KEY = "draft_idle_reminder"
IDLE_AFTER_MINUTES = 60

# 이보다 오래 손대지 않은 초안은 보지 않는다(스윕이 1분마다 돈다 — 대상 수를 묶는다).
IDLE_LOOKBACK_HOURS = 24

# 같은 연락처 주문이 초안 생성 앞뒤 이 시간 안에 있으면 이미 등록한 고객으로 본다.
IDLE_SAME_PHONE_WINDOW_HOURS = 24

_KIND_LABELS = {
    SEND_KIND_CHANNEL_MEASURE: "실측 PUSH",
    SEND_KIND_ALIMTALK: "알림톡",
}
