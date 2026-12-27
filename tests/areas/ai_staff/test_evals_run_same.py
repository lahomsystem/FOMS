"""평가가 초안을 한 번 만드는 길과 줄 넣기 · 코드 열쇠가 옛 자리와 새 자리에서 같은지 본다. 두뇌와 대기열은 가짜다."""

from __future__ import annotations

import datetime
import importlib
from decimal import Decimal
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.ai_staff.service.evals import base as new_base
from foms.areas.ai_staff.service.evals import resume as new_resume
from foms.areas.ai_staff.service.evals import run as new_run
from foms.services.ai_staff import evals as old_base
from foms.services.ai_staff import evals_run as old_run
from foms.services.cs_agent import brain, brain_prompt
from foms.services.cs_agent.brain_photos import UNREAD_LABELS, PhotoEntry
from foms.services.cs_agent.brain_spend import BrainUnavailable
from foms.services.cs_agent.masking import MaskLeak
from foms.services.cs_agent.state import KST
from foms.services.jobs import queue as job_queue
from tests.areas.ai_staff.evals_pair import clear, on_the_old_side, share_imports, stored, watched

ev = on_the_old_side("tests.domains.test_ai_staff_evals")

NOW = datetime.datetime(2026, 5, 20, 14, 0, tzinfo=KST)
ASKED_AT = datetime.datetime(2026, 5, 10, 20, 0)  # UTC 로 적힌 때 — 한국은 다음 날이다


#: 이름 → 길에서 만나는 것. 없는 칸은 :func:`draft` 가 채운다.
DRAFTS: dict[str, dict[str, Any]] = {
    "아무것도 안 붙음": {},
    "물건 칸": {"block": ("공통 하나", "물건 둘"), "common": ("공통 하나",)},
    "공통 칸만": {"block": ("공통 하나",), "common": ("공통 하나",)},
    "견적 줄": {"quote": ("계산 줄 하나",), "quote_cost": "2"},
    "견적에서 돈을 다 씀": {"quote": ("계산 줄 하나",), "quote_cost": "10"},
    "견적 뒤 돈이 조금 남음": {"quote": ("계산 줄 하나",), "quote_cost": "9.5"},
    "외워 둔 지시문이 없음": {"system": [{"text": "x"}]},
    "외워 둔 지시문만 있음": {"system": [{"cache_control": {}}]},
    "견적이 터짐": {"quote_error": RuntimeError("합성 실패"), "quote_cost": "1.5"},
    "돈 줄이 줄어듦": {"quote_cost": "-1"},
    "사진": {"photos": True},
    "비슷한 상담": {"cases": (("지난 물음", "지난 답"),), "cases_on": True},
    "비슷한 상담 끔": {"cases": (("지난 물음", "지난 답"),)},
    "비슷한 상담 없음": {"cases": (), "cases_on": True},
    "비슷한 상담 꼴이 틀림": {"cases": ("짝이 아님",), "cases_on": True},
    "생긴 때를 모름": {"cases": (("지난 물음", "지난 답"),), "cases_on": True, "asked_at": None},
    "모두 붙음": {"block": ("물건 하나",), "quote": ("계산 줄 하나",), "quote_cost": "1", "photos": True, "cases_on": True,
              "cases": (("지난 물음", "지난 답"),)},
    "가림에 걸림": {"leak": True},
    "두뇌가 못 받음": {"send_error": BrainUnavailable("timeout"), "send_cost": "3"},
    "정산이 터짐": {"settle_error": RuntimeError("합성 실패"), "send_cost": "3"},
    "보내는 돈이 1 보다 적음": {"send_cost": "0.25"},
    "보내는 사이 돈 줄이 줄어듦": {"send_cost": "-2"},
    "상담 번호 꼴이 틀림": {"chat_id": "틀린 번호 !"},
}


