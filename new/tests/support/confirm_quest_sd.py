"""고객 컨펌 단계 주문 JSON 재료 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations


def open_confirm_quest() -> dict:
    """아직 승인 전인 고객 컨펌 quest 한 칸."""
    return {
        "stage": "CONFIRM", "title": "고객 컨펌", "description": "", "owner_team": "SALES",
        "owner_person": "", "status": "OPEN", "required_approvals": ["CS", "SALES"],
        "team_approvals": {}, "approval_mode": "assignee",
        "assignee_approval": {"approved": False, "approved_by": None, "approved_by_name": None, "approved_at": None},
        "created_at": "2026-09-16T00:00:00", "updated_at": "2026-09-16T00:00:00",
    }


def lee_daeun_sd() -> dict:
    """이다은 담당이 고객 컨펌을 이미 완료한 CONFIRM 단계 주문 JSON."""
    return {
        "workflow": {"stage": "CONFIRM", "history": [{"stage": "CONFIRM", "note": "도면 수령 확정"}]},
        "quests": [{
            "stage": "고객컨펌", "title": "고객 컨펌", "status": "COMPLETED", "approval_mode": "assignee",
            "required_approvals": ["CS", "SALES"], "team_approvals": {},
            "assignee_approval": {
                "approved": True, "approved_by": 12, "approved_by_name": "이다은담당",
                "approved_at": "2026-09-16T10:00:00",
            },
            "completed_at": "2026-09-16T10:00:00", "updated_at": "2026-09-16T10:00:00",
        }],
        "blueprint": {
            "customer_confirmed": True, "confirmed_at": "2026-09-16T10:00:00", "confirmed_by": "이다은담당",
        },
    }
