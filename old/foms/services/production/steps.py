"""주문 공정 칸(``structured_data.production.steps``) 정의와 칸 하나 바꾸기 — 한 곳 규칙.

지금 공정 API(``POST /api/orders/<id>/production/steps``)와 파트 카드 동기화(설계서 §15.5 — 표시 API ·
도면 쓰기 셋)가 **같은 함수**로 칸을 바꾼다(복사 금지). 모두 순수 계산이다 — DB · commit · 이벤트 없이 호출자가
deepcopy 한 ``structured_data`` dict 만 제자리에서 고친다(재대입 · ``flag_modified`` 는 호출자 몫).

[제작 완료]를 누를 수 있는지(검수까지 끝남)의 **칸 규칙**은 여기 :func:`production_complete_ready` 다(2026-11-21).
2026-11-23(설계서 production-self-claim-and-factory2 §4-3)부터 화면 · 서버가 부르는 판정은
:func:`foms.services.production.part_progress.complete_ready` · ``complete_block_body`` 다 — 카드를 쓴 주문은 표시 줄로
보고, 카드를 안 쓴 주문은 이 모듈의 두 함수를 그대로 부른다(같은 글 · 같은 꼴). 이 모듈은 표시 줄을 모른다(순환 없음).

칸 모양: ``{key, label, done, at, by_name[, via]}`` — ``at`` = 켠 때(UTC iso), ``by_name`` = 켠 사람 이름, ``via`` = 누가
켰나(``'sheet'`` 사람 · ``'part_marks'`` 카드 동기화, 3판 전 옛 칸은 없음). 끄면 ``at`` · ``by_name`` 은 None, ``via`` 는 지운다.
"""

from __future__ import annotations

from typing import Any, Optional

#: 생산 공정 기본 4단계(cut/edge/assemble/inspect). 최초 쓰기 때 서버가 만든다.
#: 도장(paint)은 우리 공장에 없어 2026-11-09 뺐다(사용자 결정 D15). 옛 주문의 저장 목록에 남은 paint 는
#: 읽을 때 :func:`normalize_production_steps` 가 걸러 낸다 — 저장 데이터·run 스냅샷은 손대지 않는다(감사 비교 보존).
PRODUCTION_STEP_DEFS: tuple[tuple[str, str], ...] = (
    ("cut", "재단"),
    ("edge", "엣지"),
    ("assemble", "조립"),
    ("inspect", "검수"),
)
PRODUCTION_STEP_KEYS = frozenset(k for k, _ in PRODUCTION_STEP_DEFS)
PRODUCTION_STEP_LABELS: dict[str, str] = dict(PRODUCTION_STEP_DEFS)
#: 보기만 하는 공정(사장님 2026-12-10 "엣지 과정은 필요가 없다 — 화면에 보여주기만, 단추 없애고 보기만") — 칸 · 카드 · 색 이름표는
#: 화면에 남지만 단추가 없고, 검수 앞 조건 · 제작 완료 · 남은 공정 · 늦음 자리 · 공장 완료 어디에서도 세지 않는다.
#: 저장된 칸 · 표시 줄은 지우지 않는다(옛 기록 그대로, 읽을 때 안 센다).
VIEW_ONLY_STEP_KEYS: frozenset[str] = frozenset({"edge"})
#: 일을 막는 공정(정의 순서) — 끝나야 다음으로 가는 공정. 막는 규칙은 모두 이것만 본다.
PRODUCTION_WORK_STEP_DEFS: tuple[tuple[str, str], ...] = tuple(
    (k, label) for k, label in PRODUCTION_STEP_DEFS if k not in VIEW_ONLY_STEP_KEYS)
PRODUCTION_WORK_STEP_KEYS: tuple[str, ...] = tuple(k for k, _ in PRODUCTION_WORK_STEP_DEFS)


def _blank_step(key: str) -> dict[str, Any]:
    return {"key": key, "label": PRODUCTION_STEP_LABELS[key], "done": False, "at": None, "by_name": None}


def normalize_production_steps(raw: Any) -> list[dict[str, Any]]:
    """저장된 공정 목록 → 화면·API 가 보는 목록. 정의에 없는 key(옛 도장)는 빼고, 빠진 단계는 미완으로 채운다.

    저장 목록은 바꾸지 않는다(새 리스트). 정의 순서(재단·엣지·조립·검수)로 돌려준다.
    """
    by_key: dict[str, dict[str, Any]] = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and item.get("key") in PRODUCTION_STEP_KEYS:
            by_key.setdefault(str(item["key"]), item)
    return [by_key.get(key) or _blank_step(key) for key, _ in PRODUCTION_STEP_DEFS]


