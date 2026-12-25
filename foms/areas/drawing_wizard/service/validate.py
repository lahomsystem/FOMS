"""도면 마법사의 규칙."""

import json
import logging
import re

logger = logging.getLogger(__name__)

_MAX_STATE_BYTES = 64 * 1024
_MAX_SHEETS = 10
_MAX_OBJECTS_PER_SHEET = 200
_MAX_SHEET_NAME_LEN = 50
_MAX_FORM_VALUE_LEN = 500
_MAX_TEXT_LEN = 2000
_MAX_TEXT_RUNS = 60
_ALLOWED_TEXT_SIZES = (14, 17, 20, 24, 28, 32, 36, 40)
_ALLOWED_ALIGNS = ('left', 'center')
_ALLOWED_OBJECT_TYPES = ('text', 'image', 'rect', 'ellipse', 'arrow', 'line', 'pen')
_ALLOWED_STROKE_WIDTHS = (1, 2, 3)

# 프리핸드 펜 획: points(x,y 쌍) 상한 = 200점(=400 coords). 64KB·200객체 캡 보호를 위해
# 프론트가 점 단순화(거리 threshold) + 상한 도달 시 자동 분할 커밋으로 협조한다.
_PEN_MAX_POINTS = 400
# 펜 선 굵기(px) 허용 범위 — 팔레트 2/4/7 + select 모드 도형 편집(1~3)까지 포용하는 양수 범위.
_PEN_MIN_WIDTH, _PEN_MAX_WIDTH = 1, 20
_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')

# 그림 종류 이름표(optional ``part``) — 브라우저 AI 자동 분류 결과와 사람 수정 기록.
# 설계 정본: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md §3.1
_PART_LABELS = (
    '정면·내부', '정면·도어', '입체·내부', '입체·도어', '평면·상판',
    '서랍 단면', '부품 상세', '사진', '그림 아님', '탑뷰', '사이드뷰', '미분류',   # 탑뷰 · 사이드뷰 2026-10-28(숫자키 없음)
)
_PART_SOURCES = ('ai', 'user')

# arr = 자동 배치가 놓은 자리 [x, y, w, h] — 지금 자리와 견줘 사람이 옮긴 거리를 잰다(설계서 §3.2 기록).
_PART_FIELDS = frozenset({'label', 'src', 'ai', 'conf', 'head', 'arr'})
_PART_HEAD_RE = re.compile(r'^[A-Za-z0-9._-]{1,16}$')
_PART_ARR_XY = (-2000, 5000)
_PART_ARR_WH = (1, 5000)

# AI 도면팀원 검수 메모 기록(optional 시트 ``review``) — 끈 메모 · 보인 메모 key 목록(학습 요약이 메모마다 센다).
# 설계 정본: docs/plans/2026-10-27-drawing-ai-teammate-spec.md §2 A1 · 브라우저 계약 static/js/drawing/review-memo.js
_REVIEW_FIELDS = ('off', 'seen')
_REVIEW_KEY_RE = re.compile(r'^[0-9A-Za-z가-힣:_.-]{1,40}$')
_MAX_REVIEW_KEYS = 40

# 자재표 계산 칸(optional 시트 ``calc``) — 입력값·마지막 계산 글자·규칙 판·모드(그림자/넣기).
# 설계 정본: docs/plans/2026-10-23-drawing-part-label-feedback-spec.md §3.3 · §3.6
_CALC_FIELDS = frozenset({'in', 'out', 'rules', 'mode'})
_CALC_MODES = ('shadow', 'insert')
_CALC_RULES_RE = re.compile(r'^[A-Za-z0-9._-]{1,16}$')

_CALC_CHOICES = {
    'line': ('mold', 'nomold', 'slide', 'other'),
    'handle': ('phoenix', 'other'),
    'nomold': ('ceiling', 'std'),
}

