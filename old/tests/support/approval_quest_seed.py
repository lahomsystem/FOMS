"""승인 방식별 quest dict 만들기 — 팀 승인 · 담당자 승인 quest 를 여러 시험 파일이 같이 쓴다."""

from __future__ import annotations


def team_quest(stage_code: str, teams: list[str]) -> dict:
    return {
        "stage": stage_code,
        "title": f"{stage_code} quest",
        "description": "",
        "owner_team": teams[0] if teams else "",
        "owner_person": "",
        "status": "OPEN",
        "required_approvals": list(teams),
        "team_approvals": {
            t: {"approved": False, "approved_by": None, "approved_at": None} for t in teams
        },
        "approval_mode": "team",
        "assignee_approval": None,
        "created_at": "2026-07-24T00:00:00",
        "updated_at": "2026-07-24T00:00:00",
    }


def assignee_quest(stage_code: str) -> dict:
    return {
        "stage": stage_code,
        "title": f"{stage_code} quest",
        "description": "",
        "owner_team": "SALES",
        "owner_person": "",
        "status": "OPEN",
        "required_approvals": ["SALES"],
        "team_approvals": {},
        "approval_mode": "assignee",
        "assignee_approval": {
            "approved": False, "approved_by": None,
            "approved_by_name": None, "approved_at": None,
        },
        "created_at": "2026-07-24T00:00:00",
        "updated_at": "2026-07-24T00:00:00",
    }