def ensure_production_steps(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """sd['production']['steps'] 를 보장한다(없으면 기본 4단계 미체크로 생성) 후 반환.

    :param sd: 수정 대상 structured_data (deepcopy 된 사본이어야 한다).
    :return: 공정 스텝 리스트(sd 내부 참조와 동일 객체).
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
    """지금 공정 칸 켜짐 여부(정의 4칸, 저장 안 된 칸 = 꺼짐). sd 는 읽기만 한다."""
    production = sd.get("production") if isinstance(sd, dict) else None
    raw = production.get("steps") if isinstance(production, dict) else None
    return {str(s["key"]): bool(s.get("done")) for s in normalize_production_steps(raw)}


# --- [제작 완료] 막기(사용자 결정 2026-11-21 "검수까지 끝나기 전엔 막는다 — 서버도 막기, 모든 화면 같은 규칙") ---
# 공정 칸을 하나도 안 켠 주문은 이 규칙 밖이다(11-21 사용자 "공정 칸을 쓴 주문만 막기" — :func:`production_steps_missing`).
# "검수까지 끝남" = 공정 4칸(재단 · 엣지 · 조립 · 검수)이 모두 켜짐 — 첫 화면 큰 글자 '검수 완료'(:data:`PRODUCTION_FINISHED_STAGE`,
# ``production_home_read_model.production_home_stage``)과 작업 시트 '4/4' 와 같은 뜻이다. 칸이 아예 없는 옛 주문은
# 4칸 모두 꺼짐으로 읽는다(:func:`normalize_production_steps`). 옛 주문에 남은 도장(paint)은 보지 않는다(D15).
# 제작 완료 API · 일반 단계 쓰기(생산 → 시공) · 작업 시트 단추 · 공정 체크 응답이 모두
# :func:`foms.services.production.part_progress.complete_ready` 하나로 판정하고, 카드를 안 쓴 주문은 그 함수가 이 모듈의
# 칸 규칙(:func:`production_steps_missing` · :func:`production_complete_block_body`)을 그대로 쓴다(복사 금지 —
# ``tests/domains/test_production_complete_requires_inspect.py`` 가 위치를 고정, 2026-11-23 §4-3).

#: 첫 화면 큰 글자 — 공정 4칸이 모두 켜진 제작 중 주문(사장님 2026-11-25 "모두 '완료'로 맞추기" — 옛 '검수 끝', 설계서
#: 2026-11-25-production-multi-holder §8-2 40). 만드는 곳(``production_home_read_model.production_home_stage``)과 글자 그대로
#: 견주는 곳(같은 파일 공정 줄 셈 · ``production_home_days`` 막대 색 · ``late_rule`` 늦음 자리 · 날짜 줄 · PC 줄 매크로 — 템플릿 전역
#: ``PRODUCTION_FINISHED_STAGE``)이 모두 이 상수 하나를 쓴다(하나라도 빠지면 제작 완료 색 · 늦음 판정이 조용히 틀린다).
PRODUCTION_FINISHED_STAGE = "검수 완료"

#: 막힘 코드 — 관리자 강제 진행 게이트 코드(``admin_override.GATE_STEPS_INCOMPLETE``) · 화면 재시도 목록과 같은 글자.
STEPS_INCOMPLETE_CODE = "STEPS_INCOMPLETE"
#: 막힘 글(서버 거절) — 작업 시트 회색 단추 글 "검수까지 끝나면 눌러요" 와 같은 말.
STEPS_INCOMPLETE_MESSAGE = "검수까지 끝나야 제작 완료할 수 있어요."

#: 공정 칸 ``via`` — 사람이 작업 시트 · 내 공정 · PC 에서 체크 / 파트 카드 동기화가 체크.
STEP_VIA_SHEET = "sheet"
STEP_VIA_PART_MARKS = "part_marks"


#: 수정 제작 회차 기록(``production.rework``)의 고른 것 칸 — 다시 만들 도면 key 들 · 다시 할 공정 key 들(설계서 2026-11-28 흐름 셋 §2-3).
REWORK_KEYS = "keys"
REWORK_STEPS = "steps"


def rework_pick(sd: Any, name: str) -> list[str]:
    """수정 제작 **중**인 주문이 고른 것(:data:`REWORK_KEYS` · :data:`REWORK_STEPS`) — 수정 제작 중이 아니거나 고른 것이 없는 옛 기록은
    빈 목록(지금 판정 그대로). 제작 완료가 ``rework.active`` 를 끄면 같이 꺼진다. sd 는 읽기만 한다(쿼리 0)."""
    production = sd.get("production") if isinstance(sd, dict) else None
    rework = production.get("rework") if isinstance(production, dict) else None
    picked = rework.get(name) if isinstance(rework, dict) and rework.get("active") else None
    return [value for value in picked if isinstance(value, str) and value] if isinstance(picked, list) else []


def production_steps_missing(sd: Any) -> list[dict[str, str]]:
    """아직 안 끝난 공정 칸(정의 순서) — ``[{key, label}]``. sd 는 읽기만 한다.

    **공정 칸을 하나도 안 켠 주문은 막지 않는다(빈 목록)** — 사용자 결정 2026-11-21 "공정 칸을 쓴 주문만 막기".
    운영 생산팀이 아직 공정 칸을 안 쓴다(11-12 실측: 생산 중 4집 모두 기록 없음). 한 칸이라도 켜면 그 주문은
    일을 막는 칸(:data:`PRODUCTION_WORK_STEP_DEFS` — 보기만 하는 엣지는 빼고)을 다 켜야 완료된다. 칸을 모두 다시 끄면 안 쓴 주문으로 돌아간다.

    다시 할 공정을 골라 수정 제작 중인 주문(:func:`rework_pick` — 사장님 2026-11-28 "다시 할 칸 고르기")은 이 예외를 쓰지 않는다 —
    넷을 다 골라 넷이 다 꺼진 주문도 넷을 다시 완료해야 한다.
    """
    done = step_done_map(sd)
    if not any(done.get(key) for key in PRODUCTION_WORK_STEP_KEYS) and not rework_pick(sd, REWORK_STEPS):
        return []
    return [{"key": key, "label": label} for key, label in PRODUCTION_WORK_STEP_DEFS if not done.get(key)]


def production_complete_ready(sd: Any) -> bool:
    """[제작 완료]를 누를 수 있는지 — 칸 규칙(검수까지 공정 4칸 모두, 칸을 하나도 안 켰으면 참).

    화면 · 서버는 :func:`foms.services.production.part_progress.complete_ready` 를 부른다(카드를 안 쓴 주문이면 이 함수).
    """
    return not production_steps_missing(sd)


def production_complete_block_body(sd: Any) -> Optional[dict[str, Any]]:
    """칸 규칙으로 막히면 거절 본문(409 로 보낼 것), 되면 None — 카드를 안 쓴 주문의 글.

    모양은 같은 라우트의 다른 업무 게이트(``QUEST_INCOMPLETE`` 의 ``missing_teams``)와 같다 —
    ``{success: False, code, message, missing_steps}``. 글에 남은 공정 이름을 붙인다. 화면 · 서버는
    :func:`foms.services.production.part_progress.complete_block_body` 를 부른다.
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
    """공정 칸 하나를 켜거나 끈다(제자리) — 지금 공정 API 와 파트 카드 동기화가 같이 쓴다.

    Args:
        sd: 수정 대상 structured_data(deepcopy 된 사본).
        key: 공정 key(:data:`PRODUCTION_STEP_KEYS` 안 — 호출자가 검증).
        done: 켬 여부.
        by_name: 켤 때 남길 이름(끌 때는 무시하고 None).
        at_iso: 켤 때 남길 때(UTC iso, 끌 때는 무시하고 None).
        via: 켤 때 남길 표지(:data:`STEP_VIA_SHEET` · :data:`STEP_VIA_PART_MARKS`). 끄거나 None 이면 칸에서 지운다.

    Returns:
        공정 목록(sd 안 참조와 같은 객체).
    """
    steps = ensure_production_steps(sd)
    target = next((s for s in steps if isinstance(s, dict) and s.get("key") == key), None)
    if target is None:  # 옛 목록에 그 단계가 없으면 미완으로 더한다(정의에 있는 key 만 여기 온다)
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