_CALC_NUMBERS = {
    'W': (0, 20000), 'D': (0, 2000), 'H': (0, 5000), 'zone': (0, 3000),
    'door_h': (0, 5000), 'ep': (0, 4), 'sr_l': (0, 1000), 'sr_r': (0, 1000),
}
_CALC_MOD_NUMBERS = {'w': (0, 5000), 'doors': (0, 4), 'drawers': (0, 6), 'rods': (0, 3)}
_MAX_CALC_MODS = 24
_MAX_CALC_OUT_LEN = 2000
_MAX_CALC_BYTES = 4096

# 제품별 도면 시트 — 시트 승격 값(제품 리스트 인덱스)
_MAX_PRODUCT_INDEX = 199
_LAYOUT_X_MIN, _LAYOUT_X_MAX = 41, 1439       # 외곽 40/1440 안쪽
_LAYOUT_Y_MIN, _LAYOUT_Y_MAX = 900, 999       # 외곽 899/1000 안쪽
_LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX = 100, 980   # 표 상단선(top) 이동 허용 범위(optional)
_MAX_LAYOUT_COLS = 12
_MAX_LAYOUT_ROWS = 6
_CELL_FONT_MIN, _CELL_FONT_MAX = 10, 28


def _is_number(value) -> bool:
    """bool이 아닌 int/float이면 True."""
    return not isinstance(value, bool) and isinstance(value, (int, float))


def _is_number_in_range(value, low: float, high: float) -> bool:
    """value가 숫자이고 [low, high] 범위에 있으면 True."""
    return _is_number(value) and low <= value <= high


def _validate_text_runs(obj: dict) -> str | None:
    """optional ``runs``(글자 단위 스타일 런) 검증. 없으면 통과(하위호환 단색 텍스트).

    각 런은 ``{t: str, c: '#rrggbb', b: bool}``. 런 개수 ≤ 60, t 길이 합계 ≤ _MAX_TEXT_LEN,
    런 t 를 순서대로 이은 문자열이 플레인 합본 ``text`` 와 정확히 일치해야 한다(SSOT).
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
    """텍스트 객체 필드 검증. 정상이면 None, 오류면 메시지.

    ``text``(플레인 합본)·``size``·``color``·``bold``·``align`` 는 필수이며,
    optional ``runs`` 가 있으면 글자 단위 스타일을 추가 검증한다(하위호환).
    optional ``autoWidth``(bool)는 자동 폭(hug)/고정 폭(word-wrap) 모드 플래그로,
    있으면 불리언이어야 한다(``w`` 는 auto·fixed 모두 항상 숫자로 저장·검증됨).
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
    """이미지 객체 필드 검증(경로 격리·base64 인라인 차단 포함)."""
    if not _is_number_in_range(obj.get('h'), 1, 3000):
        return '이미지 높이가 범위를 벗어났습니다.'
    key = obj.get('key')
    if not isinstance(key, str) or not key:
        return '이미지 참조 키가 올바르지 않습니다.'
    if key.startswith('data:'):
        return '이미지는 base64 인라인이 아닌 업로드 참조여야 합니다.'
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return '이미지 참조 키 경로가 올바르지 않습니다.'
    for dim_key in ('natural_w', 'natural_h'):
        if dim_key in obj and not _is_number(obj.get(dim_key)):
            return '이미지 원본 치수 값이 올바르지 않습니다.'
    if 'part' in obj:
        return _validate_part(obj['part'])
    return None


def _validate_part(part) -> str | None:
    """optional ``part``(그림 종류 이름표) 검증 — 닫힌 목록 label·출처(ai/user)·확신 0~1·판 번호·자동 배치 자리."""
    if not isinstance(part, dict) or not set(part) <= _PART_FIELDS:
        return '그림 종류 형식이 올바르지 않습니다.'
    if part.get('label') not in _PART_LABELS:
        return '그림 종류 값이 올바르지 않습니다.'
    if part.get('src') not in _PART_SOURCES:
        return '그림 종류 출처 값이 올바르지 않습니다.'
    if 'ai' in part and part['ai'] not in _PART_LABELS:
        return '그림 종류 AI 짐작 값이 올바르지 않습니다.'
    if 'conf' in part and not _is_number_in_range(part['conf'], 0, 1):
        return '그림 종류 확신 값이 올바르지 않습니다.'
    if 'head' in part and not (isinstance(part['head'], str) and _PART_HEAD_RE.match(part['head'])):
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
        _is_number_in_range(x, *_PART_ARR_XY)
        and _is_number_in_range(y, *_PART_ARR_XY)
        and _is_number_in_range(w, *_PART_ARR_WH)
        and _is_number_in_range(h, *_PART_ARR_WH)
    )


