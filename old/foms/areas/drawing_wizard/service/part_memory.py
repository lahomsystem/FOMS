"""그림 조각 기억의 규칙.

사람이 고른 그림의 특징은 프로세스마다 한 벌만 들고 있는다. 옛 주소와 새 주소가 함께 도는 동안에도 한 벌이어야
하므로 `_INDEX` 와 `DEFAULT_POLICY` 는 옛 자리에서 빌려 쓴다. 옛 코드를 지울 때 그 클래스째 이리로 옮긴다.
"""

from __future__ import annotations

import base64
import binascii
import re
from typing import Optional

import numpy as np
from sqlalchemy.orm import Query, Session

from foms.areas.drawing_wizard.queries.part_memory import UNSURE, rows_with_feature
from foms.core.settings import saved_setting
from foms.services.drawing_wizard_part_memory import _INDEX, DEFAULT_POLICY
from models import DrawingPartMemory, Order

POLICY_KEY = "drawing_part_memory"

FEAT_DIM = 768
FEAT_BYTES = FEAT_DIM * 2
FEAT_B64_LEN = 2048
MAX_ITEMS = 30
SOURCES = ("ai", "user")
_FEAT_V_RE = re.compile(r"^[a-z0-9.-]{1,16}$")
_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
_DOOR_PAIRS = (frozenset({"정면·내부", "정면·도어"}), frozenset({"입체·내부", "입체·도어"}))
_NEIGHBORS = 8

#: 서버를 점검하려고 만든 가짜 주문의 고객 이름 앞머리(docs/guides/REAL_SERVER_TEST_ACCOUNT.md)
TEST_ORDER_PREFIX = "CLAUDE-TEST-"


class PartMemoryError(ValueError):
    """요청 형식이 틀렸다(400)."""


def real_orders(query: Query) -> Query:
    """기억 줄 조회에서 시험 주문(고객 이름 ``CLAUDE-TEST-``)과 휴지통 주문 줄을 뺀다.

    빼지 않으면 점검용 그림이 학습 요약의 숫자에 섞이고, 점검용 그림에 고른 이름표를 실제 주문의 그림이 따른다.
    줄을 지우지는 않으므로 휴지통에서 되살린 주문의 줄은 다시 쓰인다.
    """
    return query.join(Order, Order.id == DrawingPartMemory.order_id).filter(
        Order.not_deleted_filter(), ~Order.customer_name.startswith(TEST_ORDER_PREFIX))


def _policy_value(default: bool | float, value: object) -> bool | float:
    """저장된 칸 하나. 형식이 틀리면 기본값이다."""
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0.5 <= value <= 1:
        return float(value)
    return default


def load_policy(session: Session) -> dict:
    """켜고 끄기와 문턱 값. 저장한 것이 없거나 형식이 틀린 칸은 기본값으로 읽어 마법사가 멈추지 않게 한다."""
    stored = saved_setting(session, POLICY_KEY).value
    if not isinstance(stored, dict):
        return dict(DEFAULT_POLICY)
    return {key: _policy_value(default, stored.get(key)) for key, default in DEFAULT_POLICY.items()}


def _decode_feat(text: object) -> Optional[np.ndarray]:
    """base64 float16 × 768 → 정규화한 float32. 길이·유한값·L2(0.9~1.1)가 틀리면 None."""
    if not isinstance(text, str) or len(text) != FEAT_B64_LEN:
        return None
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(raw) != FEAT_BYTES:
        return None
    vec = np.frombuffer(raw, dtype="<f2").astype(np.float32)
    if not np.all(np.isfinite(vec)):
        return None
    norm = float(np.linalg.norm(vec))
    if not 0.9 <= norm <= 1.1:
        return None
    return vec / norm


def _key_ok(order_id: int, key: object) -> bool:
    """그 주문의 도면 그림 자리를 가리키는 키인지 본다."""
    prefix = f"orders/{order_id}/drawing_wizard/assets/"
    return isinstance(key, str) and key.startswith(prefix) and len(key) <= 500 and ".." not in key


def _items_list(items: object) -> list:
    """보낸 그림 목록. 비었거나 한 번에 받는 수를 넘으면 거절한다."""
    if not isinstance(items, list) or not items:
        raise PartMemoryError("기억할 그림이 없습니다.")
    if len(items) > MAX_ITEMS:
        raise PartMemoryError(f"한 번에 {MAX_ITEMS}장까지 보낼 수 있습니다.")
    return items


def _feature_part(item: dict) -> dict:
    """그림 특징과 그 특징을 뽑은 판."""
    if "f" not in item:
        return {}
    vec = _decode_feat(item.get("f"))
    fv = item.get("fv")
    if vec is None or not (isinstance(fv, str) and _FEAT_V_RE.match(fv)):
        raise PartMemoryError("그림 특징 값이 올바르지 않습니다.")
    return {"feat": vec.astype("<f2").tobytes(), "fv": fv}


