"""도면 마법사가 보낸 저장 값을 검사한다. 틀린 곳이 여럿이면 가장 먼저 걸린 것 하나를 알린다."""

import json
import logging
import re

from foms.services.install_checklist.publish import rows_error, without_rows
from foms.areas.drawing_wizard.service.validate_calc import validate_calc, validate_review
from foms.areas.drawing_wizard.service.validate_numbers import is_number, is_number_in_range

logger = logging.getLogger(__name__)

_MAX_STATE_BYTES = 64 * 1024
_MAX_SHEETS = 10
_MAX_OBJECTS_PER_SHEET = 200
MAX_SHEET_NAME_LEN = 50
_MAX_FORM_VALUE_LEN = 500
_MAX_TEXT_LEN = 2000
_MAX_TEXT_RUNS = 60
_ALLOWED_TEXT_SIZES = (14, 17, 20, 24, 28, 32, 36, 40)
_ALLOWED_ALIGNS = ('left', 'center')
_ALLOWED_OBJECT_TYPES = ('text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen')
_ALLOWED_STROKE_WIDTHS = (1, 2, 3)

# 펜으로 그은 획 하나는 200점(x · y 를 따로 세어 숫자 400개)까지. 저장 크기 64KB 와 객체 200개를 넘지 않도록
# 화면이 점을 솎아 내고, 200점이 차면 획을 나눠서 보낸다.
_PEN_MAX_POINTS = 400
# 펜 선 굵기(px) — 펜 굵기 2 · 4 · 7 과 도형을 고칠 때 쓰는 1~3 이 모두 들어가는 범위.
_PEN_MIN_WIDTH, _PEN_MAX_WIDTH = 1, 20
_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')

# 그림 종류 이름표(``part``, 없어도 된다) — 브라우저 AI 자동 분류 결과와 사람 수정 기록.
PART_LABELS = (
    '정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판',
    '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류',   # 탑뷰 · 사이드뷰 (숫자키 없음)
)
_PART_SOURCES = ('ai', 'user')

# arr = 자동 배치가 놓은 자리 [x, y, w, h] — 지금 자리와 견줘 사람이 옮긴 거리를 잰다(기록).
_PART_FIELDS = frozenset({'label', 'src', 'ai', 'conf', 'head', 'arr'})
PART_HEAD_RE = re.compile(r'^[A-Za-z0-9._-]{1,16}$')
_PART_ARR_XY = (-2000, 5000)
_PART_ARR_WH = (1, 5000)

# 제품별 도면 시트가 가리키는 제품 번호(제품 목록에서 몇째인지)
_MAX_PRODUCT_INDEX = 199
_LAYOUT_X_MIN, _LAYOUT_X_MAX = 41, 1439       # 외곽 40/1440 안쪽
_LAYOUT_Y_MIN, _LAYOUT_Y_MAX = 900, 999       # 외곽 899/1000 안쪽
_LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX = 100, 980   # 표 윗줄(top)을 옮길 수 있는 범위(윗줄 값은 없어도 된다)
_MAX_LAYOUT_COLS = 12
_MAX_LAYOUT_ROWS = 6
_CELL_FONT_MIN, _CELL_FONT_MAX = 10, 28


