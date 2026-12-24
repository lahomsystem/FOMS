"""지금 쓰는 Opus · Sonnet — 새 모델 이력 한 줄(설계서 2026-12-22-brain-auto-latest-model).

관리 화면에 저장되는 값(:data:`.brain_models.BASE_MODELS`)은 '그 종류'라는 뜻이고, 실제로 부를 모델은 설정 줄
:data:`LATEST_KEY` 에서 찾는다. 바꾸는 자리는 두뇌가 보내는 한 곳(:func:`.brain._send`)뿐이다.

줄 꼴: ``{"opus": {"model", "previous", "changed_at", "strikes", "blocked": [], "trial_fails": {}}, "sonnet": {...},
"checked_on": "2026-12-22", "history": [{"at", "family", "from", "to", "kind"}]}``.

- 줄이 없거나 꼴이 틀리거나 '새 모델 자동으로 쓰기'가 꺼졌으면 처음 모델(5.5) 그대로다. 줄에 적힌 번호가 코드의 처음
  모델보다 낮아도 처음 모델을 쓴다.
- 새 모델만 안 되고 앞 모델은 되는 일이 :data:`STRIKE_LIMIT` 번 이어지면 앞 모델로 돌아가고 그 모델은 막는다.
- 바꿈 · 되돌림은 줄 잠금 안에서 이력 · 감사 원장 · 관리자 알림을 같이 남긴다(사람이 바꾼 것이 아니라 설정 수정 기록
  ``SystemSettingReceipt`` 에는 넣지 못한다).

새 모델 찾기 · 시험은 :mod:`.latest_model_check` (두뇌를 부르므로 나눴다 — 두뇌가 이 모듈을 가져온다).
"""

from __future__ import annotations

import copy
import datetime
import logging
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.attributes import flag_modified

from foms.services.cs_agent.brain_models import BASE_MODELS, BRAIN_MODELS, model_name, parse_model
from foms.services.cs_agent.brain_price import PRICES
from foms.services.cs_agent.latest_model_settings import AUTO_FIELD
from foms.services.cs_agent.report import post_admin_notification
from foms.services.cs_agent.settings import read_settings
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog, SystemSetting

logger = logging.getLogger(__name__)

__all__ = ["KIND_NEW", "KIND_RETURN", "LATEST_KEY", "NOTIFY_MODEL_CHANGED", "STRIKE_LIMIT", "TRIAL_FAIL_LIMIT", "Pick",
           "adopt", "blocked", "claim_day", "current", "history", "model_choices", "note_failure", "note_success",
           "note_trial_failure", "resolve"]

LATEST_KEY = "brain_latest_models"
NOTIFY_MODEL_CHANGED = "CS_MODEL_CHANGED"
KIND_NEW, KIND_RETURN = "new", "return"
STRIKE_LIMIT = 3  # 새 모델만 안 되는 일이 이만큼 이어지면 앞 모델로
TRIAL_FAIL_LIMIT = 3  # 시험 답이 이만큼 틀리면 그 모델은 더 시험하지 않는다(날마다 돈을 쓰지 않게)
_HISTORY_LIMIT = 20
_FAMILY_OF_BASE = {model: family for family, model in BASE_MODELS.items()}


@dataclass(frozen=True)
class Pick:
    """이번에 부를 모델 · 안 되면 대신 부를 앞 모델(없으면 ``None``) · 지금까지 이어진 실패 수."""

    model: str
    previous: Optional[str] = None
    strikes: int = 0


# ── 읽기 ─────────────────────────────────────────────────────────────────
def _usable(model: Any, family: str) -> Optional[str]:
    """줄에 적힌 이름이 그 종류이고 처음 모델 이상이면 그대로, 아니면 ``None``."""
    parsed, base = parse_model(model), parse_model(BASE_MODELS[family])
    return model if parsed and parsed[0] == family and parsed[1] >= base[1] else None


def _entry(value: Any, family: str) -> dict[str, Any]:
    """줄에서 그 종류 칸(꼴이 틀리면 빈 칸)."""
    entry = value.get(family) if isinstance(value, Mapping) else None
    return dict(entry) if isinstance(entry, Mapping) else {}