def _validate_calc_inputs(inputs) -> str | None:
    """``calc.in`` — 닫힌 선택값·숫자 범위·모듈 목록(최대 24개)."""
    allowed = set(_CALC_CHOICES) | set(_CALC_NUMBERS) | {'mods'}
    if not isinstance(inputs, dict) or not set(inputs) <= allowed:
        return '자재표 계산 입력 형식이 올바르지 않습니다.'
    for key, choices in _CALC_CHOICES.items():
        if key in inputs and inputs[key] not in choices:
            return '자재표 계산 선택 값이 올바르지 않습니다.'
    for key, (low, high) in _CALC_NUMBERS.items():
        if key in inputs and not _is_number_in_range(inputs[key], low, high):
            return '자재표 계산 숫자가 범위를 벗어났습니다.'
    mods = inputs.get('mods', [])
    if not isinstance(mods, list) or len(mods) > _MAX_CALC_MODS:
        return f'자재표 계산 모듈은 최대 {_MAX_CALC_MODS}개까지 허용됩니다.'
    for mod in mods:
        if not isinstance(mod, dict) or not set(mod) <= set(_CALC_MOD_NUMBERS):
            return '자재표 계산 모듈 형식이 올바르지 않습니다.'
        for key, (low, high) in _CALC_MOD_NUMBERS.items():
            if key in mod and not _is_number_in_range(mod[key], low, high):
                return '자재표 계산 모듈 숫자가 범위를 벗어났습니다.'
    return None


def _validate_review(review) -> str | None:
    """검수 메모 기록 ``{off?: [key], seen?: [key]}`` — 목록마다 key 40개 이하 · 겹침 없음(review-memo.js sanitize 와 같다)."""
    if not isinstance(review, dict) or not set(review) <= set(_REVIEW_FIELDS):
        return '검수 메모 기록 형식이 올바르지 않습니다.'
    for name in _REVIEW_FIELDS:
        keys = review.get(name)
        if keys is None:
            continue
        if (
            not isinstance(keys, list)
            or len(keys) > _MAX_REVIEW_KEYS
            or not all(isinstance(k, str) and _REVIEW_KEY_RE.fullmatch(k) for k in keys)
            or len(set(keys)) != len(keys)
        ):
            return '검수 메모 기록 형식이 올바르지 않습니다.'
    return None


def _validate_calc(calc) -> str | None:
    """optional 시트 ``calc``(자재표 계산 칸) 검증 — 닫힌 칸·모드·규칙 판·글자 길이·크기 상한."""
    if not isinstance(calc, dict) or not set(calc) <= _CALC_FIELDS:
        return '자재표 계산 형식이 올바르지 않습니다.'
    if calc.get('mode', 'shadow') not in _CALC_MODES:
        return '자재표 계산 모드 값이 올바르지 않습니다.'
    if 'rules' in calc and not (isinstance(calc['rules'], str) and _CALC_RULES_RE.match(calc['rules'])):
        return '자재표 계산 규칙 판 값이 올바르지 않습니다.'
    if 'out' in calc and not (isinstance(calc['out'], str) and len(calc['out']) <= _MAX_CALC_OUT_LEN):
        return '자재표 계산 결과 글자가 올바르지 않습니다.'
    inputs_error = _validate_calc_inputs(calc.get('in', {}))
    if inputs_error:
        return inputs_error
    if len(json.dumps(calc, ensure_ascii=False).encode('utf-8')) > _MAX_CALC_BYTES:
        return '자재표 계산 데이터가 너무 큽니다.'
    return None