def _label_part(item: dict, labels: tuple) -> dict:
    """이름표와, 그 이름표를 누가 붙였는지."""
    if "label" not in item:
        return {}
    if item["label"] not in labels or item.get("src") not in SOURCES:
        raise PartMemoryError("그림 종류 값이 올바르지 않습니다.")
    return {"label": item["label"], "src": item["src"]}


def _guess_part(item: dict, labels: tuple) -> dict:
    """AI 가 짐작한 종류."""
    if "ai" not in item:
        return {}
    if item["ai"] not in labels:
        raise PartMemoryError("그림 종류 AI 짐작 값이 올바르지 않습니다.")
    return {"ai": item["ai"]}


def _confidence_part(item: dict) -> dict:
    """AI 가 그 짐작을 얼마나 믿는지(0~1)."""
    if "conf" not in item:
        return {}
    conf = item["conf"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise PartMemoryError("그림 종류 확신 값이 올바르지 않습니다.")
    return {"conf": float(conf)}


def _head_part(item: dict, head_re: re.Pattern) -> dict:
    """짐작한 AI 의 판 번호."""
    if "head" not in item:
        return {}
    if not (isinstance(item["head"], str) and head_re.match(item["head"])):
        raise PartMemoryError("그림 종류 판 번호가 올바르지 않습니다.")
    return {"head": item["head"]}


def parse_items(order_id: int, items: object, *, labels: tuple, head_re: re.Pattern) -> list[dict]:
    """남길 그림 줄을 검사해 ``[{key, feat?, fv?, label?, src?, ai?, conf?, head?}]`` 로 돌려준다.

    Raises:
        PartMemoryError: 한 줄이라도 틀렸을 때. 여러 칸이 틀렸으면 키 · 특징 · 이름표 · 짐작 · 확신 · 판 번호 차례로 먼저 걸린 것을 알린다.
    """
    rows = []
    for item in _items_list(items):
        if not isinstance(item, dict) or not _key_ok(order_id, item.get("key")):
            raise PartMemoryError("그림 키가 올바르지 않습니다.")
        rows.append({
            "key": item["key"],
            **_feature_part(item),
            **_label_part(item, labels),
            **_guess_part(item, labels),
            **_confidence_part(item),
            **_head_part(item, head_re),
        })
    return rows


def parse_follow_items(items: object, *, labels: tuple) -> list[dict]:
    """따르기 줄 검증 → ``[{id, vec, fv, key?, ai?, conf?, label?}]`` (label = 화면 이름표 — 확신이 낮으면 미분류)."""
    out = []
    for item in _items_list(items):
        if not isinstance(item, dict) or not (isinstance(item.get("id"), str) and _ID_RE.match(item["id"])):
            raise PartMemoryError("그림 id 가 올바르지 않습니다.")
        vec = _decode_feat(item.get("f"))
        fv = item.get("fv")
        if vec is None or not (isinstance(fv, str) and _FEAT_V_RE.match(fv)):
            raise PartMemoryError("그림 특징 값이 올바르지 않습니다.")
        ai = item.get("ai")
        conf = item.get("conf")
        shown = item.get("label")
        out.append({
            "id": item["id"], "vec": vec, "fv": fv,
            "key": item.get("key") if isinstance(item.get("key"), str) else "",
            "ai": ai if ai in labels else "",
            "label": shown if shown in labels else (ai if ai in labels else ""),
            "conf": float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) else 0.0,
        })
    return out


def parse_spread(order_id: int, body: dict, *, labels: tuple) -> dict:
    """같이 고치기 요청 검증 → ``{key, label, items: [{id, key, label}]}``."""
    if not _key_ok(order_id, body.get("key")) or body.get("label") not in labels or body.get("label") == UNSURE:
        raise PartMemoryError("고친 그림 값이 올바르지 않습니다.")
    items = []
    for item in _items_list(body.get("items")):
        if (not isinstance(item, dict) or not (isinstance(item.get("id"), str) and _ID_RE.match(item["id"]))
                or not _key_ok(order_id, item.get("key")) or item.get("label") not in labels):
            raise PartMemoryError("같이 고칠 그림 값이 올바르지 않습니다.")
        items.append({"id": item["id"], "key": item["key"], "label": item["label"]})
    return {"key": body["key"], "label": body["label"], "items": items}


def _door_only(a: str, b: str) -> bool:
    """두 종류가 같은 그림의 내부와 도어 사이로만 다른지 본다."""
    return a != b and any(a in pair and b in pair for pair in _DOOR_PAIRS)


