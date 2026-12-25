"""자재표를 계산할 때 쓰는 숫자의 규칙. 계산은 브라우저가 하고 여기는 식에 들어가는 숫자만 둔다."""

from __future__ import annotations

import copy
from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.drawing_wizard.queries.bom_rules import _AUDIT_ACTION, _NO_CHANGE, _last_change, add_change
from foms.core.settings import SavedSetting, SettingConflictError, locked_setting, saved_setting, write_setting

BOM_RULES_KEY = "drawing_wizard_bom_rules"
DEFAULT_RULES_LABEL = "d1"

#: 규칙 숫자를 고칠 수 있는 사람을 정한 정책 이름. 양식 묶음처럼 도면팀과 관리자만 된다.
BOM_RULES_POLICY_ID = "DRAWING_TEAM"

#: 계산 규칙 숫자(mm). 키 이름은 bom-calc.js 가 그대로 읽는다.
DEFAULT_RULES: dict = {
    "door_gap_phoenix_pair": 34,     # 피닉스바 쌍문: (모듈 − 34) ÷ 2
    "door_gap_phoenix_single": 30,   # 피닉스바 외짝: 모듈 − 30
    "door_gap_other_pair": 8,        # 그 밖 손잡이 쌍문: (모듈 − 8) ÷ 2
    "door_gap_other_single": 4,      # 그 밖 손잡이 외짝: 모듈 − 4
    "door_std_heights": [1960, 2060, 2160, 2260, 2360],   # 몰딩·슬라이딩 표준 문 높이
    "door_ceiling_margin": 90,       # 표준 문은 '천장 − 90' 이하에서 가장 큰 것
    "nomold_cut": 45,                # 무몰딩(천장까지 문): 천장 − 45
    "nomold_step": 5,                # … 를 5 단위로 내림
    "rod_cut": 35,                   # 옷봉: 모듈 − 35
    "maida_w_cut": 5,                # 마이다 폭: 모듈 − 5
    "maida_h_cut": 15,               # 마이다 높이: 서랍 칸 ÷ 단수 − 15
    "drawer_zone": 753,              # 서랍 칸 높이 기본값(입력이 없을 때)
    "sr_small_gap": 55,              # SR 위: 위 틈이 55 이하면
    "sr_small_value": 60,            # … 60
    "sr_minus": 30,                  # 아니면 (위 틈 − 30) 을
    "sr_step": 10,                   # … 10 단위로 올림
    "sheet_len": 2440,               # SR·EP 판 길이
    "ep_plus_hinged": 10,            # 여닫이 EP 측판: 깊이 + 10
}

#: 정수 규칙의 허용 범위(mm). ``door_std_heights`` 는 :func:`_valid_heights` 가 따로 본다.
RULE_RANGES: dict[str, tuple[int, int]] = {
    "door_gap_phoenix_pair": (0, 200),
    "door_gap_phoenix_single": (0, 200),
    "door_gap_other_pair": (0, 200),
    "door_gap_other_single": (0, 200),
    "door_ceiling_margin": (0, 500),
    "nomold_cut": (0, 500),
    "nomold_step": (1, 100),
    "rod_cut": (0, 300),
    "maida_w_cut": (0, 300),
    "maida_h_cut": (0, 300),
    "drawer_zone": (100, 2000),
    "sr_small_gap": (0, 500),
    "sr_small_value": (0, 500),
    "sr_minus": (0, 500),
    "sr_step": (1, 100),
    "sheet_len": (500, 3600),
    "ep_plus_hinged": (0, 100),
}
_HEIGHTS_KEY = "door_std_heights"
_HEIGHT_RANGE = (500, 3000)
_MAX_HEIGHTS = 8


class BomRulesError(RuntimeError):
    """규칙을 저장하지 못하는 까닭들의 바탕. 주소 코드가 ``status_code`` 로 답한다."""

    status_code = 400
    error_code = "BOM_RULES_ERROR"


class BomRulesSchemaError(BomRulesError):
    """보낸 값의 형식이 틀렸다."""

    status_code = 400
    error_code = "BOM_RULES_SCHEMA"


