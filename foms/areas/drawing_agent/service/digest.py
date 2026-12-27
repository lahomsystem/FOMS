"""AI 도면팀원이 읽어 갈 요약의 규칙.

로그인하지 않은 바깥 프로그램이 읽는 자료라 손님 정보를 담지 않는다. 이름 · 전화 · 주소 · 메모 글 · 그림 파일 이름을
빼고, 그림은 지문으로, 사람은 알아볼 수 없는 번호로, 주문은 번호로만 낸다. 칸을 더할 때도 이것을 지킨다.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from datetime import datetime
from typing import Any

from foms.areas.drawing_agent.queries import memory
from foms.areas.drawing_agent.service.notes import load_book, questions_of
from foms.areas.drawing_wizard.service.part_memory import real_orders
from foms.core.settings import env_text
from models import DrawingPartMemory

TOKEN_ENV = 'FOMS_DRAWING_AGENT_TOKEN_SHA256'
DIGEST_VERSION = 1
KINDS = ('summary', 'memory', 'sheets', 'notes')
MAX_LIMIT = {'memory': 500, 'sheets': 50}
_SHA256_HEX = re.compile(r'[0-9a-f]{64}')
_BOM_HEAD = re.compile(r'^\[\s*([^\]]{1,12}?)\s*\]\s*(.*)$')
_BOM_ROW = re.compile(r'^(\d{2,4})\s*(?:[*xX×＊]\s*(\d{2,4})\s*)?[=:＝]\s*(\d{1,3})\s*(?:EA)?$', re.IGNORECASE)
_BOM_EA = re.compile(r'^ㄴ?\s*피닉스바\s*(\d{1,3})\s*EA$', re.IGNORECASE)
_BOM_ALIAS = {'SR': 'SR', '스라': 'SR', 'EP': 'EP', 'DOOR': 'DOOR', '도어': 'DOOR', '옷봉': '옷봉', '마이다': '마이다'}
_IMAGE_FIELDS = ('x', 'y', 'w', 'h', 'natural_w', 'natural_h', 'rotation')
_PART_FIELDS = ('label', 'src', 'ai', 'conf', 'head', 'arr')
_CALC_FIELDS = ('in', 'out', 'rules', 'mode')


def token_configured() -> bool:
    return bool(_SHA256_HEX.fullmatch(env_text(TOKEN_ENV).lower()))


def token_ok(authorization: str | None) -> bool:
    """``Authorization: Bearer <토큰>`` 이 환경 변수 지문과 맞는지(상수 시간 비교)."""
    expected = env_text(TOKEN_ENV).lower()
    if not _SHA256_HEX.fullmatch(expected) or not authorization:
        return False
    scheme, _, token = authorization.partition(' ')
    token = token.strip()
    if scheme != 'Bearer' or not (32 <= len(token) <= 256):
        return False
    got = hashlib.sha256(token.encode('utf-8')).hexdigest()
    return hmac.compare_digest(got, expected)


def family_of(text: str) -> str:
    """제품 이름 → 제품 종류 — 다시 가르치기 도구(tools/drawing_ai/retrain_data.py family_of)와 같은 규칙.

    요약에는 제품 이름 대신 이 네 갈래만 낸다(제품 칸 글에 무엇이 섞일지 모른다).
    """
    p = text or ''
    if re.search(r'냉장고', p):
        return '냉장고장'
    if re.search(r'부엌|주방|싱크|아일랜드|하부장|상부장|홈카페|홈바', p):
        return '주방'
    if re.search(r'붙박이|여닫이|슬라이딩|월플렉스|드레스', p):
        return '붙박이장'
    return '그 밖 장'


def _sheet_product_text(sheet: dict[str, Any], items: list[Any], order_product: str | None) -> str:
    words = []
    idx = sheet.get('product_index')
    if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(items):
        item = items[idx] if isinstance(items[idx], dict) else {}
        words.append(str(item.get('product_name') or item.get('name') or ''))
    words.append(str(sheet.get('name') or ''))
    words.append(str(order_product or ''))
    return ' '.join(w for w in words if w)


def key_hash(asset_key: str | None) -> str | None:
    if not asset_key:
        return None
    return hashlib.sha1(asset_key.encode('utf-8')).hexdigest()[:16]


def anon_id(user_id: int | None, secret: str) -> str | None:
    if user_id is None:
        return None
    mac = hmac.new(secret.encode('utf-8'), f'drawing-agent:{int(user_id)}'.encode('utf-8'), hashlib.sha256)
    return 'p' + mac.hexdigest()[:8]


def _iso(value: datetime | None) -> str | None:
    return value.isoformat(timespec='seconds') if value else None


def parse_since(raw: str | None) -> datetime | None:
    """``since`` 질의 값(ISO 날짜 · 시각, UTC naive 로 본다) — 못 읽으면 ValueError."""
    if not raw:
        return None
    value = datetime.fromisoformat(raw.strip().replace('Z', '+00:00'))
    return value.replace(tzinfo=None)


def _bom_section(word: str) -> str:
    """머리글 낱말이 가리키는 자재 갈래. 모르는 낱말은 '기타' 다."""
    word = re.sub(r'\s+', '', word)
    return _BOM_ALIAS.get(word.upper()) or _BOM_ALIAS.get(word) or '기타'


def _bom_item(sec: str, line: str) -> dict[str, Any] | None:
    """머리글 아래 한 줄에서 숫자만 꺼낸다. 숫자 줄이 아니면 None 이다."""
    row = _BOM_ROW.match(line)
    if row:
        item: dict[str, Any] = {'sec': sec, 'a': int(row.group(1)), 'q': int(row.group(3))}
        if row.group(2):
            item['b'] = int(row.group(2))
        return item
    ea = _BOM_EA.match(line)
    return {'sec': sec, 'ea': int(ea.group(1))} if ea else None


def _text_bom(text: str) -> list[dict[str, Any]]:
    """글자 상자 하나의 자재표 숫자 줄. 첫 머리글보다 위에 있는 줄은 버린다."""
    out: list[dict[str, Any]] = []
    sec = None
    for raw in text.splitlines():
        line = raw.strip()
        head = _BOM_HEAD.match(line)
        if head:
            sec = _bom_section(head.group(1))
            line = head.group(2).strip()
        item = _bom_item(sec, line) if sec is not None else None
        if item is not None:
            out.append(item)
    return out


def bom_lines(texts: list[Any]) -> list[dict[str, Any]]:
    """시트 글자 상자들 → 자재표 숫자 줄 [{sec, a, b, q} | {sec, ea}] — 머리글 아래 숫자 줄만, 나머지 글은 버린다."""
    return [item for text in texts if isinstance(text, str) for item in _text_bom(text)]


def _image(obj: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = {'key': key_hash(obj.get('key'))}
    for name in _IMAGE_FIELDS:
        value = obj.get(name)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            item[name] = value
    if obj.get('locked') is True:
        item['locked'] = True
    part = obj.get('part')
    if isinstance(part, dict):
        item['part'] = {name: part[name] for name in _PART_FIELDS if name in part}
    return item


def sheet_digest(order_id: int, index: int, sheet: dict[str, Any], family: str = '그 밖 장') -> dict[str, Any]:
    """시트 하나 → 고객 정보 없는 학습 자료(머리칸 · 시트 이름 · 메모 글 없음, 제품은 네 갈래 종류만)."""
    objects = sheet.get('objects') if isinstance(sheet.get('objects'), list) else []
    images = [_image(o) for o in objects if isinstance(o, dict) and o.get('type') == 'image']
    texts = [o.get('text') for o in objects if isinstance(o, dict) and o.get('type') == 'text']
    item: dict[str, Any] = {'order': order_id, 'sheet': index, 'family': family, 'images': images, 'bom': bom_lines(texts)}
    if isinstance(sheet.get('product_index'), int):
        item['product_index'] = sheet['product_index']
    calc = sheet.get('calc')
    if isinstance(calc, dict):
        item['calc'] = {name: calc[name] for name in _CALC_FIELDS if name in calc and name != 'out'}
        if isinstance(calc.get('out'), str):   # 계산 글자도 숫자 줄로만(글자 칸이라 무엇이든 들어갈 수 있다)
            item['calc']['out'] = bom_lines([calc['out']])
    review = sheet.get('review')
    if isinstance(review, dict):
        item['review'] = {name: list(review[name]) for name in ('off', 'seen') if isinstance(review.get(name), list)}
    return item


def memory_row(row: DrawingPartMemory, secret: str) -> dict[str, Any]:
    return {
        'id': row.id, 'order': row.order_id, 'key': key_hash(row.asset_key),
        'feat': base64.b64encode(row.feat).decode('ascii') if row.feat else None, 'fv': row.feat_v,
        'ai': row.ai, 'conf': row.conf, 'head': row.head, 'label': row.label, 'src': row.src, 'active': bool(row.active),
        'by': anon_id(row.updated_by or row.created_by, secret), 'at': _iso(row.updated_at),
    }


def memory_page(db, *, since: datetime | None, after: int, limit: int, secret: str) -> dict[str, Any]:
    rows = memory.rows_after(db, real_orders, since=since, after=after, limit=limit + 1)
    more = len(rows) > limit
    rows = rows[:limit]
    return {'items': [memory_row(r, secret) for r in rows], 'next': rows[-1].id if more and rows else None}


def _order_sheets(order_id: int, sd: Any, product: str | None) -> list[dict[str, Any]]:
    """주문 하나의 시트들을 학습 자료로 바꾼다. 모양이 깨진 시트는 빼되 시트 번호는 당기지 않는다."""
    wizard = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    sheets = wizard.get('sheets') if isinstance(wizard, dict) else None
    goods = sd.get('items') if isinstance(sd, dict) and isinstance(sd.get('items'), list) else []
    return [
        sheet_digest(order_id, index, sheet, family_of(_sheet_product_text(sheet, goods, product)))
        for index, sheet in enumerate(sheets if isinstance(sheets, list) else [])
        if isinstance(sheet, dict)
    ]


def sheets_page(db, *, since: datetime | None, after: int, limit: int) -> dict[str, Any]:
    """그림 기억이 있는 주문(= 마법사에서 그림을 다룬 주문)의 시트들. 주문 번호 순, ``after`` 다음부터."""
    order_ids = memory.orders_after(db, real_orders, since=since, after=after, limit=limit + 1)
    more = len(order_ids) > limit
    order_ids = order_ids[:limit]
    items: list[dict[str, Any]] = []
    if order_ids:
        for oid, sd, product in memory.orders_with_product(db, order_ids):
            items.extend(_order_sheets(int(oid), sd, product))
    return {'items': items, 'next': order_ids[-1] if more and order_ids else None}


def summary(db) -> dict[str, Any]:
    """한눈 수치 — 기억 줄 수 · 사람 이름표 수 · AI 와 다르게 고른 수 · 종류별 사람 이름표."""
    rows = memory.label_rows(db, real_orders)
    user_rows = [r for r in rows if r.src == 'user' and r.active]
    by_label: dict[str, int] = {}
    for r in user_rows:
        by_label[r.label] = by_label.get(r.label, 0) + 1
    versions: dict[str, int] = {}
    for r in rows:
        versions[r.feat_v or '-'] = versions.get(r.feat_v or '-', 0) + 1
    return {
        'memory': {
            'total': len(rows), 'user': len(user_rows), 'ai': sum(1 for r in rows if r.src == 'ai'),
            'user_changed_ai': sum(1 for r in user_rows if r.ai and r.ai != r.label),
            'user_by_label': dict(sorted(by_label.items())), 'feat_versions': dict(sorted(versions.items())),
        },
    }


def _note_side(side: dict[str, Any]) -> dict[str, Any]:
    return {'mem': side.get('mem'), 'order': side.get('order'), 'key': key_hash(side.get('key')), 'label': side.get('label')}


def notes_digest(db, secret: str) -> dict[str, Any]:
    """주간 노트 · 도면팀 답 — 그림 key 는 지문, 답한 사람은 익명 번호(이름은 빼고)."""
    items = []
    for note in load_book(db)['notes']:
        questions = []
        for q, ans in questions_of(note):
            questions.append({
                'id': q.get('id'), 'sim': q.get('sim'), 'a': _note_side(q.get('a') or {}), 'b': _note_side(q.get('b') or {}),
                'answer': {'choice': ans.get('choice'), 'by': anon_id(ans.get('by'), secret), 'at': ans.get('at')} if ans else None,
            })
        items.append({key: note.get(key) for key in ('id', 'title', 'created_at', 'window', 'stats', 'review', 'changes')}
                     | {'questions': questions})
    return {'items': items}