def _validate_text_runs(obj: dict) -> str | None:
    """글자마다 다른 모양을 적은 ``runs`` 검사. 없으면 모양이 하나뿐인 예전 텍스트라 통과한다.

    조각마다 ``{t: 글자, c: '#rrggbb', b: 굵게}`` 이고 60개까지, 글자 수를 모두 더해 _MAX_TEXT_LEN 까지다.
    조각의 글자를 차례대로 이으면 본문 ``text`` 와 똑같아야 한다.
    """
    if 'runs' not in obj:
        return None
    runs = obj.get('runs')
    if not isinstance(runs, list) or len(runs) > _MAX_TEXT_RUNS:
        return f'텍스트 스타일 런은 최대 {_MAX_TEXT_RUNS}개까지 허용됩니다.'
    total_len = 0
    joined = []
    for run in runs:
        if not isinstance(run, dict):
            return '텍스트 스타일 런 형식이 올바르지 않습니다.'
        run_text = run.get('t')
        if not isinstance(run_text, str):
            return '텍스트 스타일 런 내용이 올바르지 않습니다.'
        total_len += len(run_text)
        if total_len > _MAX_TEXT_LEN:
            return f'텍스트 내용이 올바르지 않습니다(최대 {_MAX_TEXT_LEN}자).'
        run_color = run.get('c')
        if not isinstance(run_color, str) or not _COLOR_RE.match(run_color):
            return '텍스트 스타일 런 색상 값이 올바르지 않습니다.'
        if not isinstance(run.get('b'), bool):
            return '텍스트 스타일 런 굵기 값이 올바르지 않습니다.'
        joined.append(run_text)
    if ''.join(joined) != obj.get('text'):
        return '텍스트 스타일 런과 본문이 일치하지 않습니다.'
    return None


def _validate_text_object(obj: dict) -> str | None:
    """텍스트 객체 검사. 맞으면 None, 틀리면 알릴 글.

    ``text``(본문)·``size``·``color``·``bold``·``align`` 은 꼭 있어야 한다. ``runs`` 가 있으면 글자마다의
    모양도 본다. ``autoWidth`` 는 글자에 맞춰 폭을 늘릴지(아니면 정한 폭에서 줄을 바꿀지)를 적은 값이라,
    있으면 참/거짓이어야 한다. 폭 ``w`` 는 어느 쪽이든 늘 숫자다.
    """
    text = obj.get('text')
    if not isinstance(text, str) or len(text) > _MAX_TEXT_LEN:
        return f'텍스트 내용이 올바르지 않습니다(최대 {_MAX_TEXT_LEN}자).'
    if obj.get('size') not in _ALLOWED_TEXT_SIZES:
        return '텍스트 크기 값이 올바르지 않습니다.'
    color = obj.get('color')
    if not isinstance(color, str) or not _COLOR_RE.match(color):
        return '텍스트 색상 값이 올바르지 않습니다.'
    if not isinstance(obj.get('bold'), bool):
        return '텍스트 굵기 값이 올바르지 않습니다.'
    if obj.get('align') not in _ALLOWED_ALIGNS:
        return '텍스트 정렬 값이 올바르지 않습니다.'
    if 'autoWidth' in obj and not isinstance(obj['autoWidth'], bool):
        return '텍스트 자동 폭 값이 올바르지 않습니다.'
    return _validate_text_runs(obj)


def _validate_image_object(obj: dict, order_id: int) -> str | None:
    """이미지 객체 검사. 이 주문의 마법사 폴더에 올린 그림만 되고, 그림을 글자로 바꿔 넣은 것은 막는다."""
    if not is_number_in_range(obj.get('h'), 1, 3000):
        return '이미지 높이가 범위를 벗어났습니다.'
    key = obj.get('key')
    if not isinstance(key, str) or not key:
        return '이미지 참조 키가 올바르지 않습니다.'
    if key.startswith('data:'):
        return '이미지는 base64 인라인이 아닌 업로드 참조여야 합니다.'
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return '이미지 참조 키 경로가 올바르지 않습니다.'
    for dim_key in ('natural_w', 'natural_h'):
        if dim_key in obj and not is_number(obj.get(dim_key)):
            return '이미지 원본 치수 값이 올바르지 않습니다.'
    if 'part' in obj:
        return _validate_part(obj['part'])
    return None


