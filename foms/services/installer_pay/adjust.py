"""설치 시공비 — '지난달 조정' 줄(설계서 §5.2.4).

돈을 드린 달은 그대로 두고, 그 뒤에 생긴 차이를 다음 달 명세에 조정 줄로 넣는다. 영업 수수료 조정
(:mod:`foms.services.sales_commission.adjust`)은 앞서 마감에 들었던 주문만 다시 셈하지만, 시공비는 마감한 달에 시공일이
나중에 들어온 주문이나 기사님이 바뀐 줄처럼 **사본에 없던 줄**이 생긴다. 그래서 앞서 마감한 달을 **통째로 지금 값으로 다시
셈해** 사본(+ 이미 낸 조정)과 견준다.

- 견주는 열쇠: 품목 줄은 (기사님 · 날 · 주문 · 품목), AS 줄은 (기사님 · 날 · 주문), 하루 값(채움 · 운임)과 추가 금액은
  (기사님 · 날). 차액만 조정 줄이 된다.
- 견주는 범위는 이번 달 바로 앞 석 달. 그보다 앞 달은 견주지 않는다(담당자가 추가 금액으로 넣는다).
- 같은 차액이 두 번 나오지 않게, 다른 마감 달 사본에 이미 들어간 조정(같은 원래 달 · 같은 열쇠)을 기준에 더한다.
- 조정 줄은 그 기사님 명세가 돈을 드린(``PAID``) 달에서만 만든다. 마감만 하고 아직 드리지 않은(``CLOSED``) 사람은
  조정 대신 알림 — 그 달은 마감을 풀고 고친다. 그 달에 명세가 없던 새 사람은, 그 달에 돈 드림이 한 사람이라도 있으면
  (마감을 풀 수 없으니) 조정 줄로, 아니면 알림으로.
- 지금 다시 셈한 값이 확인 필요에 걸린 열쇠는 금액을 모르므로 견주지 않고 알림만 낸다(모르는 값을 0 으로 보면 이미 드린
  돈을 빼는 조정이 잘못 나간다).
- 다시 셈은 **마감 때 사본에 굳힌 셈 설정**(``lines["basis"]`` — 시공비 설정 전부 · 출고 설정의 시공자 명단 · AS 기사 ·
  별도 시공 상자)으로 **지금 주문 자료만** 다시 셈한다. 그래야 설정만 바꿨을 때 드린 달 차액이 생기지 않고, 주문이 바뀐
  것만 남는다. 굳힌 설정이 없는 옛 사본이면 견주지 않고 알림(``NO_BASIS``)만 낸다(``recompute`` 가 None 을 돌려준다).
- **모자란 돈 넘기기**: 마감 사본의 합계(``gross``)가 0 밑이면 그 달은 0원을 드렸고, 남은 음수를 다음 달에
  '지난달 남은 금액'(``kind: carry``) 줄로 뺀다. 그 달도 모자라면 그 달 사본의 합계가 또 음수라서 다시 넘어간다.
  넘길 곳은 이번 달 바로 앞 석 달의 마감 달과 **이번 달 앞의 마지막 마감 달**(``latest_rows`` — 석 달보다 앞이어도)이다.
  다른 마감 달 사본에 같은 넘김이 이미 들어가 있으면 다시 넣지 않는다(마감 풀기 · 다시 마감 · 돈 드림 되돌리기에도 한 번).
- 석 달보다 앞 달에 아직 돈을 안 드린 기사님(``old_unpaid``)은 견주지 않는 대신 알림이 계속 뜬다(``OLD_UNPAID``).

DB 를 읽지 않는다 — 명세 행(속성만 읽음)과 다시 셈 함수(``recompute(month) -> 사람 사전 목록``)를 받는다.
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.installer_pay.manual_lines import day_manuals

__all__ = ["KIND_CARRY", "WINDOW_MONTHS", "amount_keys", "basis_of", "month_adjustments", "months_around",
           "shift_month"]

WINDOW_MONTHS = 3
_PAID, _CLOSED = "PAID", "CLOSED"
_CLOSED_STATUSES = (_CLOSED, _PAID)

NOTICE_UNPAID = "UNPAID_DIFF"
NOTICE_UNSURE = "UNSURE_DIFF"
NOTICE_NO_BASIS = "NO_BASIS"
NOTICE_OLD_UNPAID = "OLD_UNPAID"
#: 모자란 돈 넘김 줄의 종류(조정 줄 ``kind``).
KIND_CARRY = "carry"

Key = tuple[str, str, Optional[int], Optional[str]]


def shift_month(month: str, delta: int) -> str:
    """``'YYYY-MM'`` 을 ``delta`` 달 옮긴다."""
    index = int(month[:4]) * 12 + int(month[5:7]) - 1 + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def months_around(month: str) -> list[str]:
    """조정에 필요한 명세 달 — 앞 석 달(견줄 달)과, 그 달들의 조정이 들어갈 수 있는 뒤 석 달까지."""
    return [shift_month(month, d) for d in range(-WINDOW_MONTHS, WINDOW_MONTHS + 1)]


def _month_label(month: str) -> str:
    return f"{int(month[5:7])}월"


def basis_of(rows: Iterable[Any]) -> Optional[dict[str, Any]]:
    """그 달 마감 사본에 굳힌 셈 설정(``{"pay": 시공비 설정, "shipment": 출고 설정 일부}``). 없으면 None."""
    for row in rows:
        lines = row.lines if isinstance(row.lines, dict) else {}
        basis = lines.get("basis")
        if isinstance(basis, dict) and isinstance(basis.get("pay"), dict) and isinstance(basis.get("shipment"), dict):
            return basis
    return None


# --------------------------------------------------------------------------- #
# 사람 사전 → 열쇠마다 금액
# --------------------------------------------------------------------------- #
def amount_keys(person: Optional[Mapping[str, Any]]) -> tuple[dict[Key, int], set[Key], dict[Key, str]]:
    """사람 사전 → ``(열쇠마다 합계에 든 금액, 금액을 모르는 열쇠, 열쇠마다 품목 이름)``.

    열쇠 금액을 다 더하면 그 사람 합계에서 지난달 조정을 뺀 값과 같다(합계에 드는 규칙이 ``person_totals`` 와 같다).
    """
    amounts: dict[Key, int] = {}
    unsure: set[Key] = set()
    names: dict[Key, str] = {}
    for d in (person or {}).get("days") or []:
        day = str(d.get("day") or "")
        for ln in d.get("lines") or []:
            key: Key = ("item", day, ln.get("order_id"), ln.get("item_ref"))
            names[key] = str(ln.get("item_name") or "")
            if ln.get("checks") or ln.get("amount") is None:
                unsure.add(key)
                continue
            amounts[key] = amounts.get(key, 0) + int(ln["amount"])
        for a in d.get("as_lines") or []:
            key = ("as", day, a.get("order_id"), None)
            if a.get("checks"):
                unsure.add(key)
            elif a.get("worker") and not a.get("absent"):
                amounts[key] = amounts.get(key, 0) + int(a.get("amount") or 0)
        for m in day_manuals(d):   # 직접 넣은 줄 — 고치면 입력 번호가 바뀌니 주문으로 묶는다
            key = ("manual", day, m.get("order_id"), None)
            names[key] = str(m.get("item_name") or "")
            amounts[key] = amounts.get(key, 0) + int(m.get("work") or 0) + int(m.get("freight") or 0)
        key = ("day", day, None, None)
        if d.get("fill_held") or d.get("freight_held"):
            unsure.add(key)
        value = int(d.get("fill") or 0) + int(d.get("freight") or 0) + int(d.get("extras_total") or 0)
        if value:
            amounts[key] = amounts.get(key, 0) + value
    _branch_keys((person or {}).get("branch"), amounts, unsure)
    return amounts, unsure, names


def _branch_keys(branch: Any, amounts: dict[Key, int], unsure: set[Key]) -> None:
    """지사의 실측비(집마다)와 운영비용(그 달 1일)."""
    if not isinstance(branch, Mapping):
        return
    for m in branch.get("measures") or []:
        key: Key = ("measure", str(m.get("day") or ""), m.get("order_id"), None)
        if m.get("status") in ("no_origin", "no_distance"):
            unsure.add(key)
        elif m.get("amount"):
            amounts[key] = int(m["amount"])
    monthly = branch.get("monthly") or {}
    if monthly.get("amount"):
        amounts[("monthly", str(monthly.get("day") or ""), None, None)] = int(monthly["amount"])


def _issued(statements_by_month: Mapping[str, Iterable[Any]], source: str, this_month: str,
            canon_key: Callable[[str], str]) -> dict[str, dict[Key, int]]:
    """다른 마감 달 사본에 이미 들어간, ``source`` 달에서 온 조정 → ``{기사님 열쇠: {열쇠: 금액}}``."""
    out: dict[str, dict[Key, int]] = {}
    for month, rows in statements_by_month.items():
        if month <= source or month == this_month:
            continue
        for row in rows:
            if row.status not in _CLOSED_STATUSES or not isinstance(row.lines, dict):
                continue
            wk = canon_key(row.worker_name)
            for adj in row.lines.get("adjustments") or []:
                if adj.get("source_month") != source or adj.get("kind") == KIND_CARRY:
                    continue
                key: Key = (adj.get("kind"), adj.get("day"), adj.get("order_id"), adj.get("item_ref"))
                bucket = out.setdefault(wk, {})
                bucket[key] = bucket.get(key, 0) + int(adj.get("amount") or 0)
    return out


def _person_diffs(source: str, snap: Optional[Mapping[str, Any]], cur: Optional[Mapping[str, Any]],
                  issued: Mapping[Key, int]) -> tuple[list[dict[str, Any]], int]:
    """한 사람 · 한 달의 차액 줄들과 견주지 못한 열쇠 수."""
    snap_amounts, _snap_unsure, snap_names = amount_keys(snap)
    cur_amounts, unsure, cur_names = amount_keys(cur)
    lines: list[dict[str, Any]] = []
    skipped = 0
    for key in sorted(set(snap_amounts) | set(cur_amounts) | set(issued) | unsure,
                      key=lambda k: (k[1], k[0], k[2] or 0, str(k[3] or ""))):
        if key in unsure:
            skipped += 1
            continue
        before = snap_amounts.get(key, 0) + issued.get(key, 0)
        after = cur_amounts.get(key, 0)
        if after == before:
            continue
        kind, day, order_id, item_ref = key
        lines.append({"source_month": source, "kind": kind, "day": day, "order_id": order_id, "item_ref": item_ref,
                      "item_name": cur_names.get(key) or snap_names.get(key) or "", "before": before,
                      "after": after, "amount": after - before})
    return lines, skipped


def _unpaid_notice(source: str, worker: str, amount: int, reopenable: bool) -> dict[str, Any]:
    """돈을 안 드린 기사님 차이. 그 달을 풀 수 있으면 '마감을 풀고 고쳐 주세요', 못 풀면(그 달에 돈 드림이 있거나
    그 달 조정이 이미 다른 마감에 들어감) '돈 드림으로 표시하면 조정으로 들어간다'."""
    if reopenable:
        message = (f"{_month_label(source)}은 아직 돈을 드리지 않았습니다. 마감을 풀고 고쳐 주세요"
                   f"({worker} 님 차이 {amount:+,}원).")
    else:
        message = (f"{_month_label(source)} {worker} 님은 아직 돈을 드리지 않았습니다. 돈을 드린 것으로 표시하면"
                   f" 차액 {amount:+,}원이 다음 달 조정으로 들어갑니다.")
    return {"code": NOTICE_UNPAID, "month": source, "worker": worker, "amount": amount, "reopenable": reopenable,
            "message": message}


def _unsure_notice(source: str, worker: str, count: int) -> dict[str, Any]:
    return {"code": NOTICE_UNSURE, "month": source, "worker": worker, "amount": None,
            "message": f"{_month_label(source)} {worker} 님 줄 {count}개는 지금 다시 셈하니 확인 필요에 걸려 금액을 몰라"
                       " 지난달 조정에 넣지 않았습니다. 차이가 있으면 추가 금액으로 넣어 주세요."}


def _no_basis_notice(source: str) -> dict[str, Any]:
    return {"code": NOTICE_NO_BASIS, "month": source, "worker": None, "amount": None,
            "message": f"{_month_label(source)} 마감 기록에 그때 쓴 시공비 설정이 남아 있지 않아 바뀐 금액을 견주지"
                       " 않았습니다. 차이가 있으면 추가 금액으로 넣어 주세요."}


def _old_unpaid_notice(source: str, worker: str) -> dict[str, Any]:
    return {"code": NOTICE_OLD_UNPAID, "month": source, "worker": worker, "amount": None,
            "message": f"{int(source[:4])}년 {_month_label(source)} {worker} 님은 아직 돈을 드리지 않았습니다. 석 달이"
                       " 지난 달이라 바뀐 금액은 더 견주지 않습니다. 확인한 뒤 돈을 드린 것으로 표시하고, 바뀐 금액이"
                       " 있으면 추가 금액으로 넣어 주세요."}


def _used_later(statements_by_month: Mapping[str, Iterable[Any]], source: str, this_month: str) -> bool:
    """``source`` 에서 온 조정(넘김 포함)이 이번 달 말고 다른 마감 달 사본에 이미 들어갔는가(그러면 마감을 못 푼다)."""
    for month, rows in statements_by_month.items():
        if month <= source or month == this_month:
            continue
        for row in rows:
            if row.status in _CLOSED_STATUSES and isinstance(row.lines, dict) and any(
                    adj.get("source_month") == source for adj in row.lines.get("adjustments") or []):
                return True
    return False


def _one_month(source: str, rows: list, current: list[Mapping[str, Any]], issued: Mapping[str, Mapping[Key, int]],
               canon_key: Callable[[str], str], out: dict[str, dict[str, Any]], notices: list,
               reopenable: bool) -> None:
    month_paid = any(r.status == _PAID for r in rows)
    snaps = {canon_key(r.worker_name): r for r in rows}
    cur_by = {canon_key(p.get("worker") or p.get("worker_key") or ""): p for p in current}
    for wk in sorted(set(snaps) | set(cur_by)):
        row, cur = snaps.get(wk), cur_by.get(wk)
        snap = row.lines if row is not None and isinstance(row.lines, dict) else None
        worker = (cur or {}).get("worker") or (row.worker_name if row is not None else wk)
        lines, skipped = _person_diffs(source, snap, cur, issued.get(wk, {}))
        if skipped:
            notices.append(_unsure_notice(source, worker, skipped))
        if not lines:
            continue
        status = row.status if row is not None else (_PAID if month_paid else _CLOSED)
        if status == _PAID:
            bucket = out.setdefault(wk, {"worker": worker, "lines": []})
            bucket["lines"].extend(lines)
        else:
            notices.append(_unpaid_notice(source, worker, sum(x["amount"] for x in lines), reopenable))


# --------------------------------------------------------------------------- #
# 모자란 돈 넘기기
# --------------------------------------------------------------------------- #
def _carry_taken(statements_by_month: Mapping[str, Iterable[Any]], source: str, worker_key: str, this_month: str,
                 canon_key: Callable[[str], str]) -> bool:
    """``source`` 달 그 기사님의 모자란 돈이 이번 달 말고 다른 마감 달 사본에 이미 넘어갔는가."""
    for month, rows in statements_by_month.items():
        if month <= source or month == this_month:
            continue
        for row in rows:
            if (row.status in _CLOSED_STATUSES and isinstance(row.lines, dict)
                    and canon_key(row.worker_name) == worker_key
                    and any(a.get("kind") == KIND_CARRY and a.get("source_month") == source
                            for a in row.lines.get("adjustments") or [])):
                return True
    return False


def _carry(month: str, statements_by_month: Mapping[str, Iterable[Any]], latest_rows: Iterable[Any],
           canon_key: Callable[[str], str], out: dict[str, dict[str, Any]]) -> None:
    """앞 마감 달 사본 합계가 0 밑인 기사님 → 이번 달 '지난달 남은 금액' 줄(음수)."""
    found: dict[tuple[str, str], Any] = {}
    earlier = [r for m, rows in statements_by_month.items() if m < month for r in rows]
    for row in [*earlier, *latest_rows]:
        if row.month < month and row.status in _CLOSED_STATUSES and int(row.gross or 0) < 0:
            found[(row.month, canon_key(row.worker_name))] = row
    for (source, wk), row in sorted(found.items()):
        if _carry_taken(statements_by_month, source, wk, month, canon_key):
            continue
        bucket = out.setdefault(wk, {"worker": row.worker_name, "lines": []})
        bucket["lines"].append({"source_month": source, "kind": KIND_CARRY, "day": None, "order_id": None,
                                "item_ref": None, "item_name": "", "before": None, "after": None,
                                "amount": int(row.gross)})


def month_adjustments(month: str, *, statements_by_month: Mapping[str, list],
                      recompute: Callable[[str], Optional[list[Mapping[str, Any]]]],
                      canon_key: Callable[[str], str], latest_rows: Iterable[Any] = (),
                      old_unpaid: Iterable[Any] = ()) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """``month`` 명세에 넣을 조정 줄(지난달 조정 · 지난달 남은 금액)과 알림.

    Args:
        statements_by_month: 달 → 명세 행 목록(:func:`months_around` 의 달들. 속성 ``month`` · ``status`` ·
            ``worker_name`` · ``gross`` · ``lines`` 만 읽는다).
        recompute: 달 → 그 달 사본에 굳힌 셈 설정으로 지금 주문 자료를 다시 셈한 사람 사전 목록(조정 없이).
            굳힌 설정이 없으면 None(견주지 않고 알림).
        canon_key: 이름 → 지금 기사님 열쇠(설정의 옛 이름을 지금 이름으로 묶은 뒤 견줄 열쇠).
        latest_rows: 이번 달 앞의 마지막 마감 달 명세 행 가운데 합계가 0 밑인 것(석 달보다 앞이어도 넘김이 끊기지 않게).
        old_unpaid: 석 달보다 앞 달에서 아직 돈을 안 드린(``CLOSED``) 명세 행(``month`` · ``worker_name``).

    Returns:
        ``({기사님 열쇠: {"worker", "lines"}}, 알림 목록)``.
    """
    out: dict[str, dict[str, Any]] = {}
    notices: list[dict[str, Any]] = []
    for row in sorted(old_unpaid, key=lambda r: (r.month, r.worker_name)):
        notices.append(_old_unpaid_notice(row.month, row.worker_name))
    for back in range(WINDOW_MONTHS, 0, -1):
        source = shift_month(month, -back)
        rows = [r for r in statements_by_month.get(source) or [] if r.status in _CLOSED_STATUSES]
        if not rows:
            continue   # 마감 전인 달은 그 달을 마감할 때 셈한다
        current = recompute(source)
        if current is None:
            notices.append(_no_basis_notice(source))
            continue
        issued = _issued(statements_by_month, source, month, canon_key)
        reopenable = not any(r.status == _PAID for r in rows) and not _used_later(statements_by_month, source, month)
        _one_month(source, rows, list(current), issued, canon_key, out, notices, reopenable)
    _carry(month, statements_by_month, latest_rows, canon_key, out)
    return out, notices
