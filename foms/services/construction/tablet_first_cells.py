"""태블릿 가로 시공 첫 화면 줄 칸 계산(시각 · 구 · 포장 · 도면 · 생산 진행 · 단계 글) — ``tablet_first`` 에서 뗀 도우미.

값만 계산하고 쿼리는 없다. 밖에서는 계속 ``tablet_first`` 이름으로 부른다(거기서 다시 내보낸다).
"""
from __future__ import annotations

import re
from typing import Any

from foms.services.common.address_query import strip_sido
from foms.services.construction.drawing_glance import drawing_glance
from foms.services.construction_dashboard_display import DRAWING_WAIT_LABEL, DRAWING_WAIT_STAGE_CODES, WAIT_LABELS, wait_label_for_stage  # noqa: F401
from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.board_state_display import construction_display_stage
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.production_home_read_model import production_home_steps
from foms.services.shipment.packing_factory import packing_glance

PRODUCTION_STAGE_CODES: tuple[str, ...] = ("PRODUCTION", "생산")
#: 생산에 아직 안 넘어간 단계(접수 · 실측 · 도면 · 고객컨펌 — 정본 ``construction_dashboard_display.DRAWING_WAIT_STAGE_CODES``,
#: 상세 줄 DTO 와 같은 판정). 시공일이 잡혔으면 이 단계 집도 시공 탭에 "도면 대기"로 보인다(사장님 2026-12-17).
CONFIRM_STAGE_CODES: tuple[str, ...] = DRAWING_WAIT_STAGE_CODES
_CLOCK_RE = re.compile(r"(\d{1,2})\s*[:시]\s*(\d{0,2})")


def _time_fields(sd: dict, wish: bool = False) -> tuple[str, bool, tuple[int, int]]:
    """(보일 글, 계획값(흐림) 여부, 정렬 열쇠). 출고 시공시간 → 주문 오전 · 오후 · 종일 → 미정.

    ``wish`` 줄(협력사 희망일로 든 집 — 우리 시공일 없음)은 협력사가 적은 희망 시간만 읽고 늘 예정값(흐림)으로 본다.
    """
    if wish:
        intake = sd.get("partner_intake") if isinstance(sd.get("partner_intake"), dict) else {}
        req = intake.get("requested_construction") if isinstance(intake.get("requested_construction"), dict) else {}
        real, plan = "", str(req.get("time") or "").strip()
    else:
        real = str(((sd.get("shipment") or {}).get("construction_time")) or "").strip()
        plan = str((((sd.get("schedule") or {}).get("construction") or {}).get("time")) or "").strip()
    text = real or plan
    m = _CLOCK_RE.search(text)
    if m:
        hour = int(m.group(1)) + (12 if "오후" in text and int(m.group(1)) < 12 else 0)
        key = (0, hour * 60 + int(m.group(2) or 0))
    else:
        key = next(((rank, 0) for rank, word in ((1, "오전"), (2, "오후"), (3, "종일")) if word in text),
                   (4, 0) if text else (5, 0))
    return (text or "시간 미정"), bool(plan and not real), key


def _district_split(address: str) -> tuple[str, str]:
    """(구 이름, 나머지 주소). 시 · 도를 뗀 뒤 ``…시 …구`` 면 구, 아니면 첫 낱말이 구 · 시 · 군일 때 그것."""
    tokens = strip_sido(address or "").split()
    if not tokens:
        return "", ""
    if len(tokens) >= 2 and tokens[0].endswith("시") and tokens[1].endswith("구"):
        return tokens[1], " ".join([tokens[0]] + tokens[2:])
    if tokens[0].endswith(("구", "시", "군")):
        return tokens[0], " ".join(tokens[1:])
    return "", " ".join(tokens)


