"""큰 일 카드에 저절로 들어가는 사장님 말씀(2026-12-22 사장님 승인 「판정 버림까지 고치기」 ①).

예전에는 총괄이 `order --pick` 으로 올린 글만 카드에 들어가서, 올리기를 잊으면 그 말씀이 장치 어디에도 보이지
않았다. 이제 카드 범위 안에서 사장님이 직접 쓰신 글은 모두 저절로 보이고, 총괄은 가르기만 한다.

- 지시 → `order --pick <번호>` · 지시 아님 → `not-order --pick <번호…> --why <까닭>` ·
  앞 지시를 바꾸심 → `replace <조각 번호[,번호]> --pick <번호>`
- 가르지 않은 말씀은 큰 일 카드의 가상 항목 "확인 안 한 말씀"(`words`)으로 남고, 일꾼 머리 글 · 압축 뒤 글 ·
  `ORDER.md` 에 그대로 나온다. 장부에 따로 적지 않고 사장님 글 장부에서 읽을 때마다 센다.
- "직접 쓰신 글" = 기계 글이 아닌 `prompt` 줄과, 질문 창에서 고를 거리 대신 직접 써 넣으신 `answer` 줄.

`ORDER.md` 를 만드는 곳은 여기 한 곳(`rebuild_order_md`)이다.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import order_ledger as ol
import order_ledger_checks as chk
from task_card_state_load import CardData, load_card

WORDS = "words"  # 가상 자동 항목 이름
LATE = "물음을 띄운 뒤"  # 답을 받은 뒤 사정이 바뀌어 못 쓴다는 까닭의 앞머리(`promote_open_card` 가 가려 본다)
BRIEF_LIMIT = 2000
CUT_NOTE = "(확인 안 한 말씀이 길어 새것만 넣었다. 나머지는 {order_md} 에 있다. 먼저 읽어라.)"
NO_ROOM_NOTE = "(확인 안 한 말씀 {n}개는 자리가 없어 못 넣었다. {order_md} 에 있다. 먼저 읽어라.)"
UNSORTED_HEAD = "아직 가르지 않은 사장님 말씀(지시일 수 있다. 어긋나게 일하지 말고, 지시로 보이면 보고에 적는다):"
CHANGED_LIMIT = 1200
CHANGED_NOTE = "(바꾸신 지시 {n}개는 자리가 없어 못 넣었다. {order_md} 에 있다. 먼저 읽어라.)"
CHANGED_CUT_NOTE = "(위에서 「…」 로 끝난 글은 줄인 것이다. 전체 글은 {order_md} 에 있다.)"
CHANGED_HEAD = "사장님이 나중에 바꾸신 지시(옛 글은 따르지 않는다):"
HOW_TO = ("지시면 `order --pick`, 아니면 `not-order --pick … --why`, "
          "앞 지시를 바꾸셨으면 `replace <조각> --pick` 으로 가르세요")


def label(row: dict[str, Any]) -> str:
    """장부 줄 번호 `<창 번호 앞 8자>:<줄>`."""
    return f"{str(row.get('_s') or '')[:8]}:{row.get('n')}"


def _typed_answer(row: dict[str, Any], asks: dict[Any, list[str]]) -> bool:
    """질문 창 답이 고를 거리가 아니라 직접 써 넣으신 글인가. 물음 줄을 못 찾으면 놓치지 않게 쓰신 글로 본다."""
    options = asks.get(row.get("tool_use_id"))
    if options is None:
        return True
    if not options:
        return False  # 물음은 있는데 고를 거리가 안 적힌 줄 — 고른 글인지 가릴 수 없어 말씀으로 세지 않는다
    left = str(row.get("picked") or "")
    for opt in sorted(options, key=len, reverse=True):
        left = left.replace(opt, " ")
    return bool(re.search(r"\w", left))


def own_words(data: CardData) -> list[dict[str, Any]]:
    """카드 범위 안에서 사장님이 직접 쓰신 글 줄(기계 글 · 빈 글은 뺀다)."""
    asks: dict[Any, list[str]] = {}
    for r in data.owner:
        if r.get("k") == "ask":
            asks.setdefault(r.get("tool_use_id"), []).extend(
                str(o) for q in r.get("qs") or [] if isinstance(q, dict) for o in q.get("options") or [] if str(o).strip())
    out = []
    for r in data.owner:
        kind = r.get("k")
        text = str(r.get("text" if kind == "prompt" else "picked") or "")
        if kind not in ("prompt", "answer") or not text.strip() or ol.is_machine_text(text):
            continue
        if kind == "prompt" or _typed_answer(r, asks):
            out.append(r)
    return out


def _picks(data: CardData, kinds: tuple[str, ...]) -> list[tuple[str, int]]:
    out = []
    for r in data.events:
        head, _, no = str(r.get("pick") or "").strip().partition(":")
        if r.get("k") in kinds and len(head) >= 4 and no.isdigit():
            out.append((head, int(no)))
    return out


def _hit(row: dict[str, Any], picks: list[tuple[str, int]]) -> bool:
    return any(row.get("n") == no and str(row.get("_s") or "").startswith(head) for head, no in picks)


def _left_text(row: dict[str, Any], orders: list[dict[str, Any]]) -> str:
    """원문으로 올리고 남은 글. 통째로 올렸거나 올린 부분을 빼고 글자가 없으면 빈 글, 올린 적이 없으면 글 전체."""
    text = str(row.get("text" if row.get("k") == "prompt" else "picked") or "")
    parts = [str(o.get("part") or "") for o in orders]
    if not parts:
        return text
    if "" in parts or row.get("k") != "prompt":
        return ""
    keep = [True] * len(text)
    for part in sorted(parts, key=len, reverse=True):  # 올린 줄 하나가 한 자리만 지운다 — 같은 글이 또 있으면 남긴다
        at = text.find(part)
        while at >= 0 and not all(keep[at:at + len(part)]):
            at = text.find(part, at + 1)
        if at >= 0:
            keep[at:at + len(part)] = [False] * len(part)
    runs = "".join(c if k else "\0" for c, k in zip(text, keep)).split("\0")
    return " … ".join(s.strip() for s in runs
                      if re.search(r"\w", s) and not re.fullmatch(r"\W*\d+\s*[.)]\W*", s))  # `2.` 처럼 번호만 남은 것은 뺀다


def _left_words(data: CardData) -> list[dict[str, Any]]:
    """원문으로 올리지 않은 글이 남은 말씀 줄. 일부만 올린 줄에는 남은 글을 `_left` 로 붙인다."""
    orders = [(r, _picks(data.replace(events=[r]), ("order",))) for r in data.events if r.get("k") == "order"]
    out = []
    for r in own_words(data):
        mine = [o for o, pick in orders if _hit(r, pick)]
        left = _left_text(r, mine)
        if left:
            out.append({**r, "_left": left} if mine else r)
    return out


def unsorted_words(data: CardData) -> list[dict[str, Any]]:
    """아직 가르지 않은 말씀 줄(시간 차례). 일부만 올린 말씀은 남은 글을 마저 가를 때까지 든다."""
    done = _picks(data, ("not-order",))
    return [r for r in _left_words(data) if not _hit(r, done)]


def stale_approval(data: CardData, remaining: list[int], pick: str) -> str:
    """물음을 띄운 뒤 새 말씀이나 새 지시가 생겨 그 답을 못 쓰면 까닭, 쓸 수 있으면 빈 글.

    새 말씀은 같은 번호의 항목("확인 안 한 말씀")에 섞이고 새 조각도 그 번호를 이어받을 수 있어, 번호만으로는
    사장님이 보신 것과 달라졌는지 알 수 없다.
    """
    answer = chk.resolve_pick(pick)
    tid = answer.get("tool_use_id")
    asks = [r for r in chk.resolve_owner_rows(pick) if r.get("k") == "ask" and tid and r.get("tool_use_id") == tid]
    seen = asks[-1] if asks else answer
    head = pick.strip().split(":")[0]

    def later(r: dict[str, Any]) -> bool:
        if str(r.get("_s") or "").startswith(head):
            return int(r["n"]) > int(seen["n"]) and not (tid and r.get("tool_use_id") == tid)
        return str(r.get("t") or "") >= str(seen.get("t") or "")

    new = [label(r) for r in unsorted_words(data) if later(r)]
    if new:
        return f"{LATE}에 하신 말씀을 아직 확인하지 않았습니다({' · '.join(new[-5:])}). {HOW_TO}"
    asked = str(seen.get("t") or "")
    now, then = _item_ids(data), _item_ids(_until(data, asked))
    moved = [n for n in remaining if now.get(n) != then.get(n)]
    if moved:
        return f"{LATE}에 항목이 바뀌었습니다({' · '.join(f'#{n}' for n in moved)}). 지금 번호로 다시 여쭤 주세요"
    if any(now.get(n) == "tamper" for n in remaining) and any(
            str(r.get("t") or "") > asked for r in [e for e in data.events if e.get("k") == "tamper"] + data.gate_tampers):
        return f"{LATE}에 장부를 건드린 흔적이 또 생겼습니다. 확인한 뒤 다시 여쭤 주세요"
    return ""


def _until(data: CardData, t: str) -> CardData:
    """`t` 까지 적힌 줄만 남긴 카드 — 물음을 띄웠을 때의 모습."""
    def cut(rows: list) -> list:
        return [r for r in rows if str(r.get("t") or "") <= t]
    return data.replace(events=cut(data.events), owner=cut(data.owner), edits=cut(data.edits),
                        state=cut(data.state), gate_tampers=cut(data.gate_tampers))


def _item_ids(data: CardData) -> dict[int, Any]:
    """항목 번호마다 그것이 무엇인지 — 자동 항목은 이름(장부에 적혔든 아니든 같다), 나머지는 장부 줄 번호."""
    from task_card_state import card_state
    from task_card_state_items import build_items
    ids = {it["no"]: it["auto"] or it["row"].get("n") for it in build_items(data)}
    for it in card_state(data)["items"]:
        ids.setdefault(it["no"], it.get("auto"))
    return ids


def without(data: CardData, pick: str) -> CardData:
    """닫기 승인으로 쓰는 답을 이미 가른 말씀으로 친 카드(장부에는 적지 않는다). 직접 써서 답하셔도 승인으로 쓸 수 있다."""
    return data.replace(events=data.events + [{"k": "not-order", "pick": pick.strip(), "why": "닫기 승인",
                                               "n": len(data.events) + 1}])


def word_text(row: dict[str, Any]) -> str:
    """말씀 줄의 글. 일부만 올린 말씀은 남은 글, 질문 창에 써 넣으신 답은 `[질문 창 답] 물음 → 쓰신 글`."""
    if row.get("_left"):
        return f"(일부는 원문으로 올렸고, 남은 글) {row['_left']}"
    if row.get("k") == "prompt":
        return str(row.get("text") or "")
    from task_card_state import answer_order_text
    return answer_order_text(row.get("q"), row.get("picked"))


def dismissed_words(data: CardData) -> list[tuple[str, str, str]]:
    """'지시 아님' 으로 가른 말씀 — (번호, 글, 까닭). 나중에 통째로 지시로 올린 것은 뺀다."""
    why = {}
    for r in data.events:
        if r.get("k") == "not-order":
            why[_picks(data.replace(events=[r]), ("not-order",))[0]] = str(r.get("why") or "")
    out = []
    for r in _left_words(data):
        for pick, reason in why.items():
            if _hit(r, [pick]):
                out.append((label(r), word_text(r), reason))
                break
    return out


def changed_numbers(data: CardData) -> set[int]:
    """나중 말씀이 바꾼 옛 원문 조각의 항목 번호."""
    return {int(r.get("item") or 0) for r in data.events if r.get("k") == "replace"}


def changed_orders(data: CardData) -> list[tuple[list[tuple[int, str]], str]]:
    """바꾸신 지시 — ([(옛 조각 번호, 옛 글)…], 새 글). 한 말씀이 여러 조각을 바꿨으면 새 글은 한 번만 낸다."""
    from task_card_state_items import build_items
    old = {it["no"]: str(it["row"].get("text") or "") for it in build_items(data) if it["kind"] == "clause"}
    orders = [r for r in data.events if r.get("k") == "order"]
    groups: dict[tuple[Any, Any], list[tuple[int, str]]] = {}
    for r in data.events:
        if r.get("k") == "replace":
            no = int(r.get("item") or 0)
            groups.setdefault((r.get("pick"), r.get("part")), []).append((no, old.get(no, "")))
    out = []
    for (pick, part), olds in groups.items():
        new = [o for o in orders if o.get("pick") == pick and o.get("part") == part]
        out.append((olds, " / ".join(str(o.get("part") or o.get("text") or "") for o in new)))
    return out


def _flat(text: str, cap: int) -> str:
    """한 줄로 편 글. `cap` 이 있고 그보다 길면 줄이고 `…` 를 붙인다."""
    text = " ".join(text.split())
    return text[:cap] + "…" if cap and len(text) > cap else text


def changed_lines(data: CardData, old_cap: int = 0, new_cap: int = 0) -> list[str]:
    """바꾸신 지시를 말씀마다 한 줄씩. 길이를 줄일 때는 옛 글을 앞 셋만 보인다."""
    out = []
    for olds, new in changed_orders(data):
        shown = [f"#{no} 「{_flat(old, old_cap)}」" if not old_cap or i < 3 else f"#{no}" for i, (no, old) in enumerate(olds)]
        out.append(f"- {' · '.join(shown)} → 「{_flat(new, new_cap)}」")
    return out


def changed_block(data: CardData, limit: int, order_md: str) -> list[str]:
    """일꾼 · 압축 뒤 글에 넣을 바꾸신 지시 — 새것부터 `limit` 자까지. 줄였거나 못 넣었으면 그렇다고 적는다."""
    lines = changed_lines(data, 80, 500)
    if not lines:
        return []
    kept: list[str] = []
    used = 0
    for line in reversed(lines):
        if used + len(line) + 1 > limit:
            break
        kept.append(line)
        used += len(line) + 1
    out = [CHANGED_HEAD] + kept[::-1] if kept else []
    if any("…」" in line for line in kept):
        out.append(CHANGED_CUT_NOTE.format(order_md=order_md))
    if len(kept) < len(lines):
        out.append(CHANGED_NOTE.format(n=len(lines) - len(kept), order_md=order_md))
    return out


def first_order_changed(data: CardData) -> bool:
    """직접 쓰신 첫 원문 안에 나중에 바꾸신 지시가 있나."""
    from task_card_state import is_answer_text
    from task_card_state_items import build_items
    first = next((r["n"] for r in data.events if r.get("k") == "order" and not is_answer_text(str(r.get("text") or ""))), None)
    gone = changed_numbers(data)
    return any(it["no"] in gone and it["row"].get("order") == first for it in build_items(data) if it["kind"] == "clause")


def unsorted_block(data: CardData, limit: int, order_md: str) -> list[str]:
    """가르지 않은 말씀을 글자 그대로 — 새것부터 `limit` 자까지 담고, 보일 때는 쓰신 차례대로."""
    rows = unsorted_words(data)
    if not rows:
        return []
    if limit <= 0:
        return [NO_ROOM_NOTE.format(n=len(rows), order_md=order_md)]
    kept: list[str] = []
    used = 0
    for r in reversed(rows):
        text = f"- {label(r)}: {word_text(r)}"
        if used + len(text) > limit:
            if not kept:
                kept.append(text[:limit])
            break
        kept.append(text)
        used += len(text) + 1
    kept.reverse()
    whole = len(kept) == len(rows) and used > 0
    return [UNSORTED_HEAD] + kept + ([] if whole else [CUT_NOTE.format(order_md=order_md)])


def head_lines(data: CardData, order_md: str) -> list[str]:
    """일꾼 머리 글에 더할 줄 — 바꾸신 지시와 가르지 않은 말씀."""
    changed = changed_block(data, CHANGED_LIMIT, order_md)
    out = [""] + changed if changed else []
    block = unsorted_block(data, BRIEF_LIMIT, order_md)
    return out + ([""] + block if block else [])


def judge_lines(data: CardData) -> list[str]:
    """판정 일꾼에게 더할 줄 — 총괄이 가른 결과를 의심해 보게 한다."""
    odd = [f"- {no} 지시 아님(까닭: {why}): {text}" for no, text, why in dismissed_words(data)]
    odd += [f"- {r.get('pick')} 일부만 올림: 올린 부분 「{r.get('part')}」 · 전체 글 「{r.get('text')}」"
            for r in data.events if r.get("k") == "order" and r.get("part")]
    odd += [f"- 바꾸신 지시로 처리: {line[2:]}" for line in changed_lines(data)]
    odd += [f"- {label(r)} 아직 가르지 않음: {word_text(r)}" for r in reversed(unsorted_words(data))]
    if not odd:
        return []
    text = "\n".join(odd)
    if len(text) > 3000:
        text = text[:3000] + "\n(길어서 잘랐다. 나머지는 사장님 원문 파일에 있다.)"
    return ["총괄이 가른 결과와 아직 가르지 않은 사장님 말씀이다. 지시인데 '지시 아님' 이나 '바뀜' 으로 잘못 갈랐거나, "
            "가르지 않은 말씀과 어긋나게 만든 곳이 있으면 보고 글에 적는다.", text]


def nudge_line(data: CardData) -> str:
    """총괄에게 턴마다 한 줄 — 확인 안 한 말씀이 있을 때만."""
    rows = unsorted_words(data)
    if not rows:
        return ""
    names = " · ".join(label(r) for r in rows[-5:]) + (" 등" if len(rows) > 5 else "")
    return f"확인 안 한 말씀 {len(rows)}개({names}). `task_card.py owner --unsorted` 로 보고, {HOW_TO}."


def order_md_text(data: CardData) -> str:
    """`ORDER.md` 글 — 올린 원문, 확인 안 한 말씀, 바뀐 지시, 지시가 아니라고 가른 말씀."""
    from task_card_state import is_answer_text, is_big
    lines = [f"# 작업 카드 {data.name} — 사장님 원문", "",
             "이 파일은 장부의 사장님 글에서 통째로 다시 만든다. 손으로 고치지 않는다."]
    for r in data.events:
        if r.get("k") == "order":
            whole = str(r.get("text") or "")
            body = whole if is_answer_text(whole) else str(r.get("part") or whole)
            lines += ["", f"## 원문 {r['n']} · 장부 {r.get('pick')} · {r.get('t')}", "", body]
    if not is_big(data):
        return "\n".join(lines) + "\n"
    for r in unsorted_words(data):
        lines += ["", f"## 확인 안 한 말씀 · 장부 {label(r)} · {r.get('t')}", "", word_text(r)]
    changed = changed_lines(data)
    if changed:
        lines += ["", "## 나중에 바꾸신 지시", ""] + changed
    for no, text, why in dismissed_words(data):
        lines += ["", f"## 지시 아님 · 장부 {no} · 까닭: {why}", "", text]
    return "\n".join(lines) + "\n"


def rebuild_order_md(card: str, data: CardData | None = None) -> Path:
    """`ORDER.md` 를 장부에서 통째로 다시 만든다. 글이 그대로면 쓰지 않는다.

    카드 장부나 사장님 글 장부가 깨졌거나 없으면 읽힌 줄만으로 덮어써 원문이 사라지므로 있던 파일을 그대로 둔다.
    고친 파일 장부처럼 글이 안 든 장부만 깨졌으면 다시 만든다.
    """
    data = data or load_card(card)
    path = ol.tasks_root() / card / "ORDER.md"
    if data.status == "missing" or any(rel.endswith(("events.jsonl", "owner.jsonl")) for rel in data.problems):
        return path
    text = order_md_text(data)
    try:
        if path.read_bytes() == text.encode("utf-8"):
            return path
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    ol.atomic_write(path, text)
    return path


def refresh_order_md(data: CardData) -> None:
    """훅이 부르는 새로 고침. 실패해도 훅을 막지 않고 고장 줄만 남긴다."""
    try:
        rebuild_order_md(data.name, data)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error("task_card_words", f"ORDER.md 를 못 씀: {type(exc).__name__}: {exc}"[:300])
        except Exception:  # noqa: BLE001
            pass
