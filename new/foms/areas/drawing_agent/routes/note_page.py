"""AI 도면팀원 노트 화면의 주소."""

from __future__ import annotations

from flask import g, render_template

from foms.areas.drawing_agent.service import notes as agent_notes
from foms.areas.drawing_agent.service.note_page import CHOICE_TEXT, can_answer, note_view
from foms.core.auth import login_required
from foms.core.db import get_db

SHOW_NOTES = 4


@login_required
def erp_drawing_agent_note():
    """AI 도면팀원 노트 — 노트가 아직 없으면 안내만."""
    book = agent_notes.load_book(get_db())
    notes = [note_view(n) for n in reversed(book['notes'][-SHOW_NOTES:])]
    return render_template('drawing_agent/agent_note.html', notes=notes,
                           can_answer=can_answer(getattr(g, 'current_user', None)), choice_text=CHOICE_TEXT)