def _validate_part(part) -> str | None:
    """그림 종류 이름표 ``part`` 검사 — 정해진 이름·붙인 쪽(ai/user)·확신 0~1·판 번호·자동 배치 자리."""
    if not isinstance(part, dict) or not set(part) <= _PART_FIELDS:
        return '그림 종류 형식이 올바르지 않습니다.'
    if part.get('label') not in PART_LABELS:
        return '그림 종류 값이 올바르지 않습니다.'
    if part.get('src') not in _PART_SOURCES:
        return '그림 종류 출처 값이 올바르지 않습니다.'
    if 'ai' in part and part['ai'] not in PART_LABELS:
        return '그림 종류 AI 짐작 값이 올바르지 않습니다.'
    if 'conf' in part and not is_number_in_range(part['conf'], 0, 1):
        return '그림 종류 확신 값이 올바르지 않습니다.'
    if 'head' in part and not (isinstance(part['head'], str) and PART_HEAD_RE.match(part['head'])):
        return '그림 종류 판 번호가 올바르지 않습니다.'
    if 'arr' in part and not _is_part_arr(part['arr']):
        return '그림 종류 자동 배치 자리 값이 올바르지 않습니다.'
    return None


def _is_part_arr(arr) -> bool:
    """``part.arr`` = [x, y, w, h] 숫자 4개 — x·y −2000~5000, w·h 1~5000."""
    if not isinstance(arr, list) or len(arr) != 4:
        return False
    x, y, w, h = arr
    return (
        is_number_in_range(x, *_PART_ARR_XY)
        and is_number_in_range(y, *_PART_ARR_XY)
        and is_number_in_range(w, *_PART_ARR_WH)
        and is_number_in_range(h, *_PART_ARR_WH)
    )


def _validate_rotation(obj: dict) -> str | None:
    """모든 객체의 ``rotation`` 검사. 있으면 -360~360 숫자여야 하고, 없으면 통과한다."""
    if 'rotation' in obj and not is_number_in_range(obj.get('rotation'), -360, 360):
        return '객체 회전 값이 올바르지 않습니다.'
    return None


def _validate_stroke(obj: dict) -> str | None:
    """도형의 선 색(``#rrggbb``)과 선 굵기(1 · 2 · 3) 검사."""
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '도형 선 색상 값이 올바르지 않습니다.'
    stroke_width = obj.get('strokeWidth')
    if isinstance(stroke_width, bool) or stroke_width not in _ALLOWED_STROKE_WIDTHS:
        return '도형 선 굵기 값이 올바르지 않습니다.'
    return None


def _validate_shape_object(obj: dict) -> str | None:
    """네모 · 타원의 높이와 선 검사. x · y · w 는 부르기 전에 이미 봤다."""
    if not is_number_in_range(obj.get('h'), 1, 3000):
        return '도형 높이가 범위를 벗어났습니다.'
    return _validate_stroke(obj)


def _validate_line_object(obj: dict) -> str | None:
    """화살표 · 직선 검사. ``points`` 는 숫자 4개(저마다 -2000~4000)이고 선 색과 굵기도 본다.

    x · y · w 는 없어도 되고, 있으면 숫자인지만 본다.
    """
    points = obj.get('points')
    if not isinstance(points, list) or len(points) != 4:
        return '도형 점 좌표(points)는 숫자 4개여야 합니다.'
    for coord in points:
        if not is_number_in_range(coord, -2000, 4000):
            return '도형 점 좌표가 범위를 벗어났습니다.'
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not is_number(obj.get(opt_key)):
            return '도형 좌표 값이 올바르지 않습니다.'
    return _validate_stroke(obj)


def _validate_pen_points(points) -> str | None:
    """펜 획의 점 검사. 짝수 개(4~``_PEN_MAX_POINTS``)이고 저마다 -2000~4000 이어야 한다."""
    if not isinstance(points, list):
        return '펜 획 좌표(points) 형식이 올바르지 않습니다.'
    count = len(points)
    if count < 4 or count % 2 != 0:
        return '펜 획 좌표(points)는 짝수 개(최소 4개)여야 합니다.'
    if count > _PEN_MAX_POINTS:
        return f'펜 획 좌표가 너무 많습니다(최대 {_PEN_MAX_POINTS}개).'
    for coord in points:
        if not is_number_in_range(coord, -2000, 4000):
            return '펜 획 좌표가 범위를 벗어났습니다.'
    return None


