"""회사 지식 준비물의 가짜 AI 와 가짜 임베딩. 옛 모듈과 새 모듈에 함께 끼우는 자리는 `install` 하나다.

바깥으로 나가는 길은 다섯이다.

1. 임베딩: 옛 모듈과 새 모듈의 `_EMBEDDERS` 목록 둘에 같은 함수를 넣는다.
2. 글을 쓰는 AI: 두 코드가 모두 상담 두뇌의 `_default_client` 로 연결을 만든다. 그 함수 하나를 바꾸면 물어보기,
   문장으로 고치기, 부딪침 판정이 함께 바뀐다.
3. 사례 잇기 판정: 2번과 같은 함수로 연결을 만든다.
4. 알림과 대기열: 견줄 때는 `compare_server` 가 대기열을 바꿔 적어 둔다.
5. 그 밖: 준비물 서버의 `install_egress_guard` 가 막고 적는다.

`FOMS_QA_KNOWLEDGE_FAKES=0` 이면 끼우지 않는다. 그때 AI 를 부르면 5번에 걸린다.
답은 받은 글로만 정하므로 언제 불러도 같다.
"""
from __future__ import annotations

import importlib
import json
import math
import os
import re
import zlib
from types import SimpleNamespace
from typing import Any, Callable, Optional

SWITCH = "FOMS_QA_KNOWLEDGE_FAKES"
EMBEDDERS = ("foms.services.brain.embeddings", "foms.areas.knowledge.service.ask.embeddings")
#: 도구마다 걸린 시간을 재는 자리(옛 모듈 · 새 모듈)
TRACES = ("foms.services.erp_ontology.ask", "foms.areas.knowledge.service.erp.ask")
#: 문장으로 고치기가 걸린 시간을 재는 자리(옛 모듈 · 새 모듈)
REQUEST_CLOCKS = ("foms.services.brain.change_request", "foms.areas.knowledge.service.change.change_request")
#: 열쇠가 없으면 부르기 전에 멈춘다. 가짜를 뺐을 때 바깥으로 나가려는 것이 보이도록 꾸민 글을 넣는다.
KEYS = {"ANTHROPIC_API_KEY": "fixture-not-a-key", "VOYAGE_API_KEY": "fixture-not-a-key"}
#: 이 컴퓨터 안의 중계 프로그램을 거치면 안쪽 연결로 보여 막는 자리를 지나친다. 준비물 서버는 늘 곧바로 부르게 한다.
NO_RELAY = {"NO_PROXY": "*", "no_proxy": "*"}
DIMENSION = 1024
UNKNOWN_WORD, FAIL_WORD = "모르는", "고장"
_CANDIDATES = re.compile(r"\[후보 항목[^\]]*\]\n(.*)\n\n위 규칙대로", re.S)


def fake_vector(text: str) -> list[float]:
    """글자 두 개씩 세어 만든 벡터(길이 1). 같은 낱말이 많은 글끼리 가깝다."""
    squeezed = "".join(text.split())
    counts = [0.0] * DIMENSION
    for at in range(max(1, len(squeezed) - 1)):
        counts[zlib.crc32(squeezed[at:at + 2].encode("utf-8")) % DIMENSION] += 1.0
    size = math.sqrt(sum(value * value for value in counts)) or 1.0
    return [round(value / size, 6) for value in counts]


def fake_embedder(texts: list[str], _input_type: str, _timeout: float) -> tuple[list[list[float]], int]:
    """임베딩 함수와 같은 꼴: (벡터들, 토큰 수)."""
    return [fake_vector(text) for text in texts], sum(len(text) for text in texts)


def _ask_answer(user: str) -> dict[str, Any]:
    """물어보기 답. 첫 후보의 글을 그대로 옮기고 그 항목을 근거로 댄다."""
    out = {"answer": "", "evidence_ids": [], "check_ids": [], "unknown": True, "kind": "knowledge",
           "ask_team": "owner", "layer": "common", "confidence": "medium"}
    found = _CANDIDATES.search(user)
    usable = json.loads(found.group(1)).get("usable", []) if found else []
    if not usable or UNKNOWN_WORD in user:
        return out
    first = usable[0]
    return {**out, "answer": str(first.get("text") or first.get("name")), "evidence_ids": [first["key"]],
            "unknown": False, "confidence": "high"}


