"""도면 전달 기록의 규칙."""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Collection

from foms.services.orders.state_axes import read_main_stage

#: 도면팀이 보내면 영업 고객컨펌 완료 없이 바로 최종 도면이 되는 주문 단계(바로 반영).
#: 생산 · 시공 중에 급히 고친 도면은 도면팀이 고친 대로 바로 쓴다.
#: 도면·고객컨펌 단계는 지금처럼 영업 확정을 거친다.
DRAWING_HOTFIX_STAGES = frozenset({"PRODUCTION", "CONSTRUCTION"})

#: 마법사 시트 id 로 받아 줄 모양. 클라이언트가 보낸 값도 섞이므로 저장 전에 거른다.
_SHEET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

#: 마법사가 만든 시트 그림 key 에 드는 경로 조각. ``sheet_id`` 가 없는 옛 항목의 시트를 짐작할 때 쓴다.
_WIZARD_EXPORT_SEGMENT = "/drawing_wizard/exports/"


def is_drawing_hotfix_stage(order: Any) -> bool:
    """주문이 도면 바로 반영 단계(생산 · 시공)인지 본다. 전달 API 와 작업실 화면이 같은 답을 쓴다."""
    return (read_main_stage(order) or "") in DRAWING_HOTFIX_STAGES


#: [저장] 때 남기는 시트 그림 지문의 꼴(save-status.js 의 tagSig, 'v2:…'). 대기함에서 전달본으로 옮겨 적는다.
_SHEET_SIG_RE = re.compile(r"^v\d{1,2}:[0-9a-z.]{1,32}$")


def clean_sheet_sig(value: Any) -> str:
    """시트 그림 지문을 검증해 돌려준다(모양이 다르면 빈 문자열).

    다시 연 마법사가 "전달본이 지금 시트와 같은가"를 가리는 기준일 뿐이라 틀리면 거절하지 않고 버린다.
    """
    text = str(value or "").strip()
    return text if _SHEET_SIG_RE.match(text) else ""


def clean_sheet_id(value: Any) -> str:
    """도면 파일 엔트리의 ``sheet_id`` 를 검증해 돌려준다(모양이 다르면 빈 문자열)."""
    text = str(value or "").strip()
    return text if _SHEET_ID_RE.match(text) else ""


def _wizard_sheet_ids(structured_data: Any) -> list[str]:
    """``drawing_wizard.sheets`` 의 시트 id 목록(차례를 지키고, 꼴이 다른 항목은 건너뛴다)."""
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
    """이번에 전달하는 파일 가운데 마법사 시트 파일을 시트 차례(도면 장 번호)대로 줄 세운다(계산만 한다).

    전달 목록은 [저장]한 차례로 쌓여서, 도면 장에 찍힌 번호(마법사 1장 · 2장)와 ERP 번호가 뒤집혔다.
    시트 파일이 차지한 자리 안에서만 차례를 바꾸고, 시트가 없는 파일(직접 올린 파일)은 제자리에 둔다.
    이미 전달한 도면의 번호는 건드리지 않는다. 바꾸면 옛 수정 요청과 알림의 번호가 다른 도면을 가리키게 된다.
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
    """전달본 항목의 마법사 시트 id 를 돌려준다(모르면 빈 글자).

    ``sheet_id`` 가 없는 옛 항목(예전 전달)은 마법사 시트가 딱 하나(``sole_sheet``)이고
    key 가 마법사가 만든 파일 경로일 때만 그 시트로 본다. 그 밖(직접 올린 파일)은 짐작하지 않는다.
    """
    if not isinstance(entry, dict):
        return ""
    sid = clean_sheet_id(entry.get("sheet_id"))
    if sid:
        return sid
    key = str(entry.get("key") or "")
    return sole_sheet if sole_sheet and _WIZARD_EXPORT_SEGMENT in key else ""


def sends_only_other_sheets(old_files: Any, new_files: Any, structured_data: Any) -> bool:
    """지금 도면이 살아 있는 시트 S 의 한 장이고, 이번 파일이 모두 S 가 아닌 시트의 도면인지 본다(계산만 한다).

    생산 · 시공 단계에서 방식을 정하지 않고 보내면 한 장뿐인 최종 도면을 바꾼다. 그 규칙이 다른
    시트(다른 제품) 도면까지 지우지 않게 가르는 조건이며, 참이면 부르는 쪽은 바꾸지 않고 더한다.
    가를 수 있는 것은 "다른 제품"이 아니라 "다른 시트"다. 어느 시트인지 모르면 거짓이다. 지금 도면이
    직접 올린 파일이거나 지운 시트의 옛 판일 때, 이번 파일에 ``sheet_id`` 없는 파일(직접 올린 파일)이
    하나라도 섞였을 때가 그렇다.

    Args:
        old_files: 지금 ``drawing_current_files``.
        new_files: 이번에 보낼 파일(``sheet_id`` 를 가진 dict 목록. 전달 파일 · 전달 대기 시트).
        structured_data: 주문 ``structured_data``(마법사 시트 목록을 읽는다).

    Returns:
        한 장을 그대로 두고 더해도 된다는 것이 확실하면 True.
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


