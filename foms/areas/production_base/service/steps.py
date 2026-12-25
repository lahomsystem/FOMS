"""생산 공정의 종류를 정하고, 주문에 저장된 공정 칸을 읽고 고치며, 제작 완료를 막을지 판정한다."""

from __future__ import annotations

from typing import Any, Optional

#: 생산 공정 넷. 주문의 공정 칸은 처음 쓸 때 만든다. 저장된 목록에 도장(paint)이 남은 주문이 있는데, 저장된 값은 그대로 두고
#: 읽을 때만 :func:`normalize_production_steps` 가 뺀다.
PRODUCTION_STEP_DEFS: tuple[tuple[str, str], ...] = (
    ("cut", "재단"),
    ("edge", "엣지"),
    ("assemble", "조립"),
    ("inspect", "검수"),
)
PRODUCTION_STEP_KEYS = frozenset(k for k, _ in PRODUCTION_STEP_DEFS)
PRODUCTION_STEP_LABELS: dict[str, str] = {key: label for key, label in PRODUCTION_STEP_DEFS}

#: 보기만 하는 공정. 화면에 보이지만 단추가 없고, 검수 · 제작 완료 · 공장 완료의 조건이나 남은 공정 · 늦음에서 세지 않는다.
#: 저장된 칸과 표시 줄은 지우지 않는다.
VIEW_ONLY_STEP_KEYS: frozenset[str] = frozenset({"edge"})

#: 끝나야 다음으로 넘어가는 공정(재단 · 조립 · 검수). 막는 규칙은 모두 이것만 본다.
PRODUCTION_WORK_STEP_DEFS: tuple[tuple[str, str], ...] = tuple(
    (k, label) for k, label in PRODUCTION_STEP_DEFS if k not in VIEW_ONLY_STEP_KEYS)
PRODUCTION_WORK_STEP_KEYS: tuple[str, ...] = tuple(k for k, _ in PRODUCTION_WORK_STEP_DEFS)


def _blank_step(key: str) -> dict[str, Any]:
    return {"key": key, "label": PRODUCTION_STEP_LABELS[key], "done": False, "at": None, "by_name": None}


def normalize_production_steps(raw: Any) -> list[dict[str, Any]]:
    """저장된 공정 목록을 화면과 API 가 보는 네 칸으로 맞춘다. 저장된 목록은 바꾸지 않는다.

    정의에 없는 key 는 빼고 없는 공정은 미완료로 채워, 재단 · 엣지 · 조립 · 검수 순서로 준다.
    """
    by_key: dict[str, dict[str, Any]] = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and item.get("key") in PRODUCTION_STEP_KEYS:
            by_key.setdefault(str(item["key"]), item)
    return [by_key.get(key) or _blank_step(key) for key, _ in PRODUCTION_STEP_DEFS]