def change_answer(**rows: Any) -> dict[str, Any]:
    """문장으로 고치기 답. 준 칸만 채운다."""
    return {"summary": "문장대로 지식을 고친다", "updates": [], "creates": [], "retires": [], "links": [],
            "settings": [], "needs_code": [], "questions": [], "also_look": [], **rows}


def _judge_answer(_user: str) -> dict[str, Any]:
    return {"conflict": False, "why": "부딪치지 않음"}


def _case_answer(_user: str) -> dict[str, Any]:
    return {"pick": "none", "confidence": "low", "topic": "문짝 안내"}


def _change_answer(_user: str) -> dict[str, Any]:
    return change_answer(questions=["어느 제품에 적용합니까?"])


#: 답 꼴의 칸 이름 → 그 꼴로 답하는 함수. 칸 이름은 부르는 쪽이 넘긴 답 꼴에서 찾는다.
ANSWERS: dict[str, Callable[[str], dict[str, Any]]] = {
    "evidence_ids": _ask_answer, "conflict": _judge_answer, "pick": _case_answer, "updates": _change_answer}


class FakeClient:
    """AI 연결 흉내. 준 답(`fixed`)이 없으면 넘어온 답 꼴을 보고 고른다."""

    def __init__(self, fixed: Optional[dict[str, Any]] = None) -> None:
        self.fixed = fixed
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def with_options(self, **_options: Any) -> "FakeClient":
        """시간 제한 같은 것은 쓰지 않는다."""
        return self

    def close(self) -> None:
        """닫을 연결이 없다."""

    def _create(self, **params: Any) -> Any:
        import anthropic
        import httpx
        from anthropic.types.beta import BetaMessage

        user = str(params["messages"][0]["content"])
        if FAIL_WORD in user and self.fixed is None:
            raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://127.0.0.1/fixture"))
        text = json.dumps(self.fixed or self._pick(params)(user), ensure_ascii=False)
        return BetaMessage.model_validate({
            "id": "msg_fixture", "type": "message", "role": "assistant", "model": params["model"],
            "content": [{"type": "text", "text": text}],
            "stop_reason": "end_turn", "stop_sequence": None, "stop_details": None,
            "usage": {"input_tokens": 800, "output_tokens": 200, "cache_read_input_tokens": 0,
                      "cache_creation_input_tokens": 0}})

    @staticmethod
    def _pick(params: dict[str, Any]) -> Callable[[str], dict[str, Any]]:
        fields = params["output_config"]["format"]["schema"]["properties"]
        for name, answer in ANSWERS.items():
            if name in fields:
                return answer
        raise LookupError(f"준비물에 없는 답 꼴입니다: {sorted(fields)}")


def _still() -> float:
    """늘 같은 시각을 주는 시계."""
    return 0.0


def _hold_trace(trace: type) -> None:
    """실행 기록에 적히는 걸린 시간을 늘 0 으로 만든다. 잰 시간은 돌릴 때마다 달라 견줄 수 없다."""
    begin = trace.__post_init__

    def held(self: Any) -> None:
        """시계를 멈춘 것으로 바꾸고 원래 시작을 부른다."""
        self.clock = _still
        begin(self)

    trace.__post_init__ = held


def steady_clocks() -> list[str]:
    """물어보기와 문장으로 고치기가 재는 시간을 옛 모듈과 새 모듈에서 함께 멈춘다. 멈춘 모듈 이름을 돌려준다."""
    done = []
    for name in TRACES + REQUEST_CLOCKS:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError:
            continue  # 새 구역이 아직 없거나, 옛 코드를 이미 지운 나무
        if name in TRACES:
            _hold_trace(module.Trace)
        else:
            module.time = SimpleNamespace(monotonic=_still)
        done.append(name)
    return done


def install() -> list[str]:
    """가짜를 끼운다. 끼운 자리 이름을 돌려준다. 스위치를 끄면 빈 목록."""
    if os.environ.get(SWITCH) == "0":
        return []
    brain = importlib.import_module("foms.services.cs_agent.brain")
    brain._default_client = FakeClient  # noqa: SLF001 — 두 코드가 연결을 만드는 한 곳
    done = ["foms.services.cs_agent.brain"]
    for name in EMBEDDERS:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError:
            continue  # 새 구역이 아직 없거나, 옛 코드를 이미 지운 나무
        if fake_embedder not in module._EMBEDDERS:  # noqa: SLF001 — 끼우는 자리
            module._EMBEDDERS.append(fake_embedder)  # noqa: SLF001
        done.append(name)
    return done