def _validate_rotation(obj: dict) -> str | None:
    """공통 optional ``rotation``(있으면 -360~360 숫자). 없으면 통과."""
    if 'rotation' in obj and not _is_number_in_range(obj.get('rotation'), -360, 360):
        return '객체 회전 값이 올바르지 않습니다.'
    return None


def _validate_stroke(obj: dict) -> str | None:
    """도형 공통 선 속성: ``stroke`` ``#rrggbb`` + ``strokeWidth`` in (1,2,3)."""
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '도형 선 색상 값이 올바르지 않습니다.'
    stroke_width = obj.get('strokeWidth')
    if isinstance(stroke_width, bool) or stroke_width not in _ALLOWED_STROKE_WIDTHS:
        return '도형 선 굵기 값이 올바르지 않습니다.'
    return None


def _validate_shape_object(obj: dict) -> str | None:
    """rect/ellipse 필드 검증(높이 범위 + 선 속성). x/y/w 는 공통에서 검증됨."""
    if not _is_number_in_range(obj.get('h'), 1, 3000):
        return '도형 높이가 범위를 벗어났습니다.'
    return _validate_stroke(obj)


def _validate_line_object(obj: dict) -> str | None:
    """arrow/line 필드 검증. ``points`` 숫자 4개(각 -2000~4000) + 선 속성.

    x/y/w 는 요구하지 않으며, 존재하면 숫자인지만 확인한다.
    """
    points = obj.get('points')
    if not isinstance(points, list) or len(points) != 4:
        return '도형 점 좌표(points)는 숫자 4개여야 합니다.'
    for coord in points:
        if not _is_number_in_range(coord, -2000, 4000):
            return '도형 점 좌표가 범위를 벗어났습니다.'
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not _is_number(obj.get(opt_key)):
            return '도형 좌표 값이 올바르지 않습니다.'
    return _validate_stroke(obj)


def _validate_pen_object(obj: dict) -> str | None:
    """프리핸드 펜 획 검증. ``points`` 짝수 개(4~``_PEN_MAX_POINTS``, 각 -2000~4000) +
    선 색(``#rrggbb``) + 양수 ``strokeWidth``(1~20).

    arrow/line 과 달리 점 개수가 가변(스트로크)이라 별도 상한을 둔다. x/y/w 는 요구하지
    않으며(points 기반), 존재하면 숫자인지만 확인한다. optional ``opacity``(형광펜 반투명)는
    있으면 0<x≤1 숫자여야 하며, 없으면 통과(하위호환 불투명 펜=1).
    """
    points = obj.get('points')
    if not isinstance(points, list):
        return '펜 획 좌표(points) 형식이 올바르지 않습니다.'
    count = len(points)
    if count < 4 or count % 2 != 0:
        return '펜 획 좌표(points)는 짝수 개(최소 4개)여야 합니다.'
    if count > _PEN_MAX_POINTS:
        return f'펜 획 좌표가 너무 많습니다(최대 {_PEN_MAX_POINTS}개).'
    for coord in points:
        if not _is_number_in_range(coord, -2000, 4000):
            return '펜 획 좌표가 범위를 벗어났습니다.'
    stroke = obj.get('stroke')
    if not isinstance(stroke, str) or not _COLOR_RE.match(stroke):
        return '펜 선 색상 값이 올바르지 않습니다.'
    stroke_width = obj.get('strokeWidth')
    if isinstance(stroke_width, bool) or not _is_number_in_range(stroke_width, _PEN_MIN_WIDTH, _PEN_MAX_WIDTH):
        return '펜 선 굵기 값이 올바르지 않습니다.'
    if 'opacity' in obj:
        opacity = obj.get('opacity')
        if not _is_number(opacity) or not (0 < opacity <= 1):
            return '펜 불투명도 값이 올바르지 않습니다.'
    for opt_key in ('x', 'y', 'w'):
        if opt_key in obj and not _is_number(obj.get(opt_key)):
            return '펜 좌표 값이 올바르지 않습니다.'
    return None