def _validate_pen_stroke(obj: dict) -> str | None:
    """펜 선의 색 · 굵기 · 불투명도 검사. ``opacity`` 는 형광펜만 쓰고, 없으면 비치지 않는 펜이다."""
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '펜 선 색상 값이 올바르지 않습니다.'
    if not is_number_in_range(obj.get('strokeWidth'), _PEN_MIN_WIDTH, _PEN_MAX_WIDTH):
        return '펜 선 굵기 값이 올바르지 않습니다.'
    if 'opacity' in obj:
        opacity = obj.get('opacity')
        if not is_number(opacity) or not (0 < opacity <= 1):
            return '펜 불투명도 값이 올바르지 않습니다.'
    return None


def _validate_pen_object(obj: dict) -> str | None:
    """펜으로 그은 획 검사. 점 · 선 차례로 보고, x · y · w 는 없어도 되지만 있으면 숫자여야 한다."""
    error = _validate_pen_points(obj.get('points')) or _validate_pen_stroke(obj)
    if error:
        return error
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not is_number(obj.get(opt_key)):
            return '펜 좌표 값이 올바르지 않습니다.'
    return None


def _validate_flags(obj: dict) -> str | None:
    """잠금(``locked``)과 뒤집기(``flipX`` · ``flipY``) 검사. 있으면 참/거짓이어야 한다."""
    for flag_key in ('locked', 'flipX', 'flipY'):
        if flag_key in obj and not isinstance(obj[flag_key], bool):
            return '객체 잠금/뒤집기 값이 올바르지 않습니다.'
    return None


def _validate_box(obj: dict) -> str | None:
    """텍스트 · 이미지 · 네모 · 타원이 놓인 자리와 너비 검사."""
    if not is_number_in_range(obj.get('x'), -2000, 4000):
        return '객체 x 좌표가 범위를 벗어났습니다.'
    if not is_number_in_range(obj.get('y'), -2000, 4000):
        return '객체 y 좌표가 범위를 벗어났습니다.'
    if not is_number_in_range(obj.get('w'), 1, 3000):
        return '객체 너비가 범위를 벗어났습니다.'
    return None


def _validate_object(obj, order_id: int) -> str | None:
    """객체 하나를 검사한다. 종류 · 회전 · 잠금을 먼저 보고 나머지는 종류마다의 검사에 맡긴다.

    화살표 · 직선 · 펜은 점(``points``)으로 자리를 정하므로 x · y · w 가 없어도 된다.
    """
    if not isinstance(obj, dict):
        return '객체 형식이 올바르지 않습니다.'
    obj_type = obj.get('type')
    if obj_type not in _ALLOWED_OBJECT_TYPES:
        return '지원하지 않는 객체 유형입니다.'
    error = _validate_rotation(obj) or _validate_flags(obj)
    if error:
        return error
    if obj_type in ('arrow', 'line'):
        return _validate_line_object(obj)
    if obj_type == 'pen':
        return _validate_pen_object(obj)
    return _validate_box(obj) or _validate_boxed_object(obj, order_id)


def _validate_boxed_object(obj: dict, order_id: int) -> str | None:
    """자리와 너비를 이미 본 객체를 종류에 맞게 마저 검사한다."""
    if obj['type'] == 'text':
        return _validate_text_object(obj)
    if obj['type'] == 'image':
        return _validate_image_object(obj, order_id)
    return _validate_shape_object(obj)


