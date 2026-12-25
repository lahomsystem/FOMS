"""AI 도면팀원 노트 화면의 규칙."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from foms.services import drawing_agent_notes as agent_notes

CHOICE_TEXT = agent_notes.CHOICE_TEXT

RULE_TEXT = {'head': '머리칸 빈칸', 'unsorted': '미분류 그림', 'dup': '같은 그림 두 번', 'outside': '테두리 밖 그림',
             'text': '작은 치수 글자', 'bom': '자재표 다름'}


def can_answer(user: Any) -> bool:
    return bool(user) and (getattr(user, 'role', '') == 'ADMIN' or (getattr(user, 'team', '') or '').upper() == 'DRAWING')


def _side_view(side: dict[str, Any]) -> dict[str, Any]:
    order, key = side.get('order'), side.get('key') or ''
    return {'label': side.get('label'), 'order': order,
            'src': f'/api/orders/{int(order)}/drawing-wizard/asset-raw?key={quote(key, safe="")}' if order and key else None}


def note_view(note: dict[str, Any]) -> dict[str, Any]:
    questions = []
    for q in note.get('questions') or []:
        ans = q.get('answer') if isinstance(q.get('answer'), dict) else None
        questions.append({'id': q.get('id'), 'sim': round(float(q.get('sim') or 0) * 100), 'a': _side_view(q.get('a') or {}),
                          'b': _side_view(q.get('b') or {}),
                          'answer': {'choice': ans.get('choice'), 'text': CHOICE_TEXT.get(ans.get('choice'), ''),
                                     'name': ans.get('name') or ''} if ans else None})
    stats = note.get('stats') or {}
    review = note.get('review') or {}
    return {'id': note.get('id'), 'title': note.get('title') or note.get('id'), 'stats': stats,
            'review': [{'rule': RULE_TEXT.get(rule, rule), 'seen': v.get('seen', 0), 'off': v.get('off', 0)} for rule, v in review.items()],
            'changes': note.get('changes') or [], 'questions': questions}
