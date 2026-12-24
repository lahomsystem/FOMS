"""기간 보고의 헛막음 셈(설계서 §9.2-3 · 12-14 사장님 답 둘). `order_report.py` 에서 떼어 왔다.

- 「판정 5개부터 보고, 안 가른 것은 막기」 — 라벨이 5개 이상인 장치만 비율을 내고, 안 가른 막음이 남으면 통과시키지 않는다.
- 「다 갈랐고 틀린 게 없으면 통과」 — 5개가 못 되어도 기간 안 막음을 다 갈랐고 헛막음이 0건이면 통과다.
라벨은 기간 안 막음 짝(카드 · 장치 · 규칙)에 붙은 것만 센다 — 지난 짝을 지금 갈라 5개를 채우지 못한다.
"""

from __future__ import annotations

from typing import Any

MAX_FALSE_PCT = 20
MIN_FALSE_LABELS = 5  # 장치마다 기간 안 가른 라벨이 이만큼 있어야 헛막음 비율을 낸다(12-14 사장님 답)


def _key(r: dict[str, Any]) -> tuple[str, str, str]:
    return str(r.get("card")), str(r.get("device")), str(r.get("rule"))


def _false_rates(labels: list[dict[str, Any]], muted: set[str]) -> dict[str, tuple[int, int]]:
    """장치마다 (헛막음 수, 가른 짝 수). 같은 짝(카드 · 장치 · 규칙)은 마지막 판정만 센다. `log` 장치는 뺀다."""
    last = {_key(r): r for r in labels}
    out: dict[str, tuple[int, int]] = {}
    for r in last.values():
        dev = str(r.get("device"))
        if dev in muted:
            continue
        bad, total = out.get(dev, (0, 0))
        out[dev] = (bad + (r.get("label") == "false"), total + 1)
    return out


def _unlabeled(pairs: set[tuple[str, str, str]], labels: list[dict[str, Any]], muted: set[str]) -> dict[str, int]:
    """장치마다 기간 안 막음 짝(`would` · `did: deny`) 가운데 아직 아무도 가르지 않은 짝 수. `log` 로 내린 장치는 뺀다."""
    done = {_key(r) for r in labels}
    out: dict[str, int] = {}
    for pair in pairs:
        if pair[1] not in muted:
            out[pair[1]] = out.get(pair[1], 0) + (pair not in done)
    return out


def _relabeled(labels: list[dict[str, Any]], muted: set[str]) -> dict[str, int]:
    """장치마다 같은 짝을 다시 갈라 판정이 바뀐 짝 수 — 셈은 마지막 판정만 하지만, 바뀐 일이 있었다는 것은 보인다."""
    seen: dict[tuple[str, str, str], set[Any]] = {}
    for r in labels:
        seen.setdefault(_key(r), set()).add(r.get("label"))
    out: dict[str, int] = {}
    for key, verdicts in seen.items():
        if key[1] not in muted and len(verdicts) > 1:
            out[key[1]] = out.get(key[1], 0) + 1
    return out


def _muted_counts(pairs: set[tuple[str, str, str]], labels: list[dict[str, Any]],
                  muted: set[str]) -> dict[str, tuple[int, int, int]]:
    """`log` 로 내린 장치마다 (막음 짝 수, 헛막음 수, 안 가른 짝 수) — 헛막음 셈에서는 빼지만 보고에는 보인다."""
    last = {_key(r): r.get("label") for r in labels}
    out: dict[str, tuple[int, int, int]] = {dev: (0, 0, 0) for dev in muted}  # 막음이 0건이어도 이름은 보인다
    for pair in pairs:
        if pair[1] in muted:
            n, bad, left = out.get(pair[1], (0, 0, 0))
            out[pair[1]] = (n + 1, bad + (last.get(pair) == "false"), left + (pair not in last))
    return out


def _muted_line(d: dict[str, Any]) -> list[str]:
    """`log` 로 내려 헛막음 셈에서 뺀 장치를 막음 수와 함께 한 줄로 보인다(막음이 0건이어도 보이고, 내린 장치가 없으면 줄 없음).
    끝 코드에는 닿지 않는다 — enforce 승인을 여쭐 때 '이 장치는 알림만'이 보고에 드러나게 한다."""
    muted: dict[str, tuple[int, int, int]] = d.get("muted", {})
    each = [f"{dev} 막음 {n}건(헛막음 {bad} · 안 가른 {left})" for dev, (n, bad, left) in sorted(muted.items())]
    return [f"log 로 내려 세지 않은 장치: {', '.join(each)}"] if each else []


def _false_lines(d: dict[str, Any]) -> tuple[list[str], bool, bool]:
    """장치마다 헛막음 줄과 (넘음, 표본 모자람).

    비율은 라벨이 `MIN_FALSE_LABELS`(5)개 이상인 장치만 내고 기준과 견준다. 그보다 적으면 기간 안 막음을 다 갈랐고
    헛막음이 0건일 때만 통과, 아니면 넘었다고 하지 않고 표본 모자람으로 친다 — 안 가른 막음이 남았으면 '표본이
    모자랍니다', 다 갈랐는데 헛막음이 있으면 헛막음 수를 보이고 '더 지켜봅니다'. 막았거나 막았을 짝 가운데 아직
    아무도 가르지 않은 짝이 하나라도 남은 장치도 표본 모자람이다 — 비율이 기준 안이어도 끝 코드 0 을 내지 않는다.
    장치마다 "안 가른 막음 N건" · "다시 갈라 바뀐 짝 N건"을 함께 보이고, `log` 로 내린 장치는 따로 한 줄로 보인다."""
    lines, over, short = [], False, False
    unlabeled: dict[str, int] = d.get("unlabeled", {})
    relabeled: dict[str, int] = d.get("relabeled", {})
    days = d.get("days", 7)
    when = "이번 주" if days == 7 else f"최근 {days}일"
    for dev in sorted(set(d["false"]) | set(unlabeled)):
        bad, total = d["false"].get(dev, (0, 0))
        left = unlabeled.get(dev, 0)
        rest = (f" · 안 가른 막음 {left}건" if left else "") + (
            f" · 다시 갈라 바뀐 짝 {relabeled[dev]}건" if relabeled.get(dev) else "")
        if total < MIN_FALSE_LABELS and total and not bad and not left:  # 12-14 「다 갈랐고 틀린 게 없으면 통과」
            lines.append(f"헛막음 {dev}: 0/{total}{rest} — {when} 막음을 다 갈랐고 헛막음이 없습니다")
            continue
        if total < MIN_FALSE_LABELS:
            head = (f"{bad}/{total} ({MIN_FALSE_LABELS}개가 안 되어 비율은 내지 않습니다)" if bad
                    else f"가른 라벨 {total}개 (기준 {MIN_FALSE_LABELS}개 이상)")
            lines.append(f"헛막음 {dev}: {head}{rest} — {'표본이 모자랍니다' if left else '더 지켜봅니다'}")
            short = True
            continue
        hit = bad * 100 > MAX_FALSE_PCT * total
        tail = " — 넘음" if hit else (" — 안 가른 막음이 남았습니다" if left else "")
        lines.append(f"헛막음 {dev}: {bad}/{total} (기준 {MAX_FALSE_PCT}% 이하){rest}{tail}")
        over |= hit
        short |= bool(left)
    return lines + _muted_line(d), over, short
