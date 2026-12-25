"""협력사 구역이 저장하는 이름과 모양. 옛 코드를 돌리고 읽어 그대로 옮긴 글자다.

``tests/domains/test_partner_kept_shapes.py`` 가 이 글자와 견준다. 여기 글자를 바꾸면 옛 코드로 되돌렸을 때 읽지
못하는 것이 생기므로, 새 코드에서 이 시험이 빨개지면 글자를 고치지 말고 코드를 고친다.
"""
from __future__ import annotations

from tests.support.partner_kept_rows import SAVED_ROWS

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
}

#: 옛 협력사 코드에 글자로 적힌 알림 종류 · 감사 이름 · 쓰기 정책 이름 전부.
NAMES = frozenset({
    "DRAWING_REVISION_REQUEST", "PARTNER_AS_REGISTERED", "PARTNER_AS_UPDATED", "PARTNER_AS_VISIT",
    "PARTNER_CONSTRUCTION_DATE", "PARTNER_CONSTRUCTION_DONE", "PARTNER_CONSTRUCTION_REQUESTED",
    "PARTNER_CONSTRUCTION_UNDONE", "PARTNER_DRAWING_APPROVE", "PARTNER_DRAWING_APPROVED", "PARTNER_DRAWING_READY",
    "PARTNER_DRAWING_RECEIVED", "PARTNER_DRAWING_REQUEST", "PARTNER_DRAWING_REQUESTED",
    "PARTNER_DRAWING_REVISION_REQUESTED", "PARTNER_INFO_EDIT", "PARTNER_ITEMS_EDIT", "PARTNER_NOTICE",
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

SAVED: dict = {
    "STEPS": {
        "주문 넣기": {
            "알림": ["PARTNER_CONSTRUCTION_REQUESTED", "PARTNER_ORDER_CREATED"],
            "감사": {"PARTNER_ORDER_CREATED": ["partner_org_id"]},
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "파일 올리기 photo": {
            "알림": [],
            "감사": {
                "FILE_UPLOADED": [
                    "attachment_id", "category", "customer_name", "filename", "order_type", "storage_key",
                ],
            },
            "캐시": ["construction", "drawing", "measurement", "orders", "production", "shipment"],
        },
        "파일 올리기 draft": {
            "알림": [],
            "감사": {
                "FILE_UPLOADED": [
                    "attachment_id", "category", "customer_name", "filename", "order_type", "storage_key",
                ],
            },
            "캐시": ["construction", "drawing", "measurement", "orders", "production", "shipment"],
        },
        "사진을 제품에 잇기": {
            "알림": [], "감사": {}, "캐시": ["construction", "drawing", "measurement", "orders", "production", "shipment"],
        },
        "품목 고치기": {
            "알림": ["PARTNER_ORDER_ITEMS_EDITED"],
            "감사": {"PARTNER_ORDER_ITEMS_EDITED": ["after", "attachments_moved", "before", "partner_org_id"]},
            "캐시": ["drawing", "orders"],
        },
        "정보 고치기": {
            "알림": ["PARTNER_CONSTRUCTION_REQUESTED", "PARTNER_ORDER_INFO_EDITED"],
            "감사": {"PARTNER_ORDER_INFO_EDITED": ["address_changed", "info", "partner_org_id", "request_changed"]},
            "캐시": ["drawing", "orders"],
        },
        "도면 수정 요청": {
            "알림": ["DRAWING_REVISION"], "감사": {"PARTNER_DRAWING_REVISION_REQUESTED": ["files", "partner_org_id"]},
            "캐시": ["construction", "drawing", "orders", "production"],
        },
        "도면 받음": {
            "알림": [],
            "감사": {
                "PARTNER_DRAWING_RECEIVED": [
                    "drawing_round", "excluded_keys", "final_drawing_keys", "partner_org_id",
                ],
            },
            "캐시": ["drawing", "orders", "production"],
        },
        "도면 확정": {
            "알림": [],
            "감사": {
                "PARTNER_DRAWING_APPROVED": [
                    "drawing_round", "final_drawing_keys", "options_fingerprint", "partner_org_id",
                ],
            },
            "캐시": ["orders", "production"],
        },
        "AS 접수": {
            "알림": ["PARTNER_AS_REGISTERED"],
            "감사": {
                "AS_RECEIVED": ["change_set", "customer_name", "order_type", "received_date"],
                "PARTNER_AS_REGISTERED": ["partner_org_id"],
            },
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "AS 사진": {
            "알림": [],
            "감사": {
                "FILE_UPLOADED": [
                    "attachment_id", "category", "customer_name", "filename", "order_type", "storage_key",
                ],
            },
            "캐시": ["construction", "drawing", "measurement", "orders", "production", "shipment"],
        },
        "AS 고치기": {
            "알림": [],
            "감사": {
                "AS_RECEIVED": ["change_set", "customer_name", "order_type", "received_date"],
                "PARTNER_AS_UPDATED": ["partner_org_id"],
            },
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "AS 방에 보내기": {"알림": [], "감사": {}, "캐시": []},
        "실측 전 주문 넣기": {
            "알림": ["PARTNER_CONSTRUCTION_REQUESTED", "PARTNER_ORDER_CREATED"],
            "감사": {"PARTNER_ORDER_CREATED": ["partner_org_id"]},
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "도면 요청": {
            "알림": ["PARTNER_ORDER_CREATED"], "감사": {"PARTNER_DRAWING_REQUESTED": ["partner_org_id"]},
            "캐시": ["drawing", "measurement", "orders"],
        },
        "지울 주문 넣기": {
            "알림": ["PARTNER_ORDER_CREATED"], "감사": {"PARTNER_ORDER_CREATED": ["partner_org_id"]},
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "주문 지우기": {
            "알림": ["PARTNER_ORDER_DELETED"],
            "감사": {"PARTNER_ORDER_DELETED": ["order_id", "partner_org_id", "reason", "stage"]},
            "캐시": ["construction", "drawing", "history", "measurement", "orders", "production", "shipment"],
        },
        "내 전화 고치기": {
            "알림": [], "감사": {"PARTNER_USER_PHONE_CHANGED": ["orders_updated", "partner_org_id"]},
            "캐시": ["drawing", "orders"],
        },
        "명세서 초안": {
            "알림": [], "감사": {"PARTNER_STATEMENT_DRAFT_OPENED": ["doc_no", "order_id", "partner_org_id", "total"]},
            "캐시": [],
        },
        "명세서 옵션 고치기": {
            "알림": [],
            "감사": {
                "PARTNER_OPTIONS_CORRECTED": [
                    "after", "before", "doc_no", "items", "order_id", "partner_org_id", "total",
                ],
            },
            "캐시": [],
        },
        "명세서 저장": {
            "알림": [],
            "감사": {
                "PARTNER_STATEMENT_DRAFT_SAVED": [
                    "doc_no", "edits", "order_id", "partner_org_id", "total", "width_edits",
                ],
            },
            "캐시": [],
        },
        "명세서 발행": {
            "알림": [],
            "감사": {"PARTNER_STATEMENT_ISSUED": ["doc_no", "order_id", "partner_org_id", "revision_of", "total"]},
            "캐시": [],
        },
        "명세서 문의": {
            "알림": [],
            "감사": {"PARTNER_STATEMENT_QUESTION": ["doc_no", "line_ref", "order_id", "partner_org_id", "question_id"]},
            "캐시": [],
        },
        "명세서 문의에 답하기": {
            "알림": [],
            "감사": {"PARTNER_STATEMENT_ANSWERED": ["doc_no", "order_id", "partner_org_id", "question_id", "total"]},
            "캐시": [],
        },
        "명세서 확인": {"알림": [], "감사": {"PARTNER_STATEMENT_ACKED": ["doc_no", "order_id", "partner_org_id"]}, "캐시": []},
        "입금 적기": {
            "알림": [], "감사": {"PARTNER_PAYMENT_RECORDED": ["amount", "paid_on", "partner_org_id", "statement_id"]},
            "캐시": [],
        },
        "입금 지우기": {"알림": [], "감사": {"PARTNER_PAYMENT_VOIDED": ["amount", "partner_org_id", "reason"]}, "캐시": []},
        "명세서 수정본": {
            "알림": [],
            "감사": {
                "PARTNER_STATEMENT_REVISED": [
                    "doc_no", "order_id", "partner_org_id", "reason", "revision_of", "total",
                ],
            },
            "캐시": [],
        },
        "수정본 발행": {
            "알림": [],
            "감사": {"PARTNER_STATEMENT_ISSUED": ["doc_no", "order_id", "partner_org_id", "revision_of", "total"]},
            "캐시": [],
        },
        "명세서 무르기": {
            "알림": [], "감사": {"PARTNER_STATEMENT_VOIDED": ["doc_no", "order_id", "partner_org_id", "reason", "total"]},
            "캐시": [],
        },
        "발행 재촉": {"알림": ["PARTNER_STATEMENT_DUE"], "감사": {}, "캐시": []},
        "버릴 초안": {
            "알림": [], "감사": {"PARTNER_STATEMENT_DRAFT_OPENED": ["doc_no", "order_id", "partner_org_id", "total"]},
            "캐시": [],
        },
        "초안 버리기": {
            "알림": [], "감사": {"PARTNER_STATEMENT_DRAFT_DISCARDED": ["doc_no", "order_id", "partner_org_id", "total"]},
            "캐시": [],
        },
        "단가표 저장": {
            "알림": [], "감사": {"PARTNER_PRICE_LIST_SAVED": ["effective_from", "partner_org_id", "version"]}, "캐시": [],
        },
        "양식 정보 저장": {
            "알림": [], "감사": {"PARTNER_STATEMENT_PROFILE_SAVED": ["changed", "partner_org_id", "version"]}, "캐시": [],
        },
        "빼는 폭 저장": {
            "알림": [], "감사": {"PARTNER_WIDTH_PRESETS_SAVED": ["changed", "partner_org_id", "version"]}, "캐시": [],
        },
        "협력사 만들기": {"알림": [], "감사": {"PARTNER_ORG_CREATED": []}, "캐시": []},
        "로고 바꾸기": {"알림": [], "감사": {"PARTNER_ORG_LOGO_CHANGED": []}, "캐시": []},
        "직원 만들기": {"알림": [], "감사": {"PARTNER_USER_CREATED": ["partner_org_id"]}, "캐시": []},
        "직원 전화 고치기": {"알림": [], "감사": {"PARTNER_USER_PHONE_CHANGED": ["orders_updated"]}, "캐시": []},
        "직원 비밀번호 바꾸기": {"알림": [], "감사": {"PARTNER_USER_PASSWORD_RESET": []}, "캐시": []},
        "직원 끄기": {"알림": [], "감사": {"PARTNER_USER_TOGGLED": ["is_active"]}, "캐시": []},
        "협력사 끄기": {"알림": [], "감사": {"PARTNER_ORG_TOGGLED": ["is_active"]}, "캐시": []},
        "공지": {"알림": ["PARTNER_NOTICE"], "감사": {}, "캐시": []}, "공지 확인": {"알림": [], "감사": {}, "캐시": []},
        "옵션 채우기": {
            "알림": [],
            "감사": {"PARTNER_OPTIONS_FILLED": ["confirmed", "items", "order_id", "partner_org_id", "stages"]},
            "캐시": [],
        },
    },
    "SETTINGS": {
        "partner_statement_profile": {
            "value": {
                "receivers": {
                    "9": {"address": "빈 글자", "biz_item": "빈 글자", "biz_type": "빈 글자", "ceo": "글자", "doc_prefix": "RD"},
                },
                "supplier": {
                    "accounts": "글자", "address": "빈 글자", "biz_item": "빈 글자", "biz_no": "빈 글자", "biz_type": "빈 글자",
                    "caution": "빈 글자", "ceo": "빈 글자", "doc_prefix": "AB", "name": "글자", "pay_deadline": "빈 글자",
                    "phone": "빈 글자", "tax_notice": "빈 글자",
                },
            },
            "description": "협력사 거래명세서 양식 정보",
        },
        "partner_statement_reminder_state": {
            "value": {"alerted": {"9:9-9-9": "9999-99-99"}}, "description": "협력사 명세서 발행 알림 — 알린 주문 · 출고일",
        },
        "partner_width_presets": {
            "value": {"orgs": {"9": [{"minus": "수", "name": "글자", "product": "글자"}]}},
            "description": "협력사 명세서 빼는 폭 단추",
        },
    },
    "WAITING_ORDER": {
        "assignments": {"owner_team": "CS"}, "flags": {},
        "items": [
            {
                "option_detail": "글자", "product_name": "글자", "quantity": "숫자 글자",
                "spec_rows": [{"spec_depth": "숫자 글자", "spec_height": "숫자 글자", "spec_width": "숫자 글자"}], "uid": "글자",
            },
        ],
        "meta": {"created_via": "PARTNER_PORTAL"}, "notes": "글자",
        "parties": {
            "customer": {"name": "글자", "phone": "글자"},
            "manager": {"name": "글자", "partner_user_id": "수", "partner_user_name": "글자", "phone": "글자"},
            "orderer": {"name": "글자"},
        },
        "partner_intake": {
            "address": "글자", "customer": {"name": "글자", "phone": "글자"},
            "items": [
                {
                    "option_detail": "글자", "product_name": "글자", "quantity": "숫자 글자",
                    "spec_rows": [{"spec_depth": "숫자 글자", "spec_height": "숫자 글자", "spec_width": "숫자 글자"}],
                },
            ],
            "measured_done": "참거짓", "measured_on": "9999-99-99", "measured_time": "99:99", "memo": "글자",
            "partner_name": "글자", "partner_org_id": "수",
            "requested_construction": {"date": "9999-99-99", "time": "99:99"}, "submitted_at": "글자",
            "submitted_by_name": "글자", "submitted_by_user_id": "수",
        },
        "quests": [
            {
                "approval_mode": "assignee",
                "assignee_approval": {
                    "approved": "참거짓", "approved_at": "없음", "approved_by": "없음", "approved_by_name": "없음",
                },
                "created_at": "9999-99-99T99:99:99", "description": "글자", "owner_person": "숫자 글자", "owner_team": "CS",
                "required_approvals": ["CS", "SALES"], "stage": "MEASURE", "status": "OPEN", "team_approvals": {},
                "title": "글자", "updated_at": "9999-99-99T99:99:99",
            },
        ],
        "site": {"address_full": "글자"}, "source": "PARTNER",
        "totals": {
            "balance_amount": "수", "contract_total": "수", "deposit_amount": "수", "discount_amount": "수",
            "final_amount": "수", "free_input_amount": "수", "items_total": "수", "shipping_price": "수",
        },
        "workflow": {"stage": "MEASURE", "stage_updated_at": "9999-99-99T99:99:99"},
    },
    **SAVED_ROWS,
}
