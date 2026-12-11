"""시안 비교 — 견주기(순수 함수). 브라우저를 쓰지 않는다.

뽑아 둔 두 목록(시안 · 실제)을 받아 줄마다 같음 / 다름 / 빠짐 / 더함 을 매긴다.
설계서 `docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md` [D] 견주는 것 1~4.

입력 항목(글자 덩어리 하나) 모양 — 뽑는 쪽(`mockup_extract.py`)이 이 모양으로 낸다:
    kind        'button' | 'tab' | 'th' | 'heading' | 'placeholder' | 'label' ...
    text        보이는 맨 끝 글자 덩어리
    x, y, w, h  화면 위 자리와 크기(px)
    fontSize    '14px'    fontWeight '700'
    color       글자색 'rgb(r, g, b)' 또는 '#rrggbb'
    effBg       눈에 보이는 바탕색(반투명은 겹쳐 섞은 값)
    radius      '8px'
    srcLine     시안의 정적 줄 번호(없으면 None)       (선택)
    group       같은 무리 이름(창 · 표 · 줄 단위, 없으면 '')   (선택)
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

SAME = "같음"
MISSING = "빠짐"
EXTRA = "더함"
DIFF_PREFIX = "다름: "

DELTA_E_LIMIT = 3.0
SIZE_LIMIT_PX = 1.0
RADIUS_LIMIT_PX = 1.0
LAYOUT_RATIO = 0.04
LAYOUT_MIN_PX = 8.0
COLUMN_RATIO_LIMIT = 0.04
ROW_TOLERANCE_PX = 4.0

DEFAULT_MAP_PATH = Path(__file__).with_name("mockup_token_map.json")

_LEDGER_RE = re.compile(r"^[0-9a-f]{8}:[0-9]+$")
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_NUMBER_RE = re.compile(r"[0-9][0-9,]*(?:\.[0-9]+)?")
_PAIR_KEYS = {"mock", "app", "approval"}
_APPROVAL_KEYS = {"ledger", "date"}


# ---------------- 색 ----------------
def parse_color(css: str | None) -> tuple[float, float, float]:
    """`rgb(...)`·`rgba(...)`·`#rgb`·`#rrggbb` 를 (r, g, b) 로 읽는다. 못 읽으면 흰색."""
    s = (css or "").strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(float(int(h[i:i + 2], 16)) for i in (0, 2, 4))  # type: ignore[return-value]
    nums = re.findall(r"[0-9.]+", s)
    if s.startswith("rgb") and len(nums) >= 3:
        return float(nums[0]), float(nums[1]), float(nums[2])
    return 255.0, 255.0, 255.0


def _lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def _hue_delta(h1: float, h2: float, c1: float, c2: float) -> float:
    if c1 * c2 == 0:
        return 0.0
    d = h2 - h1
    if abs(d) <= 180:
        return d
    return d - 360 if h2 > h1 else d + 360


def _hue_mean(h1: float, h2: float, c1: float, c2: float) -> float:
    if c1 * c2 == 0:
        return h1 + h2
    if abs(h1 - h2) <= 180:
        return (h1 + h2) / 2
    return (h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2


def delta_e2000(c1: str, c2: str) -> float:
    """두 색(CSS 글자) 사이의 ΔE2000. 같은 색이면 0."""
    L1, a1, b1 = _lab(parse_color(c1))
    L2, a2, b2 = _lab(parse_color(c2))
    Cb = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(_hue_delta(h1p, h2p, C1p, C2p) / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hbp = _hue_mean(h1p, h2p, C1p, C2p)
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dth = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    val = (dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh)
    return math.sqrt(max(val, 0.0))


# ---------------- 토큰 대응표 ----------------
def _check_pair(i: int, p: Any) -> dict[str, str]:
    """대응표 짝 하나를 검사한다. 근거 칸은 장부 번호와 날짜 꼴만 받는다."""
    if not isinstance(p, dict) or set(p) != _PAIR_KEYS:
        raise ValueError(f"대응표 {i}번 짝: 칸은 mock · app · approval 셋뿐이어야 합니다")
    ap = p["approval"]
    if not isinstance(ap, dict) or set(ap) != _APPROVAL_KEYS:
        raise ValueError(f"대응표 {i}번 짝: approval 은 ledger · date 둘뿐이어야 합니다")
    if not (isinstance(ap["ledger"], str) and _LEDGER_RE.match(ap["ledger"])):
        raise ValueError(f"대응표 {i}번 짝: ledger 는 '창번호앞8자:줄번호' 꼴이어야 합니다")
    if not (isinstance(ap["date"], str) and _DATE_RE.match(ap["date"])):
        raise ValueError(f"대응표 {i}번 짝: date 는 YYYY-MM-DD 꼴이어야 합니다")
    for k in ("mock", "app"):
        if not (isinstance(p[k], str) and re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", p[k])):
            raise ValueError(f"대응표 {i}번 짝: {k} 는 #rrggbb 색이어야 합니다")
    return {"mock": p["mock"], "app": p["app"]}


def validate_token_map(data: Any) -> list[dict[str, str]]:
    """대응표 내용을 검사하고 (시안 색, 앱 색) 짝 목록을 돌려준다. 어긋나면 ValueError."""
    if not isinstance(data, dict) or set(data) != {"pairs"} or not isinstance(data["pairs"], list):
        raise ValueError("대응표는 {'pairs': [...]} 꼴이어야 합니다")
    return [_check_pair(i, p) for i, p in enumerate(data["pairs"])]


def load_token_map(path: str | Path | None = None) -> list[dict[str, str]]:
    """대응표 파일을 읽어 검사한 짝 목록을 돌려준다."""
    p = Path(path) if path else DEFAULT_MAP_PATH
    return validate_token_map(json.loads(p.read_text(encoding="utf-8")))


def _color_key(css: str) -> tuple[int, int, int]:
    r, g, b = parse_color(css)
    return round(r), round(g), round(b)


def colors_match(mock_css: str, real_css: str, pairs: Iterable[dict[str, str]] = ()) -> tuple[bool, float]:
    """(같은가, ΔE). 대응표의 짝이면 ΔE 와 상관없이 같다고 본다."""
    mk, rk = _color_key(mock_css), _color_key(real_css)
    for p in pairs:
        if _color_key(p["mock"]) == mk and _color_key(p["app"]) == rk:
            return True, delta_e2000(mock_css, real_css)
    d = delta_e2000(mock_css, real_css)
    return d <= DELTA_E_LIMIT, d


# ---------------- 글자 ----------------
def mask_text(text: str, extra_patterns: Iterable[str] = ()) -> str:
    """자료에 따라 바뀌는 숫자(쉼표 · 소수점 포함)와 `extra_patterns`(이름 등)를 가린다."""
    t = re.sub(r"\s+", " ", text or "").strip()
    for pat in extra_patterns:
        t = re.sub(pat, "◇", t)
    return _NUMBER_RE.sub("#", t)


def _px(v: Any) -> float:
    m = re.search(r"-?[0-9.]+", str(v or ""))
    return float(m.group(0)) if m else 0.0


def _line_label(m: dict) -> str:
    sl = m.get("srcLine")
    return f"L{sl}" if sl else "어림 불가"


# ---------------- 짝짓기 ----------------
def pair_items(mock: list[dict], real: list[dict], extra_patterns: Iterable[str] = ()) -> tuple[list, list, list]:
    """(종류, 가린 글자)로 짝을 짓는다. 같은 키가 여럿이면 읽는 순서대로 하나씩. (짝, 빠짐, 더함) 반환."""
    pool: dict[tuple, list[int]] = {}
    for i, r in enumerate(real):
        pool.setdefault((r.get("kind"), mask_text(r["text"], extra_patterns)), []).append(i)
    pairs, missing, used = [], [], set()
    for mi, m in enumerate(mock):
        cand = pool.get((m.get("kind"), mask_text(m["text"], extra_patterns)))
        if cand:
            ri = cand.pop(0)
            used.add(ri)
            pairs.append((mi, ri))
        else:
            missing.append(mi)
    extra = [i for i in range(len(real)) if i not in used]
    return pairs, missing, extra


def _look_diffs(m: dict, r: dict, token_pairs: list[dict[str, str]]) -> list[str]:
    """모양 3: 글자 크기 · 굵기 · 글자색 · 바탕색 · 둥글기."""
    out: list[str] = []
    if abs(_px(m.get("fontSize")) - _px(r.get("fontSize"))) > SIZE_LIMIT_PX:
        out.append(f"글자 크기 {m.get('fontSize')}→{r.get('fontSize')}")
    if str(m.get("fontWeight")) != str(r.get("fontWeight")):
        out.append(f"굵기 {m.get('fontWeight')}→{r.get('fontWeight')}")
    for key, name in (("color", "글자색"), ("effBg", "바탕색")):
        ok, d = colors_match(m.get(key, ""), r.get(key, ""), token_pairs)
        if not ok:
            out.append(f"{name} {m.get(key)}→{r.get(key)} (ΔE {d:.1f})")
    if abs(_px(m.get("radius")) - _px(r.get("radius"))) > RADIUS_LIMIT_PX:
        out.append(f"둥글기 {m.get('radius')}→{r.get('radius')}")
    return out


def _group_boxes(items: list[dict]) -> dict[str, tuple[float, float, float]]:
    """무리마다 (왼쪽 x, 위쪽 y, 폭). 무리 안 모든 덩어리를 감싼 네모."""
    acc: dict[str, list[float]] = {}
    for it in items:
        g = it.get("group") or ""
        x0, y0, x1 = float(it["x"]), float(it["y"]), float(it["x"]) + float(it["w"])
        a = acc.setdefault(g, [x0, y0, x1])
        a[0], a[1], a[2] = min(a[0], x0), min(a[1], y0), max(a[2], x1)
    return {g: (a[0], a[1], a[2] - a[0]) for g, a in acc.items()}


def _gaps(items: list[dict]) -> dict[int, tuple[str, float] | None]:
    """덩어리마다 같은 무리 안 바로 앞 덩어리와의 간격. 같은 줄이면 ('x', 가로 간격), 아니면 ('y', 세로 간격)."""
    last: dict[str, dict] = {}
    out: dict[int, tuple[str, float] | None] = {}
    order = sorted(range(len(items)), key=lambda i: (items[i].get("group") or "", items[i]["y"], items[i]["x"]))
    for i in order:
        it, g = items[i], items[i].get("group") or ""
        p = last.get(g)
        if p is None:
            out[i] = None
        elif abs(it["y"] - p["y"]) < ROW_TOLERANCE_PX:
            out[i] = ("x", float(it["x"]) - (float(p["x"]) + float(p["w"])))
        else:
            out[i] = ("y", float(it["y"]) - (float(p["y"]) + float(p["h"])))
        last[g] = it
    return out


def _layout_diffs(m: dict, r: dict, ctx: dict) -> list[str]:
    """배치 4: 폭 · 높이, 무리 안 상대 자리, 이웃과의 간격. 기준은 무리 폭의 4% 와 8px 중 큰 값."""
    gm, gr = ctx["box_m"][m.get("group") or ""], ctx["box_r"][r.get("group") or ""]
    tol = max(LAYOUT_RATIO * gm[2], LAYOUT_MIN_PX)
    out: list[str] = []
    for key, name in (("w", "폭"), ("h", "높이")):
        if abs(float(m[key]) - float(r[key])) > tol:
            out.append(f"{name} {float(m[key]):.0f}px→{float(r[key]):.0f}px")
    for axis, idx, name in (("x", 0, "가로 자리"), ("y", 1, "세로 자리")):
        a, b = float(m[axis]) - gm[idx], float(r[axis]) - gr[idx]
        if abs(a - b) > tol:
            out.append(f"{name} {a:.0f}px→{b:.0f}px")
    gp, gq = ctx["gap_m"].get(ctx["mi"]), ctx["gap_r"].get(ctx["ri"])
    if gp and gq and gp[0] == gq[0] and abs(gp[1] - gq[1]) > tol:
        out.append(f"이웃 간격({'가로' if gp[0] == 'x' else '세로'}) {gp[1]:.0f}px→{gq[1]:.0f}px")
    return out


def _lis_keep(seq: list[int]) -> set[int]:
    """가장 긴 늘어나는 부분열의 자리 번호 집합(순서가 지켜진 것들)."""
    if not seq:
        return set()
    tails: list[int] = []
    tail_idx: list[int] = []
    prev = [-1] * len(seq)
    for i, v in enumerate(seq):
        lo, hi = 0, len(tails)
        while lo < hi:
            mid = (lo + hi) // 2
            if tails[mid] < v:
                lo = mid + 1
            else:
                hi = mid
        if lo == len(tails):
            tails.append(v)
            tail_idx.append(i)
        else:
            tails[lo], tail_idx[lo] = v, i
        prev[i] = tail_idx[lo - 1] if lo else -1
    keep, k = set(), tail_idx[-1]
    while k != -1:
        keep.add(k)
        k = prev[k]
    return keep


def order_diffs(mock: list[dict], real: list[dict], pairs: list[tuple[int, int]]) -> dict[int, str]:
    """차례 2: 같은 무리 안에서 읽는 순서가 뒤바뀐 시안 항목 번호 → 설명."""
    def rank(items: list[dict]) -> dict[int, int]:
        order = sorted(range(len(items)), key=lambda i: (items[i]["y"] // ROW_TOLERANCE_PX, items[i]["x"]))
        return {i: n for n, i in enumerate(order)}

    rk_m, rk_r = rank(mock), rank(real)
    by_group: dict[str, list[tuple[int, int]]] = {}
    for mi, ri in pairs:
        by_group.setdefault(mock[mi].get("group") or "", []).append((mi, ri))
    moved: dict[int, str] = {}
    for grp in by_group.values():
        grp.sort(key=lambda p: rk_m[p[0]])
        keep = _lis_keep([rk_r[ri] for _, ri in grp])
        for n, (mi, ri) in enumerate(grp):
            if n not in keep:
                moved[mi] = f"차례 {n + 1}번째→{sorted(rk_r[x[1]] for x in grp).index(rk_r[ri]) + 1}번째"
    return moved


def column_diffs(mock: list[dict], real: list[dict], pairs: list[tuple[int, int]]) -> dict[int, str]:
    """표 칸 폭 비율: 같은 무리의 `th` 폭 합에 견준 비율이 4%p 넘게 다르면 시안 항목 번호 → 설명."""
    def share(items: list[dict]) -> dict[int, float]:
        tot: dict[str, float] = {}
        for it in items:
            if it.get("kind") == "th":
                tot[it.get("group") or ""] = tot.get(it.get("group") or "", 0.0) + float(it["w"])
        return {i: float(it["w"]) / tot[it.get("group") or ""] for i, it in enumerate(items)
                if it.get("kind") == "th" and tot.get(it.get("group") or "")}

    sm, sr = share(mock), share(real)
    out: dict[int, str] = {}
    for mi, ri in pairs:
        if mi in sm and ri in sr and abs(sm[mi] - sr[ri]) > COLUMN_RATIO_LIMIT:
            out[mi] = f"칸 폭 비율 {sm[mi] * 100:.0f}%→{sr[ri] * 100:.0f}%"
    return out


# ---------------- 견주기 ----------------
def compare_items(mock: list[dict], real: list[dict], token_pairs: list[dict[str, str]] | None = None,
                  extra_patterns: Iterable[str] = ()) -> list[dict]:
    """시안 목록과 실제 목록을 견준다. 줄마다 {item, mock, real, verdict, diffs, m, r} 를 돌려준다.

    token_pairs 는 `load_token_map()` 결과(없으면 짝 없음). 같은 목록 둘이면 모두 같음이다.
    """
    tp = token_pairs or []
    pairs, missing, extra = pair_items(mock, real, extra_patterns)
    ctx0 = {"box_m": _group_boxes(mock), "box_r": _group_boxes(real), "gap_m": _gaps(mock), "gap_r": _gaps(real)}
    moved, cols = order_diffs(mock, real, pairs), column_diffs(mock, real, pairs)
    rows: list[dict] = []
    for mi, ri in pairs:
        m, r = mock[mi], real[ri]
        diffs = _look_diffs(m, r, tp) + _layout_diffs(m, r, {**ctx0, "mi": mi, "ri": ri})
        diffs += [d for d in (moved.get(mi), cols.get(mi)) if d]
        rows.append(_row(m, r, DIFF_PREFIX + "; ".join(diffs) if diffs else SAME, diffs))
    rows += [_row(mock[i], None, MISSING, []) for i in missing]
    rows += [_row(None, real[i], EXTRA, []) for i in extra]
    return rows


def _row(m: dict | None, r: dict | None, verdict: str, diffs: list[str]) -> dict:
    src = m or r or {}
    return {"item": f"{src.get('kind')} '{src.get('text')}'",
            "mock": _line_label(m) if m else "-", "real": "있음" if r else "-",
            "verdict": verdict, "diffs": diffs, "m": m, "r": r}


def has_difference(rows: list[dict]) -> bool:
    """같음이 아닌 줄이 하나라도 있으면 True(끝 코드 1 의 근거)."""
    return any(r["verdict"] != SAME for r in rows)