def _validate_object(obj, order_id: int) -> str | None:
    """객체 공통 필드(type/rotation)를 검증한 뒤 유형별 검증에 위임한다.

    허용 유형은 7종(text/image/rect/ellipse/arrow/line/pen). text/image/rect/ellipse 는
    공통 x/y/w 범위를 요구하고, arrow/line/pen 은 ``points`` 기반이라 x/y/w 를 요구하지 않는다.
    ``rotation`` 은 모든 유형 공통 optional(-360~360).
    """
    if not isinstance(obj, dict):
        return '객체 형식이 올바르지 않습니다.'
    obj_type = obj.get('type')
    if obj_type not in _ALLOWED_OBJECT_TYPES:
        return '지원하지 않는 객체 유형입니다.'
    rotation_error = _validate_rotation(obj)
    if rotation_error:
        return rotation_error
    # optional 잠금(locked, 모든 유형)·이미지 뒤집기(flipX/flipY) — 있으면 불리언이어야 한다.
    for flag_key in ('locked', 'flipX', 'flipY'):
        if flag_key in obj and not isinstance(obj[flag_key], bool):
            return '객체 잠금/뒤집기 값이 올바르지 않습니다.'
    if obj_type in ('arrow', 'line'):
        return _validate_line_object(obj)
    if obj_type == 'pen':
        return _validate_pen_object(obj)
    if not _is_number_in_range(obj.get('x'), -2000, 4000):
        return '객체 x 좌표가 범위를 벗어났습니다.'
    if not _is_number_in_range(obj.get('y'), -2000, 4000):
        return '객체 y 좌표가 범위를 벗어났습니다.'
    if not _is_number_in_range(obj.get('w'), 1, 3000):
        return '객체 너비가 범위를 벗어났습니다.'
    if obj_type == 'text':
        return _validate_text_object(obj)
    if obj_type == 'image':
        return _validate_image_object(obj, order_id)
    return _validate_shape_object(obj)


def _validate_layout(layout) -> str | None:
    """폼 ``layout``(표 열/행 경계) 구조 검증.

    ``cols``/``rows`` 는 숫자 리스트(각 길이 캡·좌표 범위), ``addr``/``top`` 은 optional 숫자.
    증가순·최소간격은 클라이언트 책임이며 서버는 타입·범위만 확인한다(설계서 I-5).
    ``top`` 은 하단 표 상단선(y) 위치로, 없으면(구 저장분) 통과한다.
    """
    if not isinstance(layout, dict):
        return '폼 layout 형식이 올바르지 않습니다.'
    cols = layout.get('cols')
    if not isinstance(cols, list) or len(cols) > _MAX_LAYOUT_COLS:
        return '폼 layout cols 형식이 올바르지 않습니다.'
    for col in cols:
        if not _is_number_in_range(col, _LAYOUT_X_MIN, _LAYOUT_X_MAX):
            return '폼 layout cols 값이 범위를 벗어났습니다.'
    if 'addr' in layout and not _is_number_in_range(layout.get('addr'), _LAYOUT_X_MIN, _LAYOUT_X_MAX):
        return '폼 layout addr 값이 범위를 벗어났습니다.'
    if 'top' in layout and not _is_number_in_range(layout.get('top'), _LAYOUT_TOP_MIN, _LAYOUT_TOP_MAX):
        return '폼 layout top 값이 범위를 벗어났습니다.'
    rows = layout.get('rows')
    if not isinstance(rows, list) or len(rows) > _MAX_LAYOUT_ROWS:
        return '폼 layout rows 형식이 올바르지 않습니다.'
    for row in rows:
        if not _is_number_in_range(row, _LAYOUT_Y_MIN, _LAYOUT_Y_MAX):
            return '폼 layout rows 값이 범위를 벗어났습니다.'
    return None


