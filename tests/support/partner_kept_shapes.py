"""협력사 구역이 저장하는 이름과 모양. 옛 코드를 돌리고 읽어 그대로 옮긴 글자다.

``tests/domains/test_partner_kept_shapes.py`` 가 이 글자와 견준다. 여기 글자를 바꾸면 옛 코드로 되돌렸을 때 읽지
못하는 것이 생기므로, 새 코드에서 이 시험이 빨개지면 글자를 고치지 말고 코드를 고친다.
"""
from __future__ import annotations

import json
from pathlib import Path

#: 표마다 칸 이름과 그 차례.
COLUMNS = {
    "partner_orgs": [
        "id", "name", "biz_reg_no", "is_active", "customer_messaging", "logo_storage_key", "contact_name",
        "contact_phone", "owner_user_id", "created_at", "updated_at",
    ],
    "partner_price_lists": [
        "id", "partner_org_id", "version", "label", "effective_from", "status", "sheet", "rules", "created_by",
        "created_at",
    ],
    "order_item_options": [
        "id", "order_id", "item_uid", "stage", "state", "base_key", "lines", "customs", "changes", "price_list_id",
        "updated_by", "updated_at",
    ],
    "partner_statements": [
        "id", "partner_org_id", "order_id", "doc_no", "statement_date", "status", "revision_of", "price_list_id",
        "drawing_round", "drawing_keys", "groups", "total", "supply", "vat", "prev_balance", "after_balance",
        "reason", "issued_at", "issued_by", "voided_at", "voided_by", "partner_viewed_at", "partner_ack_at",
        "partner_ack_by", "version", "created_by", "created_at", "updated_at",
    ],
    "partner_statement_questions": [
        "id", "statement_id", "line_ref", "text", "asked_by", "asked_at", "answer", "answered_by", "answered_at",
    ],
    "partner_payments": [
        "id", "partner_org_id", "paid_on", "amount", "memo", "statement_id", "recorded_by", "created_at", "voided_at",
        "voided_by", "void_reason",
    ],
}

#: 협력사 직원의 휴대폰에 가는 알림 종류와 제목.
PUSH_TITLES = {
    "PARTNER_DRAWING_READY": "도면 확인 차례",
    "PARTNER_CONSTRUCTION_DATE": "시공일 안내",
    "PARTNER_AS_VISIT": "AS 방문 안내",
    "PARTNER_CONSTRUCTION_DONE": "시공 끝",
    "PARTNER_CONSTRUCTION_UNDONE": "시공 끝 취소",
    "PARTNER_HOLD_CHECK": "보류 확인하는 날",
}

#: 옛 협력사 코드에 글자로 적힌 알림 종류 · 감사 이름 · 쓰기 정책 이름 전부.
NAMES = frozenset({
    "DRAWING_REVISION_REQUEST", "PARTNER_AS_REGISTERED", "PARTNER_AS_UPDATED", "PARTNER_AS_VISIT",
    "PARTNER_CONSTRUCTION_DATE", "PARTNER_CONSTRUCTION_DONE", "PARTNER_CONSTRUCTION_REQUESTED",
    "PARTNER_CONSTRUCTION_UNDONE", "PARTNER_DRAWING_APPROVE", "PARTNER_DRAWING_APPROVED", "PARTNER_DRAWING_READY",
    "PARTNER_DRAWING_RECEIVED", "PARTNER_DRAWING_REQUEST", "PARTNER_DRAWING_REQUESTED",
    "PARTNER_DRAWING_REVISION_REQUESTED", "PARTNER_HOLD_CHECK", "PARTNER_INFO_EDIT", "PARTNER_ITEMS_EDIT", "PARTNER_NOTICE",
    "PARTNER_OPTIONS_CORRECTED", "PARTNER_OPTIONS_FILLED", "PARTNER_ORDER_CREATED", "PARTNER_ORDER_DELETED",
    "PARTNER_ORDER_INFO_EDITED", "PARTNER_ORDER_ITEMS_EDITED", "PARTNER_ORDER_MANAGER_CHANGED", "PARTNER_ORG_CREATED",
    "PARTNER_ORG_LOGO_CHANGED", "PARTNER_ORG_TOGGLED", "PARTNER_PAYMENT_RECORDED", "PARTNER_PAYMENT_VOIDED",
    "PARTNER_PORTAL", "PARTNER_PRICE_LIST_SAVED", "PARTNER_STATEMENT_ACKED", "PARTNER_STATEMENT_ANSWERED",
    "PARTNER_STATEMENT_DRAFT_DISCARDED", "PARTNER_STATEMENT_DRAFT_OPENED", "PARTNER_STATEMENT_DRAFT_SAVED",
    "PARTNER_STATEMENT_DUE", "PARTNER_STATEMENT_ISSUED", "PARTNER_STATEMENT_PROFILE_SAVED",
    "PARTNER_STATEMENT_QUESTION", "PARTNER_STATEMENT_REVISED", "PARTNER_STATEMENT_VOIDED", "PARTNER_USER_CREATED",
    "PARTNER_USER_PASSWORD_RESET", "PARTNER_USER_PHONE_CHANGED", "PARTNER_USER_TOGGLED",
    "PARTNER_WIDTH_PRESETS_SAVED", "QUEST_APPROVAL_CHANGED", "QUEST_ASSIGNEE_APPROVED",
})

SAVED: dict = json.loads(Path(__file__).with_name("partner_kept_saved.json").read_text(encoding="utf-8"))