class BomRulesPreconditionError(BomRulesError):
    """화면이 읽어 간 판 번호를 보내지 않았다."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"


class BomRulesConflictError(BomRulesError):
    """화면이 읽어 간 뒤에 다른 사람이 먼저 저장했다. 지금 판 번호를 함께 알린다."""

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_version: int) -> None:
        super().__init__(f"bom_rules version mismatch; current={current_version}")
        self.current_version = current_version


def _is_int(value: object) -> bool:
    """참 · 거짓을 뺀 정수인지 본다."""
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_int(key: str, value: object) -> bool:
    """그 규칙의 허용 범위에 드는 정수인지 본다."""
    low, high = RULE_RANGES[key]
    return _is_int(value) and low <= value <= high


def _valid_heights(value: object) -> bool:
    """표준 문 높이: 정수 1~8개, 범위 안, 올라가는 순서(같은 값 없음)."""
    if not isinstance(value, list) or not 1 <= len(value) <= _MAX_HEIGHTS:
        return False
    low, high = _HEIGHT_RANGE
    if not all(_is_int(h) and low <= h <= high for h in value):
        return False
    return all(a < b for a, b in zip(value, value[1:]))


def _valid_value(key: str, value: object) -> bool:
    """그 규칙 칸에 넣을 수 있는 값인지 본다."""
    return _valid_heights(value) if key == _HEIGHTS_KEY else _valid_int(key, value)


def validate_bom_rules(payload: object) -> dict:
    """화면이 보낸 규칙을 검사하고 빠진 칸은 기본값으로 채운다.

    Args:
        payload: 화면이 보낸 규칙. 빈 dict 는 기본값으로 되돌리라는 뜻이다.

    Returns:
        모든 칸이 채워진 규칙 dict.

    Raises:
        BomRulesSchemaError: 객체가 아니거나, 모르는 칸이 있거나, 값이 범위를 벗어났을 때.
    """
    if not isinstance(payload, dict):
        raise BomRulesSchemaError("rules 는 객체여야 합니다.")
    extra = sorted(set(payload) - set(DEFAULT_RULES))
    if extra:
        raise BomRulesSchemaError(f"모르는 규칙 칸: {extra}")
    cleaned = copy.deepcopy(DEFAULT_RULES)
    for key, value in payload.items():
        if not _valid_value(key, value):
            raise BomRulesSchemaError(f"규칙 값이 올바르지 않습니다: {key}")
        cleaned[key] = copy.deepcopy(value)
    return cleaned


def _merge_stored(stored: object) -> dict:
    """저장된 값을 기본값 위에 얹는다. 형식이 틀린 칸은 기본값으로 둬 마법사가 멈추지 않게 한다."""
    rules = copy.deepcopy(DEFAULT_RULES)
    if isinstance(stored, dict):
        for key in DEFAULT_RULES:
            if key in stored and _valid_value(key, stored[key]):
                rules[key] = copy.deepcopy(stored[key])
    return rules


def _label(version: int) -> str:
    """저장한 규칙의 판 이름. 어떤 숫자로 계산했는지 나중에 가리려고 시트에 남는다."""
    return f"s{version}"


def load_bom_rules(session: Session) -> dict:
    """현재 규칙 ``{rules, label, version, changed_at, changed_by}`` 을 돌려준다.

    저장한 것이 없으면 기본값 · ``d1`` · 0 이고, 고친 사람과 시각은 None 이다.
    """
    saved = saved_setting(session, BOM_RULES_KEY)
    if saved == SavedSetting(None, 0):
        return {"rules": copy.deepcopy(DEFAULT_RULES), "label": DEFAULT_RULES_LABEL, "version": 0, **_NO_CHANGE}
    return {"rules": _merge_stored(saved.value), "label": _label(saved.version), "version": saved.version,
            **_last_change(session)}


def update_bom_rules(
    session: Session,
    *,
    actor_user_id: Optional[int],
    payload: object,
    if_match_version: Optional[int],
) -> dict:
    """도면팀이 함께 쓰는 규칙을 통째로 바꿔 저장한다. 커밋은 부르는 쪽이 한다.

    형식 검사 → 설정 줄 잠금 → 판 번호 검사 → 저장 → 바뀐 칸의 앞뒤 값 기록 차례다.

    Returns:
        저장한 뒤의 ``{rules, label, version, changed_at, changed_by}``. 고친 사람과 시각은 방금 남긴 기록에서 읽는다.

    Raises:
        BomRulesError: 형식이 틀렸거나(400), 판 번호가 없거나(428), 판 번호가 지금 것과 다를 때(409).
    """
    cleaned = validate_bom_rules(payload)
    saved = locked_setting(session, BOM_RULES_KEY)
    if if_match_version is None:
        raise BomRulesPreconditionError("If-Match(settings_version)가 필요합니다.")
    if if_match_version != saved.version:
        raise BomRulesConflictError(saved.version)
    try:
        write_setting(
            session, BOM_RULES_KEY, cleaned, expected_version=if_match_version,
            description="도면 마법사 자재표 계산 규칙 숫자(도면팀 공유 전역)",
        )
    except SettingConflictError as error:
        raise BomRulesConflictError(error.current_version) from error

    before, version = _merge_stored(saved.value), saved.version + 1
    changed = {key: [before[key], cleaned[key]] for key in DEFAULT_RULES if before[key] != cleaned[key]}
    add_change(
        session, actor_user_id, f"{_AUDIT_ACTION} key={BOM_RULES_KEY} version={version}",
        {"key": BOM_RULES_KEY, "version": version, "changed": changed},
    )
    session.flush()
    return {"rules": cleaned, "label": _label(version), "version": version, **_last_change(session)}