def _packing_fields(sd: dict) -> tuple[str, str]:
    """(글, 상태) — 상태 = departed · packing · none."""
    packing = (sd.get("shipment") or {}).get("packing")
    if not isinstance(packing, dict):
        return "포장 전", "none"
    departed = str(packing.get("departed_at") or "")
    if departed:
        # 한국 시각으로(패킹 API 는 UTC +00:00 으로 적는다 — 예전엔 글자를 그대로 잘라 14:48 이 05:48 로 보였다).
        # 시간대 없는 옛 값은 한국 시각으로 본다(패킹 시트 머리 JS 의 new Date() 가 기기 시각 = 한국으로 읽는 것과 같게).
        hm = format_datetime_kst(departed, "%H:%M", assume_utc_if_naive=False) if len(departed) >= 16 else None
        return (f"출발 {hm}" if hm else "출발"), "departed"
    glance = packing_glance(sd)  # 2공장 장이 섞인 주문 — "포장 1공장 3/3 · 2공장 0/2"(설계서 2026-11-23 '승인 때 고친 것' 6)
    if glance is not None:
        # 공장 둘로 나뉜 글은 상태 split — 좁은 칸에서 말줄임 대신 두 줄(foms-packing-factory.css 의 .is-split)
        return f"포장 {glance['text']}", ("split" if glance["groups"] > 1 else "packing")
    items = [it for it in (packing.get("items") or []) if isinstance(it, dict)]
    if not items:
        return "포장 전", "none"
    done = sum(1 for it in items if it.get("checked"))
    return f"포장 {done}/{len(items)}", "packing"


def _drawing_fields(sd: dict) -> tuple[str, bool, bool]:
    """(글, 없음 여부, 최근 바로 반영 여부) — ``최종 도면 3장 · 12/15`` · ``도면 바뀜 · 12/15`` · ``최종 도면 없음``(``drawing_glance``)."""
    glance = drawing_glance(sd)
    return glance["text"], glance["missing"], glance["changed"]


def production_progress(sd: dict) -> dict | None:
    """생산 공정 진행(D43 a53) — 기록(``production.steps`` 의 4칸 열쇠)이 하나도 없으면 None(0/4 라고 말하지 않는다).

    Returns:
        {'done': 끝난 칸 수, 'total': 4, 'last': 순서상 가장 뒤의 끝난 칸 이름('' = 없음)} 또는 None.
    """
    prod = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    raw = prod.get("steps") if isinstance(prod.get("steps"), list) else []
    steps = production_home_steps(sd, mark_now=False)
    keys = {s["key"] for s in steps}
    if not any(isinstance(it, dict) and it.get("key") in keys for it in raw):
        return None
    done = [s for s in steps if s["done"]]
    return {"done": len(done), "total": len(steps), "last": done[-1]["label"] if done else ""}


def production_note(sd: dict) -> str:
    """상세 가운데 안내 — ``아직 생산 중이에요 · 조립까지 끝남``(끝난 칸이 없거나 기록이 없으면 앞말만)."""
    prog = production_progress(sd)
    return f"아직 생산 중이에요 · {prog['last']}까지 끝남" if prog and prog["last"] else "아직 생산 중이에요"


def _stage_label(order: Any, sd: dict) -> str:
    if row_is_as(order):
        return "AS 방문"
    if str(getattr(order, "erp_stage_code", "") or "").strip().upper() in PRODUCTION_STAGE_CODES:
        return "생산중"
    wait = wait_label_for_stage(getattr(order, "erp_stage_code", ""))
    if wait:
        return wait
    return construction_display_stage(order, sd) or ""


def _ship_cell(stage: str, sd: dict) -> tuple[str, str]:
    """출고 칸(글, 상태) — AS 방문 집은 '-'(포장 자료 없음), 생산 단계는 '생산 n/4'(기록 없으면 '생산중'),
    생산에 아직 안 넘어간 단계(접수 · 실측 · 도면 · 고객컨펌)의 집은 '실측 대기' · '도면 대기', 그 밖은 포장."""
    if stage == "AS 방문":
        return "-", "none"
    if stage == "생산중":
        prog = production_progress(sd)
        return (f"생산 {prog['done']}/{prog['total']}" if prog else "생산중"), "production"
    if stage in WAIT_LABELS:
        return stage, "drawwait"  # 아직 공장에 안 넘어간 집 — 포장 자료가 없다
    return _packing_fields(sd)
