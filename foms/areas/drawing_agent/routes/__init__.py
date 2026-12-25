"""AI 도면팀원 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.drawing_agent.routes import agent, note_page

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "drawing_agent.api_drawing_agent_digest": agent.api_drawing_agent_digest,
    "drawing_agent.api_drawing_agent_note_answer": agent.api_drawing_agent_note_answer,
    "erp_drawing_workbench.erp_drawing_agent_note": note_page.erp_drawing_agent_note,
}