def _validate_layout(layout) -> str | None:
    """폼 ``layout``(표의 세로줄 · 가로줄 자리) 검사.

    ``cols`` · ``rows`` 는 숫자 목록이고 ``addr`` · ``top`` 은 없어도 되는 숫자다. 여기서는 숫자인지와
    범위만 보고, 줄이 차례대로인지와 너무 붙지 않았는지는 화면이 맞춘다. ``top`` 은 아래 표의 윗줄 자리이고,
    예전에 저장한 도면에는 없다.
    """
    if not isinstance(layout, dict):
        return '폼 layout 형식이 올바르지 않습니다.'
    cols = layout.get('cols')
    if not isinstance(cols, list) or len(cols) > _MAX_LAYOUT_COLS:
        return '폼 layout cols 형식이 올바르지 않습니다.'
    for col in cols:
        if not is_number_in_range(col, _LAYOUT_X_MIN, _LAYOUT_X_MAX):
            return '폼 layout cols 값이 범위를 벗어났습니다.'
    if 'addr' in layout and not is_number_in_range(layout.get('addr'), _LAYOUT_X_MIN, _LAYOUT_X_MAX):
        return '폼 layout addr 값이 범위를 벗어났습니다.'
    if 'top' in layout and not is_number_in_range(layout.get('top'), _LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX):
        return '폼 layout top 값이 범위를 벗어났습니다.'
    rows = layout.get('rows')
    if not isinstance(rows, list) or len(rows) > _MAX_LAYOUT_ROWS:
        return '폼 layout rows 형식이 올바르지 않습니다.'
    for row in rows:
        if not is_number_in_range(row, _LAYOUT_Y_MIN, _LAYOUT_Y_MAX):
            return '폼 layout rows 값이 범위를 벗어났습니다.'
    return None


def _validate_checks(checks) -> str | None:
    """폼의 체크 칸 검사. 칸마다 참/거짓이어야 한다."""
    if not isinstance(checks, dict):
        return '폼 checks 형식이 올바르지 않습니다.'
    for check_value in checks.values():
        if not isinstance(check_value, bool):
            return '폼 checks 값은 참/거짓이어야 합니다.'
    return None


def _validate_form_value(key: str, value) -> str | None:
    """폼 칸 하나 검사. 체크 칸 · 표 줄 자리 · 글자 크기만 따로 보고, 나머지는 500자까지의 글이다."""
    if key == 'checks':
        return _validate_checks(value)
    if key == 'layout':
        return _validate_layout(value)
    if key == 'cell_font':
        if not is_number_in_range(value, _CELL_FONT_MIN, _CELL_FONT_MAX):
            return '폼 글자 크기 값이 올바르지 않습니다.'
        return None
    if not isinstance(value, str):
        return '폼 값 형식이 올바르지 않습니다.'
    if len(value) > _MAX_FORM_VALUE_LEN:
        return f'폼 값은 {_MAX_FORM_VALUE_LEN}자를 넘을 수 없습니다.'
    return None


def _validate_form(form) -> str | None:
    """시트 폼을 보낸 칸 차례대로 검사한다."""
    if not isinstance(form, dict):
        return '시트 폼 형식이 올바르지 않습니다.'
    for key, value in form.items():
        error = _validate_form_value(key, value)
        if error:
            return error
    return None


def _is_whole_number(value) -> bool:
    """참/거짓이 아닌 정수이면 True."""
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_sheet_head(sheet: dict) -> str | None:
    """시트의 id · 이름과, 이어진 제품 번호 · 도면 탭 첨부 번호 검사.

    두 번호는 없거나 ``None`` 이어도 된다. 예전에 저장한 도면과 제품에 이어지지 않은 시트에는 없다.
    """
    if not isinstance(sheet.get('id'), str) or not isinstance(sheet.get('name'), str):
        return '시트 id/이름 형식이 올바르지 않습니다.'
    if len(sheet['name']) > MAX_SHEET_NAME_LEN:
        return f'시트 이름은 {MAX_SHEET_NAME_LEN}자를 넘을 수 없습니다.'
    product_index = sheet.get('product_index')
    if product_index is not None and not (
        _is_whole_number(product_index) and 0 <= product_index <= _MAX_PRODUCT_INDEX
    ):
        return '시트 제품 인덱스 값이 올바르지 않습니다.'
    attachment_id = sheet.get('attachment_id')
    if attachment_id is not None and not (_is_whole_number(attachment_id) and attachment_id >= 0):
        return '시트 첨부 식별자 값이 올바르지 않습니다.'
    return None


