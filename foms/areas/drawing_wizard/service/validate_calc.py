"""시트에 붙은 자재표 계산 칸과 검수 메모 기록을 검사한다."""

import json
import re

from foms.areas.drawing_wizard.service.validate_numbers import _is_number_in_range

# AI 도면팀원 검수 메모 기록(시트의 ``review``, 없어도 된다) — 끈 메모 · 보인 메모의 key 목록(학습 요약이 메모마다 센다).
# 화면의 static/js/drawing/review-memo.js 와 같은 규칙이다.
_REVIEW_FIELDS = ('off', 'seen')
_REVIEW_KEY_RE = re.compile(r'^[0-9A-Za-z가-힣:_.-]{1,40}$')
_MAX_REVIEW_KEYS = 40

# 자재표 계산 칸(시트의 ``calc``, 없어도 된다) — 입력값·마지막 계산 글자·규칙 판·모드(그림자/넣기).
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


def _validate_calc_inputs(inputs) -> str | None:
    """``calc.in`` — 정해진 선택값·숫자 범위·모듈 목록."""
    allowed = set(_CALC_CHOICES) | set(_CALC_NUMBERS) | {'mods'}
    if not isinstance(inputs, dict) or not set(inputs) <= allowed:
        return '자재표 계산 입력 형식이 올바르지 않습니다.'
    for key, choices in _CALC_CHOICES.items():
        if key in inputs and inputs[key] not in choices:
            return '자재표 계산 선택 값이 올바르지 않습니다.'
    for key, (low, high) in _CALC_NUMBERS.items():
        if key in inputs and not _is_number_in_range(inputs[key], low, high):
            return '자재표 계산 숫자가 범위를 벗어났습니다.'
    return _validate_calc_mods(inputs.get('mods', []))


def _validate_calc_mods(mods) -> str | None:
    """``calc.in.mods`` — 모듈 목록(최대 24개)과 모듈마다 적은 숫자의 범위."""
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
    """검수 메모 기록 ``{off?: [key], seen?: [key]}`` — 목록마다 key 40개 이하 · 겹침 없음(화면의 review-memo.js 와 같은 규칙)."""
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
    """시트에 있을 수도 있는 ``calc``(자재표 계산 칸) 검사 — 정해진 칸·모드·규칙 판·글자 길이·전체 크기."""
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
