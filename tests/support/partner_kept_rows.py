"""시공까지 끝난 주문 한 건과 새로 생긴 줄들이 저장된 모양. `partner_kept_shapes.SAVED` 에 합쳐진다."""

from __future__ import annotations

SAVED_ROWS: dict = {
    "DONE_ORDER": {
        "as_lifecycle": {
            "current_cycle_id": "글자",
            "cycles": [
                {
                    "classification": {"as_blueprint": "참거짓", "as_pending": "참거짓", "sales_delivery": "참거짓"},
                    "cycle_id": "글자", "initial_content": "글자", "initial_shipping_date": "없음",
                    "opened_at": "9999-99-99T99:99:99", "opened_by": "수", "opened_by_name": "글자",
                    "pre_register": {
                        "as_axis_status": "없음", "as_billing": "없음", "as_completed_date": "없음",
                        "as_received_date": "없음", "sales_delivery": {}, "status": "COMPLETED",
                    },
                    "received_date": "9999-99-99", "recurrence": "참거짓",
                    "transitions": [
                        {
                            "actor_id": "수", "at": "9999-99-99T99:99:99", "command": "AS_REGISTER", "from": "NONE",
                            "payload": {"as_content_len": "수", "recurrence": "참거짓"}, "seq": "수", "to": "RECEIVED",
                        },
                    ],
                },
            ],
        },
        "assignments": {"owner_team": "DRAWING"},
        "blueprint": {"confirmed_at": "9999-99-99T99:99:99", "confirmed_by": "글자", "customer_confirmed": "참거짓"},
        "drawing_confirmed_at": "9999-99-99T99:99:99", "drawing_confirmed_by": "글자",
        "drawing_current_files": [
            {
                "download_url": "/api/files/download/orders/9/drawing/final.png", "filename": "글자",
                "key": "orders/9/drawing/final.png", "view_url": "/api/files/view/orders/9/drawing/final.png",
            },
        ],
        "drawing_status": "CONFIRMED",
        "drawing_transfer_history": [
            {
                "action": "CONFIRM_RECEIPT", "at": "9999-99-99 99:99:99", "by_user_id": "수", "by_user_name": "글자",
                "files": [
                    {
                        "download_url": "/api/files/download/orders/9/drawing/final.png", "filename": "글자",
                        "key": "orders/9/drawing/final.png", "view_url": "/api/files/view/orders/9/drawing/final.png",
                    },
                ],
                "files_count": "수", "note": "글자",
            },
            {
                "action": "REQUEST_REVISION", "at": "9999-99-99 99:99:99", "by_user_id": "수", "by_user_name": "글자",
                "files": [
                    {
                        "download_url": "/api/files/download/orders/9/drawing_gateway/revisions/9_abc_a.jpg",
                        "file_type": "image", "filename": "글자",
                        "key": "orders/9/drawing_gateway/revisions/9_abc_a.jpg",
                        "view_url": "/api/files/view/orders/9/drawing_gateway/revisions/9_abc_a.jpg",
                    },
                ],
                "files_count": "수", "note": "글자", "partner_org_id": "수",
                "target_drawing_key": "orders/9/drawing/final.png",
                "target_drawing_keys": ["orders/9/drawing/final.png"], "target_drawing_number": "수",
                "target_drawing_numbers": ["수"],
            },
            {"action": "TRANSFER", "at": "9999-99-99 99:99:99", "files": [{"key": "orders/9/drawing/final.png"}]},
        ],
        "flags": {},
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
            "info_edits": [
                {
                    "at": "글자",
                    "before": {
                        "address": "글자", "customer": {"name": "글자", "phone": "글자"}, "measured_on": "9999-99-99",
                        "measured_time": "99:99", "requested_construction": {"date": "9999-99-99", "time": "99:99"},
                    },
                    "by_name": "글자", "by_user_id": "수",
                },
            ],
            "item_edits": [
                {
                    "at": "글자",
                    "before": [
                        {
                            "option_detail": "글자", "product_name": "글자", "quantity": "숫자 글자",
                            "spec_rows": [{"spec_depth": "숫자 글자", "spec_height": "숫자 글자", "spec_width": "숫자 글자"}],
                        },
                    ],
                    "by_name": "글자", "by_user_id": "수",
                },
            ],
            "items": [
                {
                    "option_detail": "글자", "product_name": "글자", "quantity": "숫자 글자",
                    "spec_rows": [{"spec_depth": "숫자 글자", "spec_height": "숫자 글자", "spec_width": "숫자 글자"}],
                },
            ],
            "measured_done": "없음", "measured_on": "9999-99-99", "measured_time": "없음", "memo": "글자",
            "partner_name": "글자", "partner_org_id": "수",
            "requested_construction": {"date": "9999-99-99", "time": "99:99"}, "submitted_at": "글자",
            "submitted_by_name": "글자", "submitted_by_user_id": "수",
        },
        "quests": [
            {
                "approval_mode": "assignee",
                "assignee_approval": {
                    "approved": "참거짓", "approved_at": "9999-99-99T99:99:99", "approved_by": "수",
                    "approved_by_name": "글자",
                },
                "completed_at": "9999-99-99T99:99:99", "created_at": "9999-99-99T99:99:99", "description": "글자",
                "owner_person": "빈 글자", "owner_team": "CS", "required_approvals": ["CS", "SALES"], "stage": "글자",
                "status": "COMPLETED", "team_approvals": {}, "title": "글자", "updated_at": "9999-99-99T99:99:99",
            },
            {
                "approval_mode": "assignee",
                "assignee_approval": {
                    "approved": "참거짓", "approved_at": "없음", "approved_by": "없음", "approved_by_name": "없음",
                },
                "created_at": "9999-99-99T99:99:99", "description": "글자", "owner_person": "숫자 글자",
                "owner_team": "DRAWING", "required_approvals": ["DRAWING"], "stage": "DRAWING", "status": "OPEN",
                "team_approvals": {}, "title": "글자", "updated_at": "9999-99-99T99:99:99",
            },
        ],
        "shipment": {
            "as_billing": {
                "amount": "없음", "confirmed": "참거짓", "decided_at": "빈 글자", "decided_by": "빈 글자", "reason": "빈 글자",
                "type": "undecided",
            },
            "as_blueprint": "참거짓", "as_content": "글자",
            "as_log": [
                {
                    "by": "글자", "by_id": "수", "cycle_id": "글자", "edited_at": "없음", "edited_by": "없음", "id": "글자",
                    "round": "수", "text": "글자", "ts": "9999-99-99T99:99:99", "type": "reception",
                },
                {
                    "by": "글자", "by_id": "없음", "cycle_id": "글자", "edited_at": "없음", "edited_by": "없음", "id": "글자",
                    "round": "수", "text": "글자", "ts": "9999-99-99T99:99:99", "type": "system",
                },
            ],
            "as_pending": "참거짓", "sales_delivery": "참거짓",
        },
        "site": {"address_detail": "빈 글자", "address_full": "글자", "address_main": "글자"}, "source": "PARTNER",
        "totals": {
            "balance_amount": "수", "contract_total": "수", "deposit_amount": "수", "discount_amount": "수",
            "final_amount": "수", "free_input_amount": "수", "items_total": "수", "shipping_price": "수",
        },
        "workflow": {"stage": "COMPLETED"},
    },
    "FILE_KEYS": [
        "orders/9/as/9_abc_a.jpg", "orders/9/partner_draft/9_abc_a.jpg", "orders/9/partner_measurement/9_abc_a.jpg",
    ],
    "ROWS": {
        "partner_price_lists": [
            {
                "rules": {"ja_decimals": "수", "meter_decimals": "수"},
                "sheet": {
                    "brand": "글자",
                    "categories": [
                        {
                            "headers": ["글자"], "id": "글자", "layout": {},
                            "rows": [
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {"dim": "depth", "group": "EP", "max": "수"}, "for_products": [],
                                            "key": "글자", "kind": "band", "name_col": "수", "partner_label": "빈 글자",
                                            "pick_names": ["글자"], "pickable": "참거짓", "price_col": "수",
                                            "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {"dim": "depth", "group": "EP", "min": "수"}, "for_products": [],
                                            "key": "글자", "kind": "band", "name_col": "수", "partner_label": "빈 글자",
                                            "pick_names": ["글자"], "pickable": "참거짓", "price_col": "수",
                                            "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": ["글자"], "key": "글자", "kind": "count",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": [], "key": "글자", "kind": "count",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                            ],
                            "side": "left", "title": "글자", "types": ["price", "text"],
                        },
                        {
                            "headers": ["글자"], "id": "글자", "layout": {},
                            "rows": [
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": [], "key": "글자", "kind": "ja",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "product", "unit": "글자",
                                        },
                                    ],
                                },
                            ],
                            "side": "left", "title": "글자", "types": ["price", "text"],
                        },
                    ],
                    "retired": [], "schema": "수", "seq": "수",
                },
                "status": "ACTIVE",
            },
            {
                "rules": {"ja_decimals": "수", "meter_decimals": "수"},
                "sheet": {
                    "brand": "글자",
                    "categories": [
                        {
                            "headers": ["글자"], "id": "글자", "layout": {},
                            "rows": [
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {"dim": "depth", "group": "EP", "max": "수"}, "for_products": [],
                                            "key": "글자", "kind": "band", "name_col": "수", "partner_label": "빈 글자",
                                            "pick_names": ["글자"], "pickable": "참거짓", "price_col": "수",
                                            "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {"dim": "depth", "group": "EP", "min": "수"}, "for_products": [],
                                            "key": "글자", "kind": "band", "name_col": "수", "partner_label": "빈 글자",
                                            "pick_names": ["글자"], "pickable": "참거짓", "price_col": "수",
                                            "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": ["글자"], "key": "글자", "kind": "count",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": [], "key": "글자", "kind": "count",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "option", "unit": "글자",
                                        },
                                    ],
                                },
                            ],
                            "side": "left", "title": "글자", "types": ["price", "text"],
                        },
                        {
                            "headers": ["글자"], "id": "글자", "layout": {},
                            "rows": [
                                {
                                    "cells": ["글자", "수"],
                                    "items": [
                                        {
                                            "cond": {}, "for_products": [], "key": "글자", "kind": "ja",
                                            "name_col": "수", "partner_label": "빈 글자", "pick_names": ["글자"],
                                            "pickable": "참거짓", "price_col": "수", "role": "product", "unit": "글자",
                                        },
                                    ],
                                },
                            ],
                            "side": "left", "title": "글자", "types": ["price", "text"],
                        },
                    ],
                    "retired": [], "schema": "수", "seq": "수",
                },
                "status": "RETIRED",
            },
        ],
        "order_item_options": [
            {"changes": [], "customs": [], "lines": [], "stage": "CURRENT", "state": "none"},
            {"changes": [], "customs": [], "lines": [], "stage": "PARTNER", "state": "none"},
            {
                "changes": [], "customs": [], "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}],
                "stage": "CONFIRMED", "state": "chosen",
            },
            {
                "changes": [], "customs": [], "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}],
                "stage": "CURRENT", "state": "chosen",
            },
            {
                "changes": [], "customs": [], "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}],
                "stage": "PARTNER", "state": "chosen",
            },
            {
                "changes": [], "customs": [{"text": "글자"}],
                "lines": [{"key": "글자", "memo": "글자", "name": "글자", "qty": "숫자 글자"}], "stage": "CURRENT",
                "state": "chosen",
            },
            {
                "changes": [], "customs": [{"text": "글자"}],
                "lines": [{"key": "글자", "memo": "글자", "name": "글자", "qty": "숫자 글자"}], "stage": "PARTNER",
                "state": "chosen",
            },
            {
                "changes": [], "customs": [{"text": "글자"}],
                "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}], "stage": "PARTNER",
                "state": "chosen",
            },
            {
                "changes": [{"from": "글자", "name": "글자", "reason": "글자", "to": "글자"}], "customs": [{"text": "글자"}],
                "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}], "stage": "CONFIRMED",
                "state": "chosen",
            },
            {
                "changes": [{"from": "글자", "name": "글자", "reason": "글자", "to": "글자"}], "customs": [{"text": "글자"}],
                "lines": [{"key": "글자", "memo": "빈 글자", "name": "글자", "qty": "숫자 글자"}], "stage": "CURRENT",
                "state": "chosen",
            },
        ],
        "partner_statements": [
            {
                "drawing_keys": [],
                "groups": [
                    {
                        "item_uid": "글자",
                        "lines": [
                            {
                                "amount": "수", "basis": "글자", "key": "글자", "name": "글자", "orig_unit_price": "수",
                                "qty": "숫자 글자", "reason": "글자", "source": "edited", "spec": "빈 글자", "unit": "글자",
                                "unit_price": "수",
                            },
                            {
                                "amount": "수", "basis": "글자", "key": "글자", "name": "글자", "qty": "숫자 글자", "row": "수",
                                "source": "auto", "spec": "글자", "unit": "글자", "unit_price": "수", "width": "수",
                                "width_minus": "수", "width_reason": "글자",
                            },
                            {
                                "amount": "수", "basis": "글자", "key": "없음", "name": "글자", "qty": "숫자 글자",
                                "reason": "없음", "source": "custom", "spec": "빈 글자", "unit": "글자", "unit_price": "수",
                            },
                        ],
                        "needs": [], "no": "수", "notes": [], "subtotal": "수", "title": "글자",
                    },
                ],
                "status": "VOID",
            },
        ],
    },
}