def ensure_production_steps(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """``sd['production']['steps']`` 를 돌려준다. 없거나 비었으면 모두 미완료인 네 칸을 만들어 넣는다.

    Args:
        sd: 고칠 ``structured_data``. deepcopy 한 사본이어야 한다.

    Returns:
        ``sd`` 안에 든 공정 목록 그 자체. 고치면 ``sd`` 도 바뀐다.
    """
    production = sd.get("production")
    if not isinstance(production, dict):
        production = {}
        sd["production"] = production
    steps = production.get("steps")
    if not isinstance(steps, list) or not steps:
        steps = [_blank_step(key) for key, _ in PRODUCTION_STEP_DEFS]
        production["steps"] = steps
    return steps


def step_done_map(sd: Any) -> dict[str, bool]:
    """공정 칸이 켜졌는지 ``{공정: 켜짐}``. 네 칸 모두 주고, 저장되지 않은 칸은 꺼진 것으로 본다. ``sd`` 는 읽기만 한다."""
    production = sd.get("production") if isinstance(sd, dict) else None
    raw = production.get("steps") if isinstance(production, dict) else None
    return {str(s["key"]): bool(s.get("done")) for s in normalize_production_steps(raw)}


#: 재단 · 조립 · 검수가 모두 끝난 제작 중 주문에 첫 화면이 보이는 큰 글. ``production_home_stage`` 가 만들고 ``late_rule`` ·
#: ``production_home_days`` · 템플릿이 글자 그대로 견준다. 다른 글자를 쓰면 막대 색과 늦음 판정이 오류 없이 틀리므로 모두 이 상수를 쓴다.
PRODUCTION_FINISHED_STAGE = "검수 완료"

#: 공정이 남아 막혔다는 코드. 관리자 강제 진행(``admin_override.GATE_STEPS_INCOMPLETE``)과 화면도 같은 글자를 쓴다.
STEPS_INCOMPLETE_CODE = "STEPS_INCOMPLETE"

#: 공정이 남아 거절할 때의 글. 작업 시트의 회색 단추는 "검수까지 끝나면 눌러요"라고 알린다.
STEPS_INCOMPLETE_MESSAGE = "검수까지 끝나야 제작 완료할 수 있어요."

#: 공정 칸의 ``via`` 값. 사람이 공정 칸을 바로 켰다는 뜻이다. 도면 카드가 켠 칸은 ``STEP_VIA_PART_MARKS`` 다.
STEP_VIA_SHEET = "sheet"

#: 수정 제작 기록(``production.rework``)에서 다시 만들 도면 key 와 다시 할 공정 key 를 담는 칸 이름.
REWORK_KEYS = "keys"
REWORK_STEPS = "steps"


def rework_pick(sd: Any, name: str) -> list[str]:
    """수정 제작 중인 주문이 고른 도면(:data:`REWORK_KEYS`)이나 공정(:data:`REWORK_STEPS`).

    수정 제작 중이 아니거나 고른 기록이 없으면 빈 목록이다. ``sd`` 는 읽기만 한다.
    """
    production = sd.get("production") if isinstance(sd, dict) else None
    rework = production.get("rework") if isinstance(production, dict) else None
    picked = rework.get(name) if isinstance(rework, dict) and rework.get("active") else None
    return [value for value in picked if isinstance(value, str) and value] if isinstance(picked, list) else []


def production_steps_missing(sd: Any) -> list[dict[str, str]]:
    """아직 끝나지 않은 공정 ``[{key, label}]``. 공정 순서대로이고, 보기만 하는 엣지는 세지 않는다.

    공정 칸을 하나도 켜지 않은 주문은 공정 칸을 쓰지 않는 주문으로 보고 막지 않는다(빈 목록). 하나라도 켰으면 재단 · 조립 · 검수를
    모두 켜야 한다. 다시 할 공정을 골라 수정 제작 중인 주문은 칸이 모두 꺼져 있어도 막는다.
    """
    done = step_done_map(sd)
    if not any(done.get(key) for key in PRODUCTION_WORK_STEP_KEYS) and not rework_pick(sd, REWORK_STEPS):
        return []
    return [{"key": key, "label": label} for key, label in PRODUCTION_WORK_STEP_DEFS if not done.get(key)]


def production_complete_ready(sd: Any) -> bool:
    """공정 칸만 보고 [제작 완료]를 누를 수 있는지. 재단 · 조립 · 검수가 모두 켜졌거나 하나도 켜지 않았으면 참이다.

    도면 카드까지 보는 판정은 :func:`~foms.areas.production_base.service.part_progress.complete_ready` 다.
    """
    return not production_steps_missing(sd)


def production_complete_block_body(sd: Any) -> Optional[dict[str, Any]]:
    """공정 칸 때문에 [제작 완료]가 막히면 409 로 보낼 본문, 막히지 않으면 None. 글 끝에 남은 공정 이름을 붙인다.

    도면 카드를 쓰지 않은 주문의 본문이다. 화면과 API 는
    :func:`~foms.areas.production_base.service.part_progress.complete_block_body` 를 부른다.
    """
    missing = production_steps_missing(sd)
    if not missing:
        return None
    labels = " · ".join(m["label"] for m in missing)
    return {
        "success": False,
        "code": STEPS_INCOMPLETE_CODE,
        "message": f"{STEPS_INCOMPLETE_MESSAGE} (남은 공정: {labels})",
        "missing_steps": missing,
    }


def set_production_step(sd: dict[str, Any], key: str, done: bool, *, by_name: Optional[str],
                        at_iso: str, via: Optional[str] = None) -> list[dict[str, Any]]:
    """공정 칸 하나를 켜거나 끈다. ``sd`` 를 바로 고친다.

    Args:
        sd: 고칠 ``structured_data``. deepcopy 한 사본이어야 한다.
        key: 공정 key. :data:`PRODUCTION_STEP_KEYS` 안의 값인지는 부르는 쪽이 확인한다.
        done: 켤지.
        by_name: 켠 사람 이름. 끌 때는 쓰지 않고 비운다.
        at_iso: 켠 시각(UTC ISO 글). 끌 때는 쓰지 않고 비운다.
        via: 어디서 켰는지. 끄거나 None 이면 칸에서 지운다.

    Returns:
        ``sd`` 안에 든 공정 목록 그 자체.
    """
    steps = ensure_production_steps(sd)
    target = next((s for s in steps if isinstance(s, dict) and s.get("key") == key), None)
    if target is None:  # 저장된 목록에 없는 공정이면 칸을 새로 더한다
        target = _blank_step(key)
        steps.append(target)
    target["done"] = bool(done)
    target["at"] = at_iso if done else None
    target["by_name"] = by_name if done else None
    if done and via:
        target["via"] = via
    else:
        target.pop("via", None)
    return steps
