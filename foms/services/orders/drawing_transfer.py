"""도면 전달(transfer) source helper (WIZ-TRANSFER-01) — 순수 계산·``commit=False``.

이 모듈은 도면 전달의 **순수 소스**만 정본화한다:

- ``materialize_pending_snapshot`` : 현재 마법사 pending 상태
  (``structured_data['drawing_wizard']['pending']``)를 전달용 스냅샷 목록으로 materialize.
- ``materialize_transfer_attachments`` : 전달 대상 파일 참조를 **도면 key 경로로 필터**해
  ``drawing_current_files`` 엔트리로 materialize.

**계약(엄격)**: 어떤 helper 도 DB 세션에 ``commit``/``flush`` 하지 않고, 버전(version)
bump·이벤트(event) 기록·SIDEFX outbox enqueue 를 하지 않는다. 트랜잭션 조립(commit·
event·outbox)은 STATE-DRAWING-01 이 담당한다. 따라서 helper 는 db 세션을 인자로 받지
않으며 순수 계산 결과만 반환한다.

**도면 필터**(``project_construction_card_drawing_current_files_leak`` 함정 차단): 전달 대상
첨부는 반드시 해당 주문의 도면 key 경로(``orders/<id>/drawing_wizard/`` ·
``orders/<id>/drawing/`` · ``orders/<id>/drawing_gateway/`` 접두)만 통과시킨다. 실측
(``orders/<id>/measurement/`` 등)·일반 첨부 key 는 유출을 막기 위해 제외한다. 위저드 도면은
DB OrderAttachment 없이 R2-only 로 존재하므로 category(DB) 가 아니라 **key 경로**로 판정한다.

**asset-raw same-origin 규칙**: view/download URL 은 앱 same-origin 경로
(``/api/files/view/<key>`` · ``/api/files/download/<key>``)로만 만든다(운영 R2 presigned
교차출처 redirect 금지 — html2canvas 캡처 오염 방지 규약과 동일).
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Collection

from foms.services.orders.state_axes import read_main_stage

#: 도면팀이 보내면 영업 고객컨펌 완료 없이 바로 최종 도면이 되는 주문 단계(바로 반영).
#: 2026-10-27 사용자 결정 — 생산·시공 중 도면 핫픽스는 도면팀이 고친 대로 바로 쓴다.
#: 도면·고객컨펌 단계는 지금처럼 영업 확정을 거친다.
DRAWING_HOTFIX_STAGES = frozenset({"PRODUCTION", "CONSTRUCTION"})

#: 마법사 시트 id 로 받아 줄 모양. 클라이언트가 보낸 값도 섞이므로 저장 전에 거른다.
_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

#: 마법사 산출물(시트 PNG) key 의 경로 조각 — sheet_id 없는 옛 엔트리의 시트 추정에 쓴다.
_WIZARD_EXPORT_SEGMENT = "/drawing_wizard/exports/"


def is_drawing_hotfix_stage(order: Any) -> bool:
    """주문이 도면 바로 반영 단계(생산·시공)인가 — 전달 API 와 작업실 화면이 같은 답을 쓴다."""
    return (read_main_stage(order) or "") in DRAWING_HOTFIX_STAGES


#: [저장] 때 남기는 시트 그림 지문 모양(save-status.js tagSig — 'v2:…'). 대기함 → 전달본으로 옮겨 적는다.
_SHEET_SIG_RE = re.compile(r"^v\d{1,2}:[0-9a-z.]{1,32}$")


def clean_sheet_sig(value: Any) -> str:
    """시트 그림 지문을 검증해 돌려준다(모양이 다르면 빈 문자열).

    다시 연 마법사가 "전달본이 지금 시트와 같은가"를 가리는 기준일 뿐이라 틀리면 거절하지 않고 버린다
    (설계서 ``docs/specs/2026-11-06-wizard-send-stale-sheets_SPEC.md`` §2.1).
    """
    text = str(value or "").strip()
    return text if _SHEET_SIG_RE.match(text) else ""


def clean_sheet_id(value: Any) -> str:
    """도면 파일 엔트리의 ``sheet_id`` 를 검증해 돌려준다(모양이 다르면 빈 문자열)."""
    text = str(value or "").strip()
    return text if _SHEET_ID_RE.match(text) else ""


def _wizard_sheet_ids(structured_data: Any) -> list[str]:
    """``drawing_wizard.sheets`` 의 시트 id 목록(순서 유지, 모양이 다른 항목은 건너뜀)."""
    sd = structured_data if isinstance(structured_data, dict) else {}
    dw = sd.get("drawing_wizard")
    sheets = dw.get("sheets") if isinstance(dw, dict) else None
    out: list[str] = []
    for sheet in sheets if isinstance(sheets, list) else []:
        sid = clean_sheet_id(sheet.get("id")) if isinstance(sheet, dict) else ""
        if sid and sid not in out:
            out.append(sid)
    return out


def order_by_wizard_sheets(new_files: list, structured_data: Any) -> list:
    """이번 전달 파일 중 마법사 시트 파일을 마법사 시트 순서(도면 장 번호)로 줄 세운다(순수 계산).

    전달 목록은 [저장] 순서로 쌓여 도면 장에 찍힌 번호(마법사 1장·2장)와 ERP 번호가 뒤집혔다
    (2026-10-12 주문 5600: 1장 보테가 슬라이딩이 ERP 2번). 시트 파일이 차지한 자리 안에서만
    순서를 바꾸고, 시트가 없는 파일(직접 올린 파일)은 제자리에 둔다. 이미 전달된 도면의 번호는
    건드리지 않는다 — 옛 수정요청·알림의 번호가 다른 도면을 가리키게 된다.
    """
    rank = {sid: i for i, sid in enumerate(_wizard_sheet_ids(structured_data))}
    files = list(new_files or [])
    slots = [
        i for i, f in enumerate(files)
        if isinstance(f, dict) and clean_sheet_id(f.get("sheet_id")) in rank
    ]
    ordered = sorted(
        (files[i] for i in slots),
        key=lambda f: rank[clean_sheet_id(f.get("sheet_id"))],
    )
    for i, f in zip(slots, ordered):
        files[i] = f
    return files


def _entry_sheet(entry: Any, sole_sheet: str) -> str:
    """전달본 엔트리의 마법사 시트 id(모르면 빈 문자열).

    ``sheet_id`` 가 없는 옛 엔트리(2026-10-04 이전 전달)는 마법사 시트가 정확히 1개(``sole_sheet``)이고
    key 가 마법사 산출물 경로일 때만 그 시트로 본다. 그 밖(직접 올린 파일)은 추정하지 않는다.
    """
    if not isinstance(entry, dict):
        return ""
    sid = clean_sheet_id(entry.get("sheet_id"))
    if sid:
        return sid
    key = str(entry.get("key") or "")
    return sole_sheet if sole_sheet and _WIZARD_EXPORT_SEGMENT in key else ""


def sends_only_other_sheets(old_files: Any, new_files: Any, structured_data: Any) -> bool:
    """현재 도면이 살아 있는 시트 S 의 한 장이고, 이번 파일이 모두 S 가 아닌 시트의 도면인가(순수 계산).

    생산·시공 단계에서 방식 없이 보내면 한 장뿐인 최종 도면을 바꾼다(2026-10-27 결정 3). 그 규칙이 다른
    시트(다른 제품) 도면까지 지우지 않게 가르는 조건이다 — 참이면 호출측은 바꾸지 않고 더한다
    (설계서 2026-11-20-multi-item-split-schedule §7.2 · M19). 가를 수 있는 것은 "다른 제품"이 아니라
    "다른 시트"다. 시트 신원을 모르면 거짓이다: 현재 도면이 직접 올린 파일이거나 지운 시트의 판일 때,
    이번 파일에 ``sheet_id`` 없는 파일(직접 올린 파일)이 하나라도 섞였을 때.

    Args:
        old_files: 현재 ``drawing_current_files``.
        new_files: 이번에 보낼 파일(``sheet_id`` 를 가진 dict 목록 — 전달 파일 · 전달 대기 시트).
        structured_data: 주문 ``structured_data``(마법사 시트 목록을 읽는다).

    Returns:
        한 장을 그대로 두고 더해도 되는 것이 증명되면 True.
    """
    old = list(old_files or [])
    new = list(new_files or [])
    if len(old) != 1 or not new:
        return False
    sheets = _wizard_sheet_ids(structured_data)
    current = _entry_sheet(old[0], sheets[0] if len(sheets) == 1 else "")
    if not current or current not in sheets:
        return False
    return all(
        isinstance(f, dict) and clean_sheet_id(f.get("sheet_id")) not in ("", current)
        for f in new
    )


def replace_same_sheet_files(
    old_files: list, new_files: list, structured_data: Any, kept: Collection[str] = (),
) -> tuple[list[dict], list[dict], list[int]]:
    """새 파일 중 마법사 시트가 같은 옛 엔트리를 **그 자리에서** 바꾼다(순수 계산).

    도면팀이 마지막에 저장·전달한 판이 시트(제품)별 1순위다(2026-10-04 사용자 결정, 주문
    5407: 영업 고객컨펌 완료 뒤 같은 시트 2판을 APPEND 로 보내 1판·2판이 함께 남았다). 상태와
    상관없이 같다. 다른 시트 도면은 건드리지 않는다 — 주문 전체 교체는 제품이 여럿인 주문에서
    고치지 않은 도면까지 지운다.

    옛 엔트리의 시트는 ``sheet_id`` 로 판정한다. ``sheet_id`` 가 없는 옛 엔트리(2026-10-04
    이전 전달)는 마법사 시트가 정확히 1개이고 key 가 마법사 산출물 경로일 때만 그 시트로 본다.
    같은 시트 옛 엔트리가 여럿이면(예전 APPEND 누적) 첫 자리에 새 판을 넣고 나머지는 뺀다.
    ``sheet_id`` 가 지금 마법사 시트 목록에 없는 옛 엔트리(지운 시트)도 뺀다(2026-11-09 주문 5896).

    Args:
        old_files: 현재 ``drawing_current_files``.
        new_files: 이번 전달 파일(``materialize_transfer_attachments`` 결과).
        structured_data: 주문 ``structured_data``(마법사 시트 목록을 읽는다).
        kept: 사람이 이번에 바꾸겠다고 고른 옛 도면 key. 빠질 도면이어도 그 자리를 남긴다(부르는 쪽이 새 도면을 놓는다).

    Returns:
        ``(base_files, rest_new_files, replaced_numbers)`` — 시트 교체를 마친 목록, 시트로
        자리를 찾지 못한 새 파일(호출측이 기존 mode 규칙으로 처리), 바뀐 옛 엔트리의 1-기준
        번호(오름차순).
    """
    sheets = _wizard_sheet_ids(structured_data)
    sole_sheet = sheets[0] if len(sheets) == 1 else ""

    old_sheets = [_entry_sheet(f, sole_sheet) for f in old_files]
    slot_new: dict[int, dict] = {}
    # 마법사에서 지운 시트의 옛 판은 뺀다(2026-11-09 주문 5896: "침대 수납장" 시트를 지우고
    # "침대 수납장 2" 를 새로 만들어 다시 보냈더니 지운 시트의 11-02 판이 남아 3장이 됐다).
    # 시트 신원이 있는 엔트리만 — sheet_id 없는 판(직접 올린 파일·옛 판)과 시트 목록이 빈
    # 주문은 건드리지 않는다.
    live = set(sheets)
    dropped: set[int] = {
        i for i, f in enumerate(old_files)
        if live and isinstance(f, dict)
        and clean_sheet_id(f.get("sheet_id")) and clean_sheet_id(f.get("sheet_id")) not in live
    }
    rest: list[dict] = []
    for nf in new_files:
        sid = clean_sheet_id((nf or {}).get("sheet_id"))
        positions = [
            i for i, s in enumerate(old_sheets)
            if sid and s == sid and i not in slot_new and i not in dropped
        ]
        if not positions:
            rest.append(nf)
            continue
        slot_new[positions[0]] = nf
        dropped.update(positions[1:])

    dropped -= {i for i, f in enumerate(old_files) if isinstance(f, dict) and f.get("key") in kept}
    base: list[dict] = []
    for i, entry in enumerate(old_files):
        if i in dropped:
            continue
        base.append(slot_new.get(i, entry))
    replaced = sorted(i + 1 for i in (set(slot_new) | dropped))
    return base, rest, replaced


def _normalize_structured_data(order: Any) -> dict:
    """order.structured_data 를 dict 로 정규화한다(읽기 전용·deepcopy 로 원본 격리).

    :param order: ``structured_data`` 속성을 갖는 주문 객체.
    :returns: dict(문자열이면 json 파싱, 실패·None 이면 ``{}``). 원본은 변경하지 않는다.
    """
    raw = getattr(order, "structured_data", None)
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return {}
    return {}


def materialize_pending_snapshot(order: Any) -> list[dict]:
    """마법사 pending 을 전달용 스냅샷 목록으로 materialize 한다(순수·DB write 0).

    ``structured_data['drawing_wizard']['pending']`` (dict, sheet_id→entry)을 삽입 순서대로
    ``[{sheet_id, key, filename, at, sheet_name}]`` 로 변환한다. key 가 비었거나 항목이 dict
    가 아니면 방어적으로 건너뛴다. 원본 structured_data 는 변경하지 않으며 세션에 아무것도
    commit/flush 하지 않는다.

    :param order: ``structured_data`` 를 갖는 주문 객체.
    :returns: pending 스냅샷 목록(비어 있으면 ``[]``).
    """
    sd = _normalize_structured_data(order)
    dw = sd.get("drawing_wizard") if isinstance(sd, dict) else None
    pending = dw.get("pending") if isinstance(dw, dict) else None
    snapshot: list[dict] = []
    if not isinstance(pending, dict):
        return snapshot
    for sheet_id, entry in pending.items():
        if not isinstance(entry, dict):
            continue
        key = (entry.get("key") or "").strip()
        if not key:
            continue
        snapshot.append({
            "sheet_id": sheet_id,
            "key": key,
            "filename": entry.get("filename") or key.rsplit("/", 1)[-1],
            "at": entry.get("at") or "",
            "sheet_name": entry.get("sheet_name") or sheet_id,
            "sig": clean_sheet_sig(entry.get("sig")),
        })
    return snapshot


def _is_drawing_key(order_id: int, key: str) -> bool:
    """key 가 해당 주문의 도면 경로인지 판정한다(실측/일반 첨부 유출 차단).

    도면 경로 = ``orders/<id>/drawing_wizard/`` · ``orders/<id>/drawing/`` ·
    ``orders/<id>/drawing_gateway/`` 접두. traversal(``..``)·절대경로(선행 ``/``)는 거부한다.
    """
    if not key or key.startswith("/") or ".." in key:
        return False
    prefixes = (
        f"orders/{order_id}/drawing_wizard/",
        f"orders/{order_id}/drawing_gateway/",
        f"orders/{order_id}/drawing/",
    )
    return key.startswith(prefixes)


def materialize_transfer_attachments(order_id: int, files: Any) -> list[dict]:
    """전달 대상 파일 참조를 도면 key 로 필터해 ``drawing_current_files`` 엔트리로 materialize.

    입력 각 항목 ``{key, filename?, sheet_id?}`` 중 **도면 key 경로**(``_is_drawing_key``)만
    통과시켜 ``{key, filename, view_url, download_url[, sheet_id]}`` 로 materialize 한다. 실측/일반/타 주문 첨부
    key 는 유출을 막기 위해 제외한다(construction_card drawing_current_files leak 함정).
    URL 은 same-origin(``/api/files/...``)으로만 만든다. DB 조회·commit/flush·version·event·
    outbox 없이 순수 계산만 한다.

    :param order_id: 대상 주문 id(도면 key 경로 격리 검증에 사용).
    :param files: ``[{key, filename?}]`` 후보 목록(dict 아닌 항목은 건너뜀).
    :returns: 도면 전달용 첨부 엔트리 목록(순서 유지, 비어 있으면 ``[]``).
    """
    out: list[dict] = []
    if not isinstance(files, (list, tuple)):
        return out
    for f in files:
        if not isinstance(f, dict):
            continue
        key = (f.get("key") or "").strip()
        if not _is_drawing_key(order_id, key):
            continue
        filename = (f.get("filename") or key.rsplit("/", 1)[-1]).strip()
        entry = {
            "key": key,
            "filename": filename,
            "view_url": f"/api/files/view/{key}",
            "download_url": f"/api/files/download/{key}",
        }
        # 마법사 시트 신원 — 다음 전달에서 같은 시트 옛 판을 찾는 축(replace_same_sheet_files).
        sheet_id = clean_sheet_id(f.get("sheet_id"))
        if sheet_id:
            entry["sheet_id"] = sheet_id
            # [저장] 때 그림 지문 — 다시 연 마법사가 이 전달본이 지금 시트와 같은지 가린다(2026-11-06 설계서 §2.1).
            sig = clean_sheet_sig(f.get("sig"))
            if sig:
                entry["sig"] = sig
        out.append(entry)
    return out