def draft(monkeypatch: pytest.MonkeyPatch, module: ModuleType, plan: dict[str, Any]) -> dict[str, Any]:
    """한 자리에서 초안 한 번을 만들고 답(또는 터진 것) · 셈 · 부른 차례를 모은다."""
    seen: list[Any] = []
    line = [Decimal("5")]  # 평가 돈 줄의 오늘 돈

    def note(name: str, value: Any) -> Any:
        def fake(*args: Any, **kwargs: Any) -> Any:
            seen.append((name, tuple(repr(arg) for arg in args if arg is not session), sorted((k, repr(v)) for k, v in kwargs.items()
                                                                                         if v is not session)))
            return value
        return fake

    def with_quote(_session: Any, api: Any, knowledge: Any, request: Any, now: Any, blocks: Any, turn_id: int, *, cap: Any) -> Any:
        seen.append(("견적", api, knowledge is ev.KNOWLEDGE, request.onto_lines, now, dict(blocks), turn_id, cap))
        line[0] += Decimal(plan.get("quote_cost", "0"))
        if "quote_error" in plan:
            raise plan["quote_error"]
        return module.dataclasses.replace(request, calculator_lines=plan["quote"]) if "quote" in plan else request

    def params(request: Any, conversation: str, asked_at: Any, cfg: Any) -> dict[str, Any]:
        seen.append(("지시문", conversation, asked_at, cfg is plan_cfg, request.calculator_lines, request.onto_lines, request.cases,
                     len(request.photos), request.chat_id, request.medium, request.purpose, request.daytime, request.realtime))
        return {"model": "가짜 두뇌", "output_config": {"effort": "low"}, "system": plan.get("system", [{"text": "x"}, {"cache_control": {}}])}

    def send(*args: Any, **kwargs: Any) -> tuple[str, int, Decimal]:
        seen.append(("보내기", args, sorted((k, str(v)) for k, v in kwargs.items() if k not in ("session", "cfg"))))
        line[0] += Decimal(plan.get("send_cost", "1"))
        if "send_error" in plan:
            raise plan["send_error"]
        return "응답", 120, Decimal("3")

    def settle(_session: Any, reserved: Any, cost: Any, *, now: Any, key: str) -> None:
        seen.append(("정산", reserved, cost, now, key))
        if "settle_error" in plan:
            raise plan["settle_error"]

    def spent_today(_session: Any, *, now: Any, key: str) -> Decimal:
        seen.append(("돈 읽기", now, key))
        return line[0]

    def clean(_text: str) -> None:
        seen.append("가림 확인")
        if plan.get("leak"):
            raise MaskLeak({"phone": 1})

    session = SimpleNamespace(commit=lambda: seen.append("커밋"))
    plan_cfg = {"eval_cases_enabled": True} if plan.get("cases_on") else {}
    photos = (PhotoEntry(1, unread=next(iter(UNREAD_LABELS))),) if plan.get("photos") else ()
    fakes = {"onto_lines": note("물건 칸", (plan.get("block", ()), False)), "common_lines": note("공통 칸", plan.get("common", ())),
             "with_quote": with_quote, "stored_photos": note("사진", photos), "spent_today": spent_today, "settle_spend": settle,
             "similar_cases_for_question": note("비슷한 상담", plan.get("cases", ())), "require_masked": clean,
             "eval_cases_on": lambda cfg: bool(cfg), "switch_value": lambda _cfg, name: f"칸 {name}", "image_mode": lambda _cfg: "off"}
    case = old_run.store.EvalCase(turn_id=7, kind="past", brand="LAHOM", chat_id=plan.get("chat_id", "pair-chat-7"),
                                  question="합성 질문 010-0000-0000", context="[직원] 안녕하세요\n[손님] 합성 앞 말\n머리표 없는 줄",
                                  asked_at=plan.get("asked_at", ASKED_AT))
    run = module._Run(session=session, run_id=1, settings=SimpleNamespace(cap_usd=Decimal("10")), cfg=plan_cfg, api="두뇌 손님",
                      knowledge={"LAHOM": ev.KNOWLEDGE}, fixed_now=NOW, started=0.0)
    with monkeypatch.context() as patch:
        for name, fake in fakes.items():
            patch.setattr(module, name, fake)
        patch.setattr(brain, "_params", params)
        patch.setattr(brain, "_send", send)
        patch.setattr(brain, "_result", lambda request, response, **rest: ("결과", request, response, rest))
        patch.setattr(brain_prompt, "usage_cost", lambda response, model: (("토큰", response, model), Decimal("1")))
        try:
            answer: Any = module._draft(run, case, ev.KNOWLEDGE, Decimal("10"))
        except Exception as exc:  # noqa: BLE001 — 두 자리가 같은 것을 던지는지 견준다
            answer = (type(exc).__name__, str(exc))
    return {"답": answer, "차례": seen, "셈": run.tally.fields(), "쓴 돈": run.tally.spent, "물건 칸": run.blocks, "사진": run.photos}