def decide(head_label: str, head_conf: float, neighbors: list[tuple], policy: dict,
           shown: Optional[str] = None) -> Optional[dict]:
    """이웃(닮음 큰 순 ``[(sim, label, order_id)]``) → 따를 종류 또는 None.

    ``head_label`` 은 AI 첫 짐작(가장 큰 확률), ``shown`` 은 화면 이름표(확신이 문턱보다 낮으면 미분류 — 없으면 첫 짐작).
    - 가장 닮은 것이 min_sim 아래면 None. 문턱을 넘은 기억끼리 종류가 갈리면 ``{conflict: True}``.
    - 기억 종류가 화면 이름표와 같으면 바꿀 것이 없다(None). AI 가 헷갈려 미분류로 둔 그림은 첫 짐작이 같아도 따른다.
    - 내부/도어만 다르거나 AI 가 strict_conf 이상 자신 있던 짐작을 뒤집을 때는 min_sim_door 를 넘어야 한다.
    """
    shown = head_label if shown is None else shown
    if not neighbors or neighbors[0][0] < policy["min_sim"]:
        return None
    agree = [n for n in neighbors if n[0] >= policy["min_sim"]]
    labels = {n[1] for n in agree}
    top_sim = round(float(neighbors[0][0]), 3)
    if len(labels) > 1:
        return {"label": None, "sim": top_sim, "n": len(agree), "conflict": True}
    label = agree[0][1]
    if label == shown:
        return None
    strict = _door_only(label, head_label) or (
        label != head_label and shown not in ("", UNSURE) and head_conf >= policy["strict_conf"])
    if strict and neighbors[0][0] < policy["min_sim_door"]:
        return None
    return {"label": label, "sim": top_sim, "n": len(agree), "conflict": False}


def _nearest(item: dict, order_id: int, feats: np.ndarray, owners: list[tuple]) -> list[tuple]:
    """이 그림과 가장 닮은 사람 기억 ``[(닮음, 이름표, 주문 번호)]``. 닮은 것이 앞이고 자기 자신은 뺀다."""
    sims = feats @ item["vec"]
    found = []
    for i in np.argsort(-sims)[: _NEIGHBORS + 1]:
        _, label, oid, key = owners[int(i)]
        if oid != order_id or key != item["key"]:
            found.append((float(sims[int(i)]), label, oid))
    return found[:_NEIGHBORS]


def _follow_one(item: dict, order_id: int, memories: tuple[np.ndarray, list[tuple]] | None, policy: dict) -> Optional[dict]:
    """그림 하나가 따를 종류와, 가장 닮은 기억이 같은 주문의 것인지(``scope``). 따를 것이 없으면 None."""
    if memories is None:
        return None
    neighbors = _nearest(item, order_id, *memories)
    verdict = decide(item["ai"], item["conf"], neighbors, policy, shown=item["label"])
    if verdict is not None:
        verdict["scope"] = "order" if neighbors[0][2] == order_id else "other"
    return verdict


def follow(session: Session, order_id: int, items: list[dict], policy: dict) -> dict:
    """새 그림마다 사람 기억에서 따를 종류 → ``{id: {label, sim, n, conflict, scope} | None}``."""
    with _INDEX.lock:
        _INDEX.refresh(session)
        return {item["id"]: _follow_one(item, order_id, _INDEX.mats.get(item["fv"]), policy) for item in items}


def spread(session: Session, order_id: int, req: dict, policy: dict) -> list[dict]:
    """고친 그림과 닮은 같은 시트 AI 이름표 그림 → ``[{id, sim}]`` (닮음 큰 순)."""
    rows = rows_with_feature(session, order_id, [req["key"]] + [i["key"] for i in req["items"]])
    base = rows.get(req["key"])
    if base is None:
        return []
    bvec = np.frombuffer(base.feat, dtype="<f2").astype(np.float32)
    bvec /= max(float(np.linalg.norm(bvec)), 1e-9)
    out = []
    for item in req["items"]:
        mem = rows.get(item["key"])
        if (mem is None or item["key"] == req["key"] or item["label"] == req["label"]
                or mem.feat_v != base.feat_v or mem.src == "user"):
            continue   # 사람이 고른 그림은 같이 고치지 않는다
        vec = np.frombuffer(mem.feat, dtype="<f2").astype(np.float32)
        sim = float(vec @ bvec) / max(float(np.linalg.norm(vec)), 1e-9)
        need = policy["min_sim_door"] if _door_only(item["label"], req["label"]) else policy["min_sim"]
        if sim >= need:
            out.append({"id": item["id"], "sim": round(sim, 3)})
    out.sort(key=lambda x: -x["sim"])
    return out
