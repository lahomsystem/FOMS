"""AI 도면팀원 노트의 규칙."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from foms.areas.drawing_agent.queries import memory
from foms.areas.drawing_agent.queries.notice import add_note_notice
from foms.areas.drawing_agent.service.account import AGENT_NAME, ensure_agent_user
from foms.areas.drawing_wizard.service.part_memory import real_orders
from foms.core.settings import SavedSetting, locked_setting, saved_setting, write_setting
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.recipients import fan_out_new_notification
from models import DrawingPartMemory

SETTING_KEY = 'drawing_agent_notes'
NOTIFICATION_TYPE = 'DRAWING_AGENT_NOTE'
NOTE_URL = '/erp/drawing-workbench/agent-note'
KEEP_NOTES = 26
KEEP_ASKED = 500
MAX_QUESTIONS = 3
ASK_WINDOW_DAYS = 28
MAX_ASK_ROWS = 1500
MIN_SIM = 0.95
MIN_SIM_DOOR = 0.985
MAX_REVIEW_ORDERS = 300
CHOICES = ('a', 'b', 'both')
CHOICE_TEXT = {'a': '왼쪽이 맞아요', 'b': '오른쪽이 맞아요', 'both': '둘 다 맞아요(그림마다 달라요)'}
KST = timedelta(hours=9)
#: 밤 작업과 연구 루틴이 함께 쓰는 파일이라 이 구역에 따로 두지 않는다. 두 벌이 되면 노트의 '바뀐 것' 이 갈린다.
_CHANGES = Path(__file__).resolve().parents[3] / "services" / "drawing_agent_changes.json"
_DOOR_PAIRS = (frozenset({'정면·내부', '정면·도어'}), frozenset({'입체·내부', '입체·도어'}))
REVIEW_RULES = ('head', 'unsorted', 'dup', 'outside', 'text', 'bom')   # review-memo.js 규칙 — 모르는 key 는 세지 않는다


class NoteError(ValueError):
    """잘못된 답(없는 노트 · 질문 · 고르기) — API 는 400/404 로 바꾼다."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def week_start(now_utc: datetime) -> datetime:
    """KST 기준 이번 주 월요일 00:00 을 UTC naive 로."""
    kst = now_utc + KST
    monday = (kst - timedelta(days=kst.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return monday - KST


def week_id(now_utc: datetime) -> str:
    year, week, _ = (now_utc + KST).isocalendar()
    return f'{year}-W{week:02d}'


def week_title(start_utc: datetime) -> str:
    """'10월 4주' — 지난주(노트가 정리하는 주) 월요일 기준."""
    last = start_utc + KST - timedelta(days=7)
    return f'{last.month}월 {(last.day - 1) // 7 + 1}주'


def load_book(db) -> dict[str, Any]:
    return _book(saved_setting(db, SETTING_KEY))


def _book_for_writing(db) -> dict[str, Any]:
    """고쳐서 통째로 다시 쓸 노트. 읽을 때부터 잠그고 새로 읽는다. 커밋하거나 되돌리면 풀린다.

    줄이 아직 없어도 이름으로 잠겨, 둘이 함께 첫 줄을 만들지 않는다.
    """
    return _book(locked_setting(db, SETTING_KEY))


def _book(saved: SavedSetting) -> dict[str, Any]:
    value = saved.value if isinstance(saved.value, dict) else {}
    notes = value.get('notes') if isinstance(value.get('notes'), list) else []
    asked = value.get('asked') if isinstance(value.get('asked'), list) else []
    return {'notes': notes, 'asked': asked, 'version': saved.version}


def questions_of(note: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
    """노트의 질문마다 (질문, 답). 아직 답하지 않았으면 답은 None 이다."""
    return [(q, q.get('answer') if isinstance(q.get('answer'), dict) else None) for q in note.get('questions') or []]


def _store(db, book: dict[str, Any]) -> None:
    write_setting(db, SETTING_KEY, {'notes': book['notes'][-KEEP_NOTES:], 'asked': book['asked'][-KEEP_ASKED:]},
                  description='AI 도면팀원 주간 노트 · 물어본 쌍(최근 26주)')


def load_changes() -> list[dict[str, str]]:
    try:
        items = json.loads(_CHANGES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return [i for i in items if isinstance(i, dict) and isinstance(i.get('date'), str) and isinstance(i.get('text'), str)]


def _door_only(a: str, b: str) -> bool:
    return frozenset({a, b}) in _DOOR_PAIRS


def label_stats(db, start: datetime, end: datetime) -> dict[str, Any]:
    rows = memory.picked_labels(db, real_orders, start, end)
    pairs: dict[tuple[str, str], int] = {}
    for ai, label in rows:
        if ai and ai != label:
            pairs[(ai, label)] = pairs.get((ai, label), 0) + 1
    top = sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    return {
        'labels': len(rows),
        'agree': sum(1 for ai, label in rows if ai and ai == label),
        'changed': sum(pairs.values()),
        'top_changes': [[ai, label, n] for (ai, label), n in top],
        'new_rows': memory.count_new(db, real_orders, start, end),
    }


def _count_review(out: dict[str, dict[str, int]], review: dict[str, Any]) -> None:
    """시트 하나의 검수 기록을 `out` 에 더한다. 한 시트에서 같은 메모가 여러 번 나와도 한 번만 센다."""
    for field in ('seen', 'off'):
        for rule in {str(k).split(':', 1)[0] for k in (review.get(field) or [])} & set(REVIEW_RULES):
            out.setdefault(rule, {'seen': 0, 'off': 0})[field] += 1


def review_stats(db, start: datetime, end: datetime) -> dict[str, dict[str, int]]:
    """그 주 그림을 다룬 주문의 시트 검수 메모 기록 — 메모마다 보인 시트 수 · 끈 시트 수."""
    order_ids = memory.touched_orders(db, real_orders, start, end, MAX_REVIEW_ORDERS)
    out: dict[str, dict[str, int]] = {}
    if not order_ids:
        return out
    for sd in memory.order_docs(db, order_ids):
        wizard = sd.get('drawing_wizard') if isinstance(sd, dict) else None
        for sheet in (wizard.get('sheets') or []) if isinstance(wizard, dict) else []:
            review = sheet.get('review') if isinstance(sheet, dict) else None
            if isinstance(review, dict):
                _count_review(out, review)
    return dict(sorted(out.items()))


def _side(row: DrawingPartMemory) -> dict[str, Any]:
    return {'mem': row.id, 'order': row.order_id, 'key': row.asset_key, 'label': row.label}


def _askable_rows(db, now: datetime) -> list[DrawingPartMemory]:
    """물어볼 수 있는 기억 줄. 서로 견줄 수 있게 가장 많이 쓰인 특징 판의 줄만 최근 것부터 준다."""
    found = memory.comparable_rows(db, real_orders, now - timedelta(days=ASK_WINDOW_DAYS), MAX_ASK_ROWS)
    rows = [r for r in found if r.feat and len(r.feat) == 1536]
    versions: dict[str, int] = {}
    for r in rows:
        versions[r.feat_v] = versions.get(r.feat_v, 0) + 1
    main = max(versions, key=versions.get, default=None)
    return [r for r in rows if r.feat_v == main]


def _worth_asking(a: DrawingPartMemory, b: DrawingPartMemory, sim: float, seen: set[str]) -> bool:
    """닮은 두 그림의 이름표가 달라 물어볼 만한지. 같은 그림이거나 이미 물은 쌍이면 묻지 않는다."""
    if a.label == b.label or (a.order_id == b.order_id and a.asset_key == b.asset_key):
        return False
    if _door_only(a.label, b.label) and sim < MIN_SIM_DOOR:
        return False
    return f'{min(a.id, b.id)}-{max(a.id, b.id)}' not in seen


def _alike_pairs(rows: list[DrawingPartMemory], seen: set[str]) -> list[tuple[float, int, int]]:
    """물어볼 만한 쌍을 (닮은 정도, 줄 번호, 줄 번호)로, 많이 닮은 것부터 준다."""
    feats = np.stack([np.frombuffer(r.feat, dtype='<f2').astype(np.float32) for r in rows])
    sims = feats @ feats.T
    ii, jj = np.where(np.triu(sims >= MIN_SIM, k=1))
    pairs = [(float(sims[i, j]), i, j) for i, j in zip(ii.tolist(), jj.tolist())]
    return sorted((p for p in pairs if _worth_asking(rows[p[1]], rows[p[2]], p[0], seen)), key=lambda t: -t[0])


def find_questions(db, now: datetime, asked: list[str]) -> list[dict[str, Any]]:
    """도면팀에 물어볼 닮은 그림 쌍을 고른다. 그림 하나는 한 번만 묻는다."""
    rows = _askable_rows(db, now)
    if len(rows) < 2:
        return []
    out: list[dict[str, Any]] = []
    used: set[int] = set()
    for sim, i, j in _alike_pairs(rows, set(asked)):
        if i in used or j in used:
            continue
        used.update((i, j))
        out.append({'id': f'q{len(out) + 1}', 'sim': round(sim, 3), 'a': _side(rows[i]), 'b': _side(rows[j]), 'answer': None})
        if len(out) >= MAX_QUESTIONS:
            break
    return out


def build_note(db, now: datetime, book: dict[str, Any]) -> dict[str, Any]:
    start = week_start(now)
    prev = start - timedelta(days=7)
    last_at = book['notes'][-1].get('created_at') if book['notes'] else None
    since_day = (last_at or (prev + KST).isoformat())[:10]
    return {
        'id': week_id(now), 'title': week_title(start), 'created_at': now.isoformat(timespec='seconds'),
        'window': [prev.isoformat(timespec='seconds'), start.isoformat(timespec='seconds')],
        'stats': label_stats(db, prev, start), 'review': review_stats(db, prev, start),
        'changes': [c for c in load_changes() if c['date'] >= since_day][-10:],
        'questions': find_questions(db, now, book['asked']),
    }


def summary_line(note: dict[str, Any]) -> str:
    s = note['stats']
    parts = [f"사람이 고른 그림 {s['labels']}장", f"AI 짐작과 같음 {s['agree']}장"]
    if s['top_changes']:
        ai, label, n = s['top_changes'][0]
        parts.append(f'자주 고친 것 {ai}→{label} {n}장')
    if note['questions']:
        parts.append(f"물어볼 것 {len(note['questions'])}개")
    return ' · '.join(parts)


def create_weekly_note(db, now: datetime) -> dict[str, Any] | None:
    """이번 주 노트가 없으면 만들고 도면팀에 알린다(커밋은 부르는 쪽). 이미 있으면 None."""
    # 잠그고 읽어야 겹쳐 돈 작업이 같은 주 노트를 두 번 만들고 알리지 않는다.
    book = _book_for_writing(db)
    if any(n.get('id') == week_id(now) for n in book['notes']):
        return None
    note = build_note(db, now, book)
    book['notes'].append(note)
    book['asked'].extend(f"{min(q['a']['mem'], q['b']['mem'])}-{max(q['a']['mem'], q['b']['mem'])}" for q in note['questions'])
    _store(db, book)
    agent = ensure_agent_user(db)
    notif = add_note_notice(db, NOTIFICATION_TYPE, f"AI 도면팀원 노트 · {note['title']}", summary_line(note),
                            (agent.id, AGENT_NAME))
    fan_out_new_notification(db, notif, actor_user_id=agent.id)
    return note


def answer(db, note_id: str, qid: str, choice: str, user) -> dict[str, Any]:
    """질문에 답한다(커밋은 부르는 쪽). 이미 답한 질문은 새 답으로 바꾸고 기억 이름표도 다시 맞춘다."""
    if choice not in CHOICES:
        raise NoteError('고를 수 있는 답은 a · b · both 입니다.')
    book = _book_for_writing(db)
    note = next((n for n in book['notes'] if n.get('id') == note_id), None)
    question = next((q for q in (note or {}).get('questions') or [] if q.get('id') == qid), None)
    if question is None:
        raise NoteError('노트나 질문을 찾지 못했습니다.', 404)
    rows = memory.rows_by_id(db, [question['a']['mem'], question['b']['mem']])

    def sides(pick: str) -> tuple[dict[str, Any], dict[str, Any]]:
        return (question['a'], question['b']) if pick == 'a' else (question['b'], question['a'])

    prev = (question.get('answer') or {}).get('choice')
    if prev in ('a', 'b'):   # 답을 바꾸면 앞 답이 바꾼 이름표를 먼저 되돌린다(그 뒤 사람이 또 고친 것은 두고)
        right, wrong = sides(prev)
        row = rows.get(wrong['mem'])
        if row is not None and row.label == right['label']:
            row.label = wrong['label']
    if choice in ('a', 'b'):
        right, wrong = sides(choice)
        row = rows.get(wrong['mem'])
        if row is not None:
            row.label = right['label']
            row.src = 'user'
            row.updated_by = getattr(user, 'id', None)
    question['answer'] = {'choice': choice, 'by': getattr(user, 'id', None), 'name': getattr(user, 'name', None),
                          'at': now_utc_naive().isoformat(timespec='seconds')}
    _store(db, book)
    return copy.deepcopy(note)