def _count(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _pick(value: Any, family: str) -> Pick:
    """줄 값 → 그 종류에서 쓸 모델."""
    base, entry = BASE_MODELS[family], _entry(value, family)
    model = _usable(entry.get("model"), family)
    if model is None or model == base:
        return Pick(base)
    previous = _usable(entry.get("previous"), family)
    return Pick(model, previous if previous and previous != model else base, _count(entry.get("strikes")))


def _value(session: Any) -> Any:
    row = session.get(SystemSetting, LATEST_KEY, populate_existing=True)
    return row.setting_value if row is not None else None


def current(session: Any, family: str) -> Pick:
    """스위치와 상관없이 줄에 적힌 지금 모델."""
    return _pick(_value(session), family)


def resolve(session: Any, model: str, cfg: Any = None) -> Pick:
    """저장된 모델 값 → 실제로 부를 모델. Haiku · 이미 정해진 새 모델 이름은 그대로 지난다.

    ``cfg`` 는 부른 쪽이 방금 읽은 관리 칸 — 주면 다시 읽지 않는다.
    """
    family = _FAMILY_OF_BASE.get(model)
    if family is None or (cfg or read_settings(session, log=False)).get(AUTO_FIELD) is not True:
        return Pick(model)
    return current(session, family)


def blocked(session: Any, family: str) -> frozenset[str]:
    """다시 고르지 않는 모델 — 되돌아온 것 · 시험을 여러 번 못 지난 것."""
    names = _entry(_value(session), family).get("blocked")
    return frozenset(name for name in names if isinstance(name, str)) if isinstance(names, list) else frozenset()


def history(session: Any) -> list[dict[str, Any]]:
    """저절로 바뀐 이력(새 것부터)."""
    value = _value(session)
    rows = value.get("history") if isinstance(value, Mapping) else None
    return [dict(row) for row in reversed(rows) if isinstance(row, Mapping)] if isinstance(rows, list) else []


def model_choices(session: Any) -> list[dict[str, str]]:
    """모델 고르기 칸의 화면 글 — 'Opus (지금 5.6)'. 값표에 없는 모델이면 '요금 확인 전'을 붙인다."""
    out = []
    for value in BRAIN_MODELS:
        family = _FAMILY_OF_BASE.get(value)
        label = model_name(value)
        if family is not None:
            model = resolve(session, value).model
            name, _, number = model_name(model).partition(" ")
            label = f"{name} (지금 {number}{'' if model in PRICES else ' · 요금 확인 전'})"
        out.append({"value": value, "label": label})
    return out


# ── 쓰기 ─────────────────────────────────────────────────────────────────
def _locked(session: Any) -> Any:
    """이력 줄을 잠가 읽는다(없으면 먼저 만들어 커밋)."""
    if session.get(SystemSetting, LATEST_KEY) is None:
        session.add(SystemSetting(setting_key=LATEST_KEY, setting_value={},
                                  description="상담 AI 가 지금 쓰는 Opus · Sonnet 새 모델과 바뀐 이력(저절로 적힘)"))
        try:
            session.commit()
        except IntegrityError:  # 같은 때 다른 쪽이 만들었다
            session.rollback()
    return session.get(SystemSetting, LATEST_KEY, populate_existing=True, with_for_update=True)


def _document(row: Any) -> dict[str, Any]:
    return copy.deepcopy(row.setting_value) if isinstance(row.setting_value, dict) else {}


def _put(row: Any, value: dict[str, Any]) -> None:
    row.setting_value = value
    flag_modified(row, "setting_value")
    row.version = int(row.version or 0) + 1


def _switched(session: Any, value: dict[str, Any], family: str, before: str, after: str, kind: str) -> None:
    """이력 한 줄 · 감사 원장 · 관리자 알림(커밋은 부르는 쪽)."""
    now = now_utc_naive()
    rows = value.get("history") if isinstance(value.get("history"), list) else []
    value["history"] = [*rows, {"at": now.isoformat(timespec="seconds"), "family": family, "from": before, "to": after,
                                "kind": kind}][-_HISTORY_LIMIT:]
    session.add(SecurityLog(
        user_id=None, action=NOTIFY_MODEL_CHANGED, target_type="system_setting",
        message=f"{NOTIFY_MODEL_CHANGED} key={LATEST_KEY} {before}->{after} kind={kind}",
        detail={"key": LATEST_KEY, "family": family, "from": before, "to": after, "kind": kind}))
    names = f"{model_name(before)} → {model_name(after)}"
    if kind == KIND_NEW:
        title = f"상담 AI 모델이 바뀌었습니다: {names}"
        message = "새 모델이 나와 저절로 바꿨습니다. 시험 질문에는 정상으로 답했습니다."
        if after not in PRICES:
            message += " 새 모델의 요금은 아직 확인하지 못해, 확인할 때까지 비용을 두 배로 잡아 셉니다."
    else:
        title = f"상담 AI 모델을 되돌렸습니다: {names}"
        message = f"새 모델에서 오류가 {STRIKE_LIMIT}번 이어져 앞 모델로 되돌렸습니다. 그 모델은 다시 고르지 않습니다."
    post_admin_notification(session, kind=NOTIFY_MODEL_CHANGED, title=title, message=message, now=now)


def _blocked_with(entry: Mapping[str, Any], model: str) -> list[str]:
    names = entry.get("blocked") if isinstance(entry.get("blocked"), list) else []
    return [*(name for name in names if name != model), model]


def claim_day(session: Any, day: datetime.date) -> bool:
    """오늘(KST) 새 모델 찾기를 이 바퀴가 맡나 — 이미 했으면 거짓. 커밋한다."""
    row = _locked(session)
    value = _document(row)
    if value.get("checked_on") == day.isoformat():
        session.rollback()
        return False
    value["checked_on"] = day.isoformat()
    _put(row, value)
    session.commit()
    return True


def adopt(session: Any, family: str, model: str) -> bool:
    """시험을 지난 새 모델로 바꾼다(지금 것보다 높고 막히지 않았을 때만). 바꿨으면 참. 커밋한다."""
    row = _locked(session)
    value = _document(row)
    before, entry = _pick(value, family).model, _entry(value, family)
    if _usable(model, family) is None or parse_model(model)[1] <= parse_model(before)[1] \
            or model in (entry.get("blocked") or []):
        session.rollback()
        return False
    entry.update(model=model, previous=before, changed_at=now_utc_naive().isoformat(timespec="seconds"), strikes=0)
    entry.pop("trial_fails", None)
    value[family] = entry
    _switched(session, value, family, before, model, KIND_NEW)
    _put(row, value)
    session.commit()
    logger.warning("[CS 두뇌] 새 모델로 바꿨다 %s -> %s", before, model)
    return True


def note_trial_failure(session: Any, family: str, model: str) -> None:
    """시험 답이 틀렸다 — :data:`TRIAL_FAIL_LIMIT` 번이면 그 모델은 더 시험하지 않는다. 커밋한다."""
    row = _locked(session)
    value = _document(row)
    entry = _entry(value, family)
    fails = dict(entry["trial_fails"]) if isinstance(entry.get("trial_fails"), Mapping) else {}
    fails[model] = _count(fails.get(model)) + 1
    if fails[model] >= TRIAL_FAIL_LIMIT:
        fails.pop(model)
        entry["blocked"] = _blocked_with(entry, model)
        logger.warning("[CS 두뇌] 새 모델 시험을 %d번 못 지나 더 시험하지 않는다 model=%s", TRIAL_FAIL_LIMIT, model)
    entry["trial_fails"] = fails
    value[family] = entry
    _put(row, value)
    session.commit()


def note_success(session: Any, model: str) -> None:
    """새 모델이 답했다 — 이어지던 실패 수를 0 으로(실패 수가 있을 때만 부른다)."""
    _note(session, model, failed=False)


def note_failure(session: Any, model: str) -> None:
    """새 모델은 안 되고 앞 모델은 됐다 — 한 번 더 세고, 이어서 :data:`STRIKE_LIMIT` 번이면 앞 모델로 돌아간다."""
    _note(session, model, failed=True)


def _note(session: Any, model: str, *, failed: bool) -> None:
    """실패 수 고치기. 이미 받은 답을 버리지 않게 DB 실패는 로그만 남긴다. 커밋한다."""
    family = (parse_model(model) or (None,))[0]
    if family not in BASE_MODELS:
        return
    try:
        row = _locked(session)
        value = _document(row)
        pick, entry = _pick(value, family), _entry(value, family)
        if pick.model != model or pick.previous is None:  # 그 사이 다른 쪽이 이미 바꿨다
            session.rollback()
            return
        entry["strikes"] = pick.strikes + 1 if failed else 0
        if entry["strikes"] >= STRIKE_LIMIT:
            base = BASE_MODELS[family]
            entry.update(model=pick.previous, previous=None if pick.previous == base else base, strikes=0,
                         changed_at=now_utc_naive().isoformat(timespec="seconds"), blocked=_blocked_with(entry, model))
            _switched(session, value, family, model, pick.previous, KIND_RETURN)
            logger.warning("[CS 두뇌] 새 모델이 이어서 실패해 앞 모델로 돌아간다 %s -> %s", model, pick.previous)
        value[family] = entry
        _put(row, value)
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        logger.warning("[CS 두뇌] 새 모델 실패 수를 못 적었다 model=%s err=%s", model, type(exc).__name__)
