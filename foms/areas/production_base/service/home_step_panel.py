"""공정 탭에서 고른 주문 하나의 옆 판을 만들고, 누를 수 없는 [<공정> 끝] 자리에 까닭을 단다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.factory_scope import order_elsewhere
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_reply import localize_block
from foms.areas.production_base.service.part_card_state import (
    BLOCK_REVISE,
    _hold_reason,
)
from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    PART_USES_CARDS,
    REVISING_MESSAGE,
    STEP_PER_SHEET,
    step_cell_gate,
)
from foms.areas.production_base.service.part_progress import part_progress
from foms.areas.production_base.service.production_dashboard_display import (
    _production_first_item,
)
from foms.areas.production_base.service.production_home_read_model import (
    PRODUCTION_HOME_STEP_DEFS,
)
from foms.areas.production_base.service.production_sheet_view import (
    _PROD_SHEET_IMG_EXT,
    _format_at_kst,
)
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.list_thumb import mid_thumb_url
from foms.services.orders.drawing_fix import (
    blocked_left_numbers,
    fixing_label,
    per_drawing_numbers,
)

#: 검수 탭의 '다음 공정'. 검수 다음은 작업 시트의 [제작 완료]다.
STEP_PANEL_LAST_NEXT = '제작 완료'

#: 재단 탭의 '앞 공정'. 누가 시작했는지는 저장하지 않아 시각만 쓴다.
STEP_PANEL_RUN_START = '제작 시작'
_LABELS = dict(PRODUCTION_HOME_STEP_DEFS)
_KEYS = [key for key, _ in PRODUCTION_HOME_STEP_DEFS]


def _raw_steps(sd: dict[str, Any]) -> dict[str, dict[str, Any]]:
    prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    raw = prod.get('steps') if isinstance(prod.get('steps'), list) else []
    return {str(s.get('key')): s for s in raw if isinstance(s, dict) and s.get('key')}


def _run_start_text(value: Any) -> str:
    """작업 회차를 시작한 때(UTC naive datetime 또는 iso 글)를 한국 시각 'M/D HH:MM' 으로. 없으면 빈 글."""
    if isinstance(value, datetime.datetime):
        aware = value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)
        value = aware.isoformat()
    return _format_at_kst(value)


def _prev_line(sd: dict[str, Any], key: str, run_started_at: Any, lang: str = KO) -> str:
    """앞 공정을 언제 누가 끝냈는지 한 줄로. 재단 탭은 제작을 시작한 때를 쓴다. 빈 칸은 빼고, 이름과 시각은 번역하지 않는다."""
    idx = _KEYS.index(key)
    if idx == 0:
        parts = [t('제작 시작함', lang) if lang == EN else STEP_PANEL_RUN_START, _run_start_text(run_started_at)]
    else:
        prev_key = _KEYS[idx - 1]
        src = _raw_steps(sd).get(prev_key) or {}
        head = t('{part} 완료', lang, part=t(_LABELS[prev_key], lang)) if lang == EN else f"{_LABELS[prev_key]} 완료"
        parts = [head, str(src.get('by_name') or '').strip(), _format_at_kst(src.get('at'))]
    return ' · '.join(p for p in parts if p)


def _color_line(row: dict[str, Any], lang: str = KO) -> str:
    """색과 첫 품목 손잡이를 이은 줄('그레이 · 손잡이 없음'). 둘 다 없으면 빈 글."""
    first, _ = _production_first_item(row.get('structured_data') or {}, drawn_only=True)
    raw = (first or {}).get('handle')
    handle = raw.strip() if isinstance(raw, str) else ''
    parts = [str(row.get('v3_material') or '').strip(), t('손잡이 {handle}', lang, handle=handle) if handle else '']
    return ' · '.join(p for p in parts if p)


def _picture(sd: dict[str, Any], lang: str = KO) -> dict[str, Any]:
    """그림 칸 — 첫 그림은 640 중간 그림으로 보이고(못 만들면 원본), 누르면 볼 원본을 모두 싣는다.

    그림인지 파일인지는 작업 시트처럼 파일 이름 확장자로 가른다. 그림이 없으면 첫 파일을 새 탭으로 열고, 도면이 없으면 '도면 없음'.
    """
    files = resolve_final_drawing_files(sd)
    images = [f for f in files if f.get('view_url') and (f.get('filename') or '').lower().endswith(_PROD_SHEET_IMG_EXT)]
    count = len(files)
    label = t('도면 {n}장', lang, n=count) if count else t('도면 없음', lang)
    if images:
        first = images[0]
        return {
            'kind': 'image', 'label': label, 'alt': first.get('filename') or '도면',
            'src': mid_thumb_url(first.get('key')) or first['view_url'],
            # 내려받기 주소는 화면이 보기 주소에서 스스로 만들므로 싣지 않는다
            'files': [{'view_url': f['view_url'], 'filename': f.get('filename') or '도면'} for f in images],
        }
    viewable = [f for f in files if f.get('view_url')]
    if viewable:
        return {'kind': 'file', 'label': t('{label} · 파일', lang, label=label), 'href': viewable[0]['view_url'], 'files': []}
    return {'kind': 'none', 'label': t('도면 없음', lang), 'files': []}


def _latest_defect(sd: dict[str, Any]) -> dict[str, str] | None:
    """가장 최근 불량 한 줄 — 사유와 '이름 M/D HH:MM'. 작업 시트와 같은 글이다."""
    prod = sd.get('production') if isinstance(sd.get('production'), dict) else {}
    defects = prod.get('defects') if isinstance(prod.get('defects'), list) else []
    latest = defects[-1] if defects and isinstance(defects[-1], dict) else None
    if not latest:
        return None
    meta = ' '.join(p for p in (str(latest.get('by_name') or '').strip(), _format_at_kst(latest.get('at'))) if p)
    return {'reason': str(latest.get('reason') or ''), 'meta': meta}


def production_home_step_panel(row: dict[str, Any], key: str, next_row: dict[str, Any] | None,
                               lang: str = KO) -> dict[str, Any]:
    """주문 하나의 옆 판 자료. ``key`` 는 이 줄이 선 공정, ``next_row`` 는 같은 공정에서 다음에 할 줄이다.

    ``next_row`` 가 None 이면 '끝내면 다음은'을 그리지 않는다.
    """
    sd = row.get('structured_data') or {}
    idx = _KEYS.index(key)
    label = _LABELS[key]
    product = row.get('v3_product_label') or t('품목 없음', lang)
    spec = row.get('v3_spec_display') or ''
    return {
        'id': row['id'],
        'name': row.get('customer_name') or '-',
        'sub': f"{product} · {spec}" if spec else product,
        'day_label': row.get('day_label') or '',
        'day_sub': row.get('day_sub') or '',
        'day_is_today': bool(row.get('day_is_today')),
        'ship_mark': row.get('ship_mark'),  # 상차 · 희망일 표. 시공일 옆에 붙는다
        'pic': _picture(sd, lang),
        'color': _color_line(row, lang),
        'prev': _prev_line(sd, key, row.get('run_started_at'), lang),
        'next_step': _LABELS[_KEYS[idx + 1]] if idx + 1 < len(_KEYS) else STEP_PANEL_LAST_NEXT,
        'key': key,
        'label': label,
        'hold_active': bool(row.get('hold_active')),
        'hold_reason': _hold_reason(sd),
        'revise_block': row.get('revise_block'),  # 도면 고치는 중이면 [끝] 대신 까닭
        'step_block': row.get('step_block'),  # 남의 공장 주문이거나 도면 카드로 끝내는 공정이면 [끝] 대신 까닭
        'confirm': row.get('step_confirm'),  # 늘 None 이다. 템플릿의 ``p.confirm`` 을 치우면 이 칸도 뺀다
        'latest_defect': _latest_defect(sd),
        'next_id': next_row['id'] if next_row else None,
        'next_name': (next_row.get('customer_name') or '-') if next_row else '',
    }


def parse_step_order(raw: Any) -> int | None:
    """주소의 ``order=`` 를 숫자로 읽는다. 숫자가 아니면 None."""
    text = str(raw or '').strip()
    return int(text) if text.isdigit() and len(text) <= 12 else None


def _blocked(row: dict[str, Any]) -> bool:
    """[끝]을 누를 수 없는 줄인지 — 보류, 도면 고치는 중, 남의 공장, 도면 카드로 끝내는 공정. 처음 고를 줄과 '끝내면 다음은'에서 건너뛴다."""
    return bool(row.get('hold_active') or row.get('revise_block') or row.get('step_block'))


def _panel_at(q: dict[str, Any], index: int, lang: str = KO) -> dict[str, Any]:
    """``index`` 번째 줄의 옆 판. '끝내면 다음은'은 그 뒤에서 막히지 않은 첫 줄이다."""
    rows = q.get('rows') or []
    next_row = next((r for r in rows[index + 1:] if not _blocked(r)), None)
    return production_home_step_panel(rows[index], q['key'], next_row, lang)


def attach_step_panels(queues: dict[str, Any], order_id: int | None) -> str | None:
    """공정마다 고른 줄(``selected_id``)과 그 줄의 옆 판을 붙이고, ``order_id`` 가 있는 공정 이름을 돌려준다.

    ``order_id`` 가 없는 공정은 막히지 않은 첫 줄을 고르고, 모두 막혔으면 첫 줄을 고른다. 나머지 줄의 판은 누를 때
    :func:`step_panel_for` 로 따로 받아 화면을 가볍게 둔다.
    """
    pinned = None
    for q in queues.get('queues') or []:
        rows = q.get('rows') or []
        ids = [r['id'] for r in rows]
        if order_id is not None and order_id in ids:
            q['selected_id'] = order_id
            pinned = q['key']
        else:
            free = next((r['id'] for r in rows if not _blocked(r)), None)
            q['selected_id'] = free if free is not None else (ids[0] if ids else None)
        q['panels'] = [_panel_at(q, ids.index(q['selected_id']), queues.get('lang') or KO)] if q['selected_id'] is not None else []
    return pinned


def step_panel_for(queues: dict[str, Any], key: str, order_id: int | None) -> dict[str, Any] | None:
    """누른 줄의 옆 판만 만든다. 그사이 주문이 다른 공정으로 옮겨 갔거나 없는 번호면 None(404)."""
    if order_id is None:
        return None
    for q in queues.get('queues') or []:
        if q.get('key') != key:
            continue
        ids = [r['id'] for r in q.get('rows') or []]
        return _panel_at(q, ids.index(order_id), queues.get('lang') or KO) if order_id in ids else None
    return None


def step_confirm_ids(queues: dict[str, Any], *, fix_only: bool = False) -> list[int]:
    """[<공정> 끝]을 막을지 알려고 도면 표시를 읽어야 하는 주문 번호들.

    보류나 도면 고치는 중이 아닌 생산 단계 줄 전부다. 도면이 없는 주문도 '도면 없음' 카드를 누가 작업 중일 수 있어 넣는다.
    ``fix_only`` 는 [끝]이 안 보이는 사람용으로, 일부 도면만 고치는 중인 줄만 고른다.
    """
    rows = [r for q in queues.get('queues') or [] for r in q.get('rows') or [] if not _blocked(r)]
    if fix_only:
        return [r['id'] for r in rows if per_drawing_numbers(r.get('structured_data') or {})]
    return [r['id'] for r in rows]


def attach_step_blocks(queues: dict[str, Any], user: Any) -> None:
    """도면이 모두 남의 공장인 줄의 [끝] 자리에 "2공장 작업"을 달고 그 줄을 목록 끝으로 보낸다. 판정은 공정 API 의 403 과 같다.

    보류나 도면 고치는 중인 줄은 그 까닭이 먼저다. [끝]이 보이는 사람에게만 부른다.
    """
    for q in queues.get('queues') or []:
        for row in q.get('rows') or []:
            if not _blocked(row):
                row['step_block'] = localize_block(order_elsewhere(user, row.get('structured_data') or {}), queues.get('lang') or KO)
        q['rows'].sort(key=lambda r: (r.get('step_block') or {}).get('kind') == 'elsewhere')


def _cards_block(sd: dict[str, Any], marks: list[Any], key: str) -> dict[str, str] | None:
    """도면 카드로 끝내야 하는 공정이면 [끝] 자리에 넣을 "재단 3/5 · 2장 미완료"와 까닭. 아니면 None.

    공정 API 가 409 로 거절하는 줄과 같도록 같은 함수(:func:`step_cell_gate`)로 판정한다.
    """
    gate = step_cell_gate(sd, marks, key, True)
    if gate is None or gate.code not in (PART_USES_CARDS, STEP_PER_SHEET):
        return None
    left, total = gate.extra['left'], gate.extra['total']
    return {'kind': 'cards', 'text': f"{_LABELS[key]} {total - left}/{total} · {left}장 미완료", 'why': gate.message,
            'code': gate.code}


def _fix_wait_block(sd: dict[str, Any], marks: list[Any], key: str) -> dict[str, str] | None:
    """그 공정에 남은 도면이 모두 고치는 중이면 [끝] 자리에 넣을 "도면 2 고치는 중". 아니면 None."""
    numbers = blocked_left_numbers(sd, part_progress(sd, marks, key)['left_keys'])
    if not numbers:
        return None
    return {'kind': BLOCK_REVISE, 'text': fixing_label(numbers), 'why': REVISING_MESSAGE, 'code': DRAWING_REVISING}


def attach_step_confirm(queues: dict[str, Any], marks: dict[int, list[Any]], *, confirm: bool = True) -> None:
    """줄마다 [<공정> 끝]을 누를 수 없으면 까닭을 단다(``queues`` 의 행을 제자리에서 고친다).

    남은 도면이 모두 고치는 중이면 ``revise_block`` 을 단다. 끝난 도면은 다음 공정으로 가므로 그 주문은 다음 공정의 '곧 올 것'에
    남는다. ``confirm`` 은 [끝]이 보이는 사람인지로, 그때만 도면 카드로 끝내야 하는 공정에 ``step_block`` 을 단다.
    ``marks`` 는 :func:`step_confirm_ids` 주문들의 표시 줄이다.
    """
    lang = queues.get('lang') or KO
    for q in queues.get('queues') or []:
        for row in q.get('rows') or []:
            if row['id'] not in marks:
                continue
            sd = row.get('structured_data') or {}
            wait = _fix_wait_block(sd, marks[row['id']], q['key'])
            if wait is not None:
                row['revise_block'] = localize_block(wait, lang)  # 영어 계정에는 문장째 바꿔 준다
                continue
            cards = _cards_block(sd, marks[row['id']], q['key']) if confirm else None
            if cards is not None:  # 도면 카드로 끝내는 공정은 눌러도 거절되므로 [끝] 대신 남은 도면 수를 보인다
                row['step_block'] = localize_block(cards, lang)