def _dead_sheet_numbers(old_files: list, sheets: list[str]) -> set[int]:
    """마법사에서 지운 시트의 옛 판이 있는 자리들(0부터).

    지운 시트의 옛 판을 남기면 새 시트의 도면과 함께 한 장이 더 있는 것처럼 보인다.
    어느 시트인지 아는 항목만 본다. ``sheet_id`` 없는 판(직접 올린 파일 · 옛 판)과 시트 목록이 빈
    주문은 건드리지 않는다.
    """
    live = set(sheets)
    if not live:
        return set()
    ids = [clean_sheet_id(f.get("sheet_id")) if isinstance(f, dict) else "" for f in old_files]
    return {i for i, sid in enumerate(ids) if sid and sid not in live}


def replace_same_sheet_files(
    old_files: list, new_files: list, structured_data: Any, kept: Collection[str] = (),
) -> tuple[list[dict], list[dict], list[int]]:
    """새 파일과 마법사 시트가 같은 옛 항목을 **그 자리에서** 바꾼다(계산만 한다).

    도면팀이 마지막에 저장해 전달한 판이 시트(제품)마다 가장 앞선다(고객 컨펌이 끝난 뒤 같은 시트의 2판을
    덧붙이기로 보내 1판과 2판이 함께 남은 일이 있었다). 상태와 상관없이 같다. 다른 시트 도면은 건드리지
    않는다. 주문의 도면을 통째로 바꾸면 제품이 여럿인 주문에서 고치지 않은 도면까지 지워진다.

    옛 항목의 시트는 ``sheet_id`` 로 가린다. ``sheet_id`` 가 없는 옛 항목은 마법사 시트가 딱 하나이고
    key 가 마법사가 만든 파일 경로일 때만 그 시트로 본다. 같은 시트의 옛 항목이 여럿이면(예전에 덧붙여
    쌓인 것) 첫 자리에 새 판을 넣고 나머지는 뺀다. ``sheet_id`` 가 지금 마법사 시트 목록에 없는 옛
    항목(지운 시트)도 뺀다.

    Args:
        old_files: 지금 ``drawing_current_files``.
        new_files: 이번 전달 파일(``materialize_transfer_attachments`` 의 결과).
        structured_data: 주문 ``structured_data``(마법사 시트 목록을 읽는다).
        kept: 사람이 이번에 바꾸겠다고 고른 옛 도면 key. 빠질 도면이어도 그 자리를 남긴다(부르는 쪽이 새 도면을 놓는다).

    Returns:
        ``(base_files, rest_new_files, replaced_numbers)``. 시트를 바꿔 넣은 목록, 시트로
        자리를 못 찾은 새 파일(부르는 쪽이 원래 방식 규칙으로 다룬다), 바뀐 옛 항목의 번호
        (1부터, 작은 것부터).
    """
    sheets = _wizard_sheet_ids(structured_data)
    sole_sheet = sheets[0] if len(sheets) == 1 else ""

    old_sheets = [_entry_sheet(f, sole_sheet) for f in old_files]
    slot_new: dict[int, dict] = {}
    dropped = _dead_sheet_numbers(old_files, sheets)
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
    base = [slot_new.get(i, entry) for i, entry in enumerate(old_files) if i not in dropped]
    replaced = sorted(i + 1 for i in (set(slot_new) | dropped))
    return base, rest, replaced