def _validate_form(form: dict) -> str | None:
    """폼 값은 문자열(≤500자). 예외: ``checks``=dict[str,bool], ``layout``=경계 dict,
    ``cell_font``=10~28 숫자."""
    for key, value in form.items():
        if key == 'checks':
            if not isinstance(value, dict):
                return '폼 checks 형식이 올바르지 않습니다.'
            for check_value in value.values():
                if not isinstance(check_value, bool):
                    return '폼 checks 값은 참/거짓이어야 합니다.'
            continue
        if key == 'layout':
            layout_error = _validate_layout(value)
            if layout_error:
                return layout_error
            continue
        if key == 'cell_font':
            if not _is_number_in_range(value, _CELL_FONT_MIN, _CELL_FONT_MAX):
                return '폼 글자 크기 값이 올바르지 않습니다.'
            continue
        if not isinstance(value, str):
            return '폼 값 형식이 올바르지 않습니다.'
        if len(value) > _MAX_FORM_VALUE_LEN:
            return f'폼 값은 {_MAX_FORM_VALUE_LEN}자를 넘을 수 없습니다.'
    return None


def _validate_sheet(sheet, order_id: int) -> str | None:
    """개별 시트의 id/name/form/objects 구조를 검증한다.

    제품별 도면 시트 승격 값(optional): ``product_index``(제품 리스트 인덱스,
    0~199)와 ``attachment_id``(도면 탭 첨부 식별자, 양의 정수)를 허용한다. 둘 다
    없거나 ``None`` 이면 통과(구 저장분·비-제품 시트). 자재표 계산 칸(optional ``calc``)은
    :func:`_validate_calc` 가 본다.
    """
    if not isinstance(sheet, dict):
        return '시트 형식이 올바르지 않습니다.'
    if not isinstance(sheet.get('id'), str) or not isinstance(sheet.get('name'), str):
        return '시트 id/이름 형식이 올바르지 않습니다.'
    if len(sheet['name']) > _MAX_SHEET_NAME_LEN:
        return f'시트 이름은 {_MAX_SHEET_NAME_LEN}자를 넘을 수 없습니다.'
    product_index = sheet.get('product_index')
    if product_index is not None and (
        isinstance(product_index, bool)
        or not isinstance(product_index, int)
        or not (0 <= product_index <= _MAX_PRODUCT_INDEX)
    ):
        return '시트 제품 인덱스 값이 올바르지 않습니다.'
    attachment_id = sheet.get('attachment_id')
    if attachment_id is not None and (
        isinstance(attachment_id, bool)
        or not isinstance(attachment_id, int)
        or attachment_id < 0
    ):
        return '시트 첨부 식별자 값이 올바르지 않습니다.'
    if 'calc' in sheet:
        calc_error = _validate_calc(sheet['calc'])
        if calc_error:
            return calc_error
    if 'review' in sheet:
        review_error = _validate_review(sheet['review'])
        if review_error:
            return review_error
    form = sheet.get('form')
    if not isinstance(form, dict):
        return '시트 폼 형식이 올바르지 않습니다.'
    form_error = _validate_form(form)
    if form_error:
        return form_error
    objects = sheet.get('objects')
    if not isinstance(objects, list) or len(objects) > _MAX_OBJECTS_PER_SHEET:
        return f'시트 객체는 최대 {_MAX_OBJECTS_PER_SHEET}개까지 허용됩니다.'
    for obj in objects:
        obj_error = _validate_object(obj, order_id)
        if obj_error:
            return obj_error
    return None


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


def _validate_wizard_state(state, order_id: int) -> str | None:
    """도면 마법사 상태 스키마·크기 캡을 검증한다(설계서 §5). 정상이면 None."""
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
        # 1판은 기록만 한다(설계서 2026-10-26 §1.2-3) — 운영에서 2주 동안 0건이면 거절(400)로 바꾸는 PR 을 따로 낸다.
        # 브라우저가 불러올 때·저장 직전에 겹친 id 를 떼므로(sheet-ids.js) 여기 오는 것은 옛 화면이거나 새 버그 길이다.
        logger.warning("DRAWING_WIZARD_DUP_OBJECT_ID order=%s dup=%s", order_id, dup)
    try:
        serialized = json.dumps(state, ensure_ascii=False).encode('utf-8')
    except (TypeError, ValueError):
        return '저장 데이터를 직렬화할 수 없습니다.'
    if len(serialized) > _MAX_STATE_BYTES:
        return '저장 데이터가 너무 큽니다(64KB 초과). 이미지는 반드시 업로드 참조여야 합니다.'
    return None