@pytest.mark.parametrize("name", DRAFTS)
def test_one_draft_is_the_same_in_both_places(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    share_imports(monkeypatch, old_run, new_run)
    old = draft(monkeypatch, old_run, DRAFTS[name])
    new = draft(monkeypatch, new_run, DRAFTS[name])
    for part in old:
        assert new[part] == old[part], part


def test_a_draft_that_could_not_take_its_cases_is_not_counted(monkeypatch: pytest.MonkeyPatch) -> None:
    share_imports(monkeypatch, old_run, new_run)
    assert draft(monkeypatch, new_run, DRAFTS["비슷한 상담 꼴이 틀림"])["셈"]["case_turns"] == 0
    assert draft(monkeypatch, new_run, DRAFTS["비슷한 상담"])["셈"]["case_turns"] == 1


def whole_run(monkeypatch: pytest.MonkeyPatch, module: ModuleType, cap: str) -> dict[str, Any]:
    """가짜 두뇌로 시험 한 번을 처음부터 끝까지 돌린다. 앞 자리가 남긴 것을 지우고 같은 자료를 다시 심는다."""
    clear()
    first = ev._turn(1, "합성 질문 같음", held_out=True, reply=ev.STAFF, context="[직원] 안녕하세요\n[손님] 합성 앞 말")
    for n, asked in ((2, "합성 질문 다름"), (3, "합성 질문 넘김")):
        ev._turn(n, asked, held_out=True, reply=f"합성 직원 답 {n}입니다")
    ev._turn(4, "합성 위험 막힘", codes=["refund_promise"])
    ev._turn(5, "합성 위험 없음", codes=["discount_promise"])
    ev._settings(cap=cap)
    client = ev.FakeClient()
    with monkeypatch.context() as patch, watched(old_run, new_run) as seen:
        patch.setattr(module, "load_approved", lambda _session, _brand: ev.KNOWLEDGE)
        answer = module.run_eval(db_session, actor_id=None, now=ev.NOW, client=client)
        happened = list(seen)
    kept = stored()
    return {"답": answer, "차례": happened, "보낸 글": client.calls, "저장": kept, "첫 번호": first}


@pytest.mark.parametrize(("cap", "status"), [("100", old_base.DONE), ("5", old_base.CAP_STOPPED), ("0", "skipped")])
def test_a_whole_run_is_the_same_in_both_places(app: Any, monkeypatch: pytest.MonkeyPatch, cap: str, status: str) -> None:
    share_imports(monkeypatch, old_run, new_run)
    # 보내는 글에 물은 때가 시:분까지 들어간다. 두 번 심는 사이에 분이 바뀌면 달라 보이므로 같은 때로 심는다.
    asked_at = ev.now_utc_naive()
    monkeypatch.setattr(ev, "now_utc_naive", lambda: asked_at)
    monkeypatch.setattr(brain_prompt, "worst_case_cost", lambda _params: Decimal("3"))
    real = brain_prompt.usage_cost
    monkeypatch.setattr(brain_prompt, "usage_cost", lambda response, model: (real(response, model=model)[0], Decimal("1")))
    old, new = (whole_run(monkeypatch, module, cap) for module in (old_run, new_run))
    assert new["첫 번호"] == old["첫 번호"], "차례 번호가 달라 견줄 수 없다"
    assert new["답"] == old["답"] and new["답"]["status"] == status
    assert new["보낸 글"] == old["보낸 글"]
    assert new["차례"] == old["차례"]
    assert new["저장"] == old["저장"]


class Queue:
    """대기열 흉내. 받은 일을 적고, 시키면 터진다."""

    def __init__(self, error: Exception | None = None) -> None:
        self.jobs: list[Any] = []
        self.error = error

    def enqueue(self, *args: Any, **kwargs: Any) -> None:
        self.jobs.append((args, kwargs))
        if self.error is not None:
            raise self.error


@pytest.mark.parametrize(("error", "attempt", "job_id", "put"), [
    (None, 0, "ai_staff_eval_31", True), (None, 2, "ai_staff_eval_31_r2", True), (ConnectionError("합성"), 0, "ai_staff_eval_31", False)])
def test_putting_a_run_in_the_queue_is_the_same(monkeypatch: pytest.MonkeyPatch, error: Any, attempt: int, job_id: str, put: bool) -> None:
    results = []
    for module in (old_base, new_base):
        queue = Queue(error)
        monkeypatch.setattr(job_queue, "get_rq_queue", lambda queue=queue: queue)
        if module is old_base:
            monkeypatch.setattr(old_base, "get_rq_queue", lambda queue=queue: queue)
        with watched(old_base, new_base) as seen:
            answer = module.enqueue_run(31, attempt)
        results.append((answer, queue.jobs, seen))
    assert results[0] == results[1]
    answer, sent, notes = results[1]
    assert answer is put and len(notes) == (0 if put else 1)
    assert sent == [(("foms.services.ai_staff.evals_run.run_eval_job", 31), {"job_id": job_id, "job_timeout": old_base.JOB_TIMEOUT})]


def test_no_queue_means_nothing_is_run(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(job_queue, "get_rq_queue", lambda: None)
    monkeypatch.setattr(old_base, "get_rq_queue", lambda: None)
    assert old_base.enqueue_run(31) is new_base.enqueue_run(31) is False


def _code_key(monkeypatch, root) -> str:
    monkeypatch.setattr(new_resume, "_AREAS", root)
    new_resume.source_hash.cache_clear()
    try:
        return new_resume.source_hash()
    finally:
        new_resume.source_hash.cache_clear()


def test_the_code_key_reads_the_new_folders() -> None:
    """옛 코드의 파일마다 옮겨 간 자리가 열쇠를 셈하는 폴더 안에 있다."""
    root = new_resume._AREAS
    counted = {path.relative_to(root).as_posix() for folder in new_resume._SCORED for path in (root / folder).rglob("*.py")}
    assert {"assistant/service/ai/call.py", "assistant/service/ai/prompt.py", "assistant/schemas/ai/instructions.py",
            "assistant/service/checks/draft.py", "ai_staff/service/evals/run.py"} <= counted
    assert not any(name.startswith("assistant/routes/") for name in counted)


@pytest.mark.parametrize("changed", ["assistant/schemas/ai/a.py", "assistant/queries/b.py", "assistant/service/c.py",
                                     "ai_staff/service/evals/d.py"])
def test_the_code_key_changes_with_the_code(monkeypatch, tmp_path, changed) -> None:
    path = tmp_path / changed
    path.parent.mkdir(parents=True)
    path.write_bytes(b"one\n")
    first = _code_key(monkeypatch, tmp_path)
    path.write_bytes(b"one\r\n")
    assert _code_key(monkeypatch, tmp_path) == first  # 줄 끝만 다른 것은 같은 코드다
    path.write_bytes(b"two\n")
    assert _code_key(monkeypatch, tmp_path) != first


@pytest.mark.parametrize("old_name, new_name", [("evals", "base"), ("evals_run", "run")])
def test_every_listed_name_is_really_there(old_name, new_name):
    """밖에 내놓는다고 적은 이름은 옛 모듈과 같고, 새 모듈에서 실제로 꺼내 쓸 수 있다."""
    old = importlib.import_module(f"foms.services.ai_staff.{old_name}")
    new = importlib.import_module(f"foms.areas.ai_staff.service.evals.{new_name}")
    assert set(new.__all__) == set(old.__all__)
    assert [name for name in new.__all__ if not hasattr(new, name)] == []