def _normalize_structured_data(order: Any) -> dict:
    """``order.structured_data`` 를 dict 로 맞춘다(읽기만 하며, 깊은 복사로 원본을 지킨다).

    :param order: ``structured_data`` 속성이 있는 주문 객체.
    :returns: dict(글자면 json 으로 읽고, 실패하거나 None 이면 ``{}``). 원본은 바꾸지 않는다.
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
    """마법사 전달 대기함을 전달에 쓸 목록으로 만든다(계산만 하며 DB 에 쓰지 않는다).

    ``structured_data['drawing_wizard']['pending']`` (dict, sheet_id→항목)을 넣은 차례대로
    ``[{sheet_id, key, filename, at, sheet_name}]`` 로 바꾼다. key 가 비었거나 항목이 dict 가
    아니면 조심해서 건너뛴다. 원본 ``structured_data`` 는 바꾸지 않고, 세션에 커밋이나 flush 도
    하지 않는다.

    :param order: ``structured_data`` 가 있는 주문 객체.
    :returns: 대기 목록(없으면 ``[]``).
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


def is_drawing_key(order_id: int, key: str) -> bool:
    """key 가 이 주문의 도면 경로인지 본다(실측 · 일반 첨부가 새어 나가지 않게 한다).

    도면 경로는 ``orders/<id>/drawing_wizard/`` · ``orders/<id>/drawing/`` ·
    ``orders/<id>/drawing_gateway/`` 로 시작한다. 위 폴더로 거슬러 가는 것(``..``)과 ``/`` 로 시작하는
    경로는 거절한다.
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
    """전달할 파일 가운데 도면 key 만 골라 ``drawing_current_files`` 항목으로 만든다.

    넣은 항목 ``{key, filename?, sheet_id?}`` 가운데 **도면 key 경로**(``is_drawing_key``)만
    통과시켜 ``{key, filename, view_url, download_url[, sheet_id]}`` 로 만든다. 실측 · 일반 · 다른 주문의
    첨부 key 는 새지 않게 뺀다(시공 카드에 ``drawing_current_files`` 로 새어 보인 적이 있는 자리다).
    주소는 같은 서버의 것(``/api/files/...``)만 만든다. DB 조회 · 커밋 · flush · 버전 올리기 · 이력 ·
    예약 없이 계산만 한다.

    :param order_id: 대상 주문 id(도면 key 경로가 이 주문 것인지 볼 때 쓴다).
    :param files: ``[{key, filename?}]`` 후보 목록(dict 가 아닌 항목은 건너뛴다).
    :returns: 전달할 도면 항목 목록(차례를 지키며, 없으면 ``[]``).
    """
    out: list[dict] = []
    if not isinstance(files, (list, tuple)):
        return out
    for f in files:
        if not isinstance(f, dict):
            continue
        key = (f.get("key") or "").strip()
        if not is_drawing_key(order_id, key):
            continue
        filename = (f.get("filename") or key.rsplit("/", 1)[-1]).strip()
        entry = {
            "key": key,
            "filename": filename,
            "view_url": f"/api/files/view/{key}",
            "download_url": f"/api/files/download/{key}",
        }
        # 어느 마법사 시트인지 적어 둔다. 다음 전달 때 같은 시트의 옛 판을 이것으로 찾는다(replace_same_sheet_files).
        sheet_id = clean_sheet_id(f.get("sheet_id"))
        if sheet_id:
            entry["sheet_id"] = sheet_id
            # [저장] 때의 그림 지문. 다시 연 마법사가 이 전달본이 지금 시트와 같은지 가린다.
            sig = clean_sheet_sig(f.get("sig"))
            if sig:
                entry["sig"] = sig
        out.append(entry)
    return out