def _validate_sheet_extras(sheet: dict) -> str | None:
    """시트에 있을 수도 있는 자재표 계산 칸 · 검수 메모 기록 · 체크리스트 검사. 없으면 통과한다."""
    error = validate_calc(sheet['calc']) if 'calc' in sheet else None
    if not error and 'review' in sheet:
        error = validate_review(sheet['review'])
    return error or rows_error(sheet)


def _validate_objects(objects, order_id: int) -> str | None:
    """시트에 놓인 객체의 수와 객체 하나하나를 차례대로 검사한다."""
    if not isinstance(objects, list) or len(objects) > _MAX_OBJECTS_PER_SHEET:
        return f'시트 객체는 최대 {_MAX_OBJECTS_PER_SHEET}개까지 허용됩니다.'
    for obj in objects:
        error = _validate_object(obj, order_id)
        if error:
            return error
    return None


def _validate_sheet(sheet, order_id: int) -> str | None:
    """시트 한 장을 머리 · 덧붙은 기록 · 폼 · 객체 차례로 검사한다."""
    if not isinstance(sheet, dict):
        return '시트 형식이 올바르지 않습니다.'
    return (
        _validate_sheet_head(sheet)
        or _validate_sheet_extras(sheet)
        or _validate_form(sheet.get('form'))
        or _validate_objects(sheet.get('objects'), order_id)
    )


def _count_dup_object_ids(sheets: list) -> int:
    """시트를 앞에서부터 보며 이미 나온 객체 id 를 다시 만난 수(시트 사이·한 시트 안 모두)."""
    seen: set[str] = set()
    dup = 0
    for sheet in sheets:
        for obj in (sheet.get('objects') or []) if isinstance(sheet, dict) else []:
            oid = obj.get('id') if isinstance(obj, dict) else None
            if not isinstance(oid, str) or not oid:
                continue
            if oid in seen:
                dup += 1
            seen.add(oid)
    return dup


def validate_wizard_state(state, order_id: int) -> str | None:
    """마법사가 보낸 저장 값 전체를 검사한다. 맞으면 None, 틀리면 알릴 글."""
    if not isinstance(state, dict):
        return '저장 데이터 형식이 올바르지 않습니다.'
    if state.get('v') != 1:
        return '지원하지 않는 저장 버전입니다.'
    sheets = state.get('sheets')
    if not isinstance(sheets, list):
        return '시트 목록 형식이 올바르지 않습니다.'
    if len(sheets) > _MAX_SHEETS:
        return f'시트는 최대 {_MAX_SHEETS}장까지 저장할 수 있습니다.'
    for sheet in sheets:
        sheet_error = _validate_sheet(sheet, order_id)
        if sheet_error:
            return sheet_error
    dup = _count_dup_object_ids(sheets)
    if dup:
        # 막지 않고 기록만 한다. 화면이 불러올 때와 저장하기 직전에 겹친 id 를 떼므로(sheet-ids.js)
        # 여기까지 왔다면 오래 열어 둔 옛 화면이거나 새로 생긴 버그다.
        logger.warning("DRAWING_WIZARD_DUP_OBJECT_ID order=%s dup=%s", order_id, dup)
    try:
        serialized = json.dumps(without_rows(state), ensure_ascii=False).encode('utf-8')
    except (TypeError, ValueError):
        return '저장 데이터를 직렬화할 수 없습니다.'
    if len(serialized) > _MAX_STATE_BYTES:
        return '저장 데이터가 너무 큽니다(64KB 초과). 이미지는 반드시 업로드 참조여야 합니다.'
    return None
