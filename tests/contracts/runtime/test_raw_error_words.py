"""화면에 컴퓨터가 쓴 오류 글이 섞이지 않게 지킨다.

``except Exception`` 처럼 무엇이든 잡는 자리에서는 오류의 글에 SQL 이나 손님 정보가 실려 있을 수 있다. 그래서 그
자리에서 오류로 할 수 있는 일은 셋뿐이다: 기록에 남기기, 종류 묻기, 글을 골라 주는 함수(CHOOSERS)에 넘기기.

``except ValueError`` 처럼 업무 규칙의 거절을 받는 자리도 마찬가지일 때가 있다. 데이터베이스를 쓰거나 글을 숫자로 바꾸는
일까지 한데 감싸면, 컴퓨터가 낸 ``ValueError`` 가 거절인 척하고 들어온다.
"""
from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
BROAD = {"Exception", "BaseException", "SQLAlchemyError", "DBAPIError", "OperationalError", "IntegrityError"}
#: 업무 규칙의 거절에도 쓰고 컴퓨터도 내는 오류.
COMMON = {"ValueError", "TypeError", "RuntimeError", "LookupError", "ArithmeticError", "AttributeError", "OSError"}
#: 감싼 일에 이것이 있으면 컴퓨터가 낸 오류가 섞일 수 있다: 데이터베이스와, 글을 숫자 · 날짜로 바꾸는 함수.
DATABASE = {"db", "session", "sess", "get_db", "db_session"}
TURNING = {"int", "float", "Decimal", "strptime", "fromisoformat", "loads"}
ASKING_THE_KIND = {"isinstance", "type", "getattr", "hasattr"}

#: 무엇이든 잡은 오류를 넘겨도 되는 함수. 아는 까닭이면 그 글을, 아니면 우리가 정한 글이나 부호를 돌려준다.
#: 여기에 이름을 더할 때는 그 함수가 모르는 오류의 글을 내보내지 않는지 먼저 본다.
CHOOSERS = {
    "own_words", "words_for_screen", "_refused_by_rule", "refused_by_rule", "_not_saved",
    "_as_failure", "_as_error_response", "as_error_response", "why_failed", "_save_error", "save_failed", "_error",
    "_failure_reason", "failure_reason", "_push_failure", "push_failure", "map_target_exception", "_refused", "_failed",
    "_classify_error", "classify_error", "is_lock_wait_timeout", "pg_error_code",
    "_is_user_key_unique_violation", "_is_missing_object_error",
}

#: 오류의 글을 일부러 그대로 쓰는 곳과 까닭.
LEFT_AS_IS = {
    "foms/services/integrations/naver_commerce/": "네이버가 보낸 까닭을 적어 두고 직원에게 그대로 보여 준다",
    "foms/areas/naver/service/": "네이버가 보낸 까닭을 적어 두고 직원에게 그대로 보여 준다",
    "foms/services/channel_inbound.py": "받은 글의 처리 기록이다",
    "foms/areas/channel_inbound/service/job.py": "받은 글의 처리 기록이다",
    "foms/services/sidefx_worker.py": "보내기 일꾼의 기록이다",
    "foms/platform/new_areas.py": "켜지 못한 구역의 기록이다",
    "foms/services/storage.py": "error 칸에만 넣는다. 화면은 message 칸을 보여 준다",
    "foms/services/files/cpu_offload.py": "다른 프로세스에서 난 오류를 그대로 다시 던진다",
    "foms/services/common/address_converter.py": "부르는 쪽은 실패의 종류만 본다",
    "foms/services/installer_pay/distance.py": "부르는 쪽은 실패의 종류만 본다",
    "foms/areas/crew_pay/service/distance.py": "부르는 쪽은 실패의 종류만 본다",
    "foms/services/schedule_recommendations.py": "부르는 쪽은 status 만 본다",
    "foms/services/shipment_as_recommendation_cache.py": "부르는 쪽은 status 만 본다",
    "foms/areas/ship_recommend/service/nearby_targets.py": "부르는 쪽은 status 만 본다",
}


def _called(call: ast.Call) -> str:
    return getattr(call.func, "attr", getattr(call.func, "id", ""))


def _records(call: ast.Call) -> bool:
    """기록에 남기는 부름인가: ``logger.error`` · ``log_handled_exception`` · ``print``."""
    name = _called(call)
    of_a_logger = isinstance(call.func, ast.Attribute) and name in {"debug", "info", "error", "exception", "critical"}
    return of_a_logger or name == "print" or re.search(r"(^|_)(log|warn)", name.lower()) is not None


def _uses(node: ast.AST, name: str | None) -> Iterator[int]:
    """오류(또는 그 스택)의 글이 다른 데로 나가는 줄."""
    if isinstance(node, ast.Call):
        if _records(node):
            return
        if _called(node) == "format_exc":
            yield node.lineno
        if _called(node) in ASKING_THE_KIND | CHOOSERS:
            # 오류를 통째로 넘길 때만 고를 수 있다. ``_refused(str(e))`` 처럼 글로 바꿔 넘기면 그 글이 그대로 나간다.
            for given in [*node.args, *(word.value for word in node.keywords)]:
                if not isinstance(given, ast.Name):
                    yield from _uses(given, name)
            return
    if isinstance(node, ast.Raise):
        if node.exc is not None and not isinstance(node.exc, ast.Name):
            yield from _uses(node.exc, name)
        return
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.attr != "args":
        return
    if isinstance(node, ast.Name) and node.id == name:
        yield node.lineno
        return
    for child in ast.iter_child_nodes(node):
        yield from _uses(child, name)


def _kinds(handler: ast.ExceptHandler) -> set[str]:
    if handler.type is None:
        return {"Exception"}
    kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return {getattr(kind, "id", getattr(kind, "attr", "")) for kind in kinds}


def _may_fail_by_itself(work: list[ast.stmt]) -> bool:
    """감싼 일이 업무 규칙과 상관없이 컴퓨터 오류를 낼 수 있는가."""
    parts = [node for step in work for node in ast.walk(step)]
    return any(getattr(node, "id", getattr(node, "attr", "")) in DATABASE for node in parts) or any(
        isinstance(node, ast.Call) and _called(node) in TURNING for node in parts)


def _leaks(source: str) -> list[int]:
    found: set[int] = set()
    for block in (node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Try)):
        watched = BROAD | COMMON if _may_fail_by_itself(block.body) else BROAD
        for handler in (handler for handler in block.handlers if _kinds(handler) & watched):
            found.update(line for step in handler.body for line in _uses(step, handler.name))
    return sorted(found)


def test_a_caught_error_is_only_recorded_or_handed_to_a_chooser() -> None:
    found = []
    for path in sorted((ROOT / "foms").rglob("*.py")):
        name = path.relative_to(ROOT).as_posix()
        if not name.startswith(tuple(LEFT_AS_IS)):
            found += [f"{name}:{line}" for line in _leaks(path.read_text(encoding="utf-8"))]
    assert not found, ("컴퓨터가 쓴 오류 글이 화면으로 나갈 수 있다. foms/services/error_logging.py 의 words_for_screen 으로 "
                       f"고르거나, 정한 글을 보여 주고 까닭은 log_handled_exception 으로 남긴다: {found}")


@pytest.mark.parametrize("step", [
    "return {'error': str(e)}", "return f'실패: {e}'", "flash('실패: %s' % e)", "return {'error': e}", "failed.append(e)",
    "return e.args[0]", "return traceback.format_exc()", "raise Refused(f'{e}') from e", "why = repr(e)", "return show(e)",
    "return _refused(str(e), 500)", "return _failed(f'{e}')", "return own_words(e, otherwise=str(e))", "return error(str(e))",
    "return catalog(str(e))",
])
def test_the_guard_bites(step: str) -> None:
    assert _leaks(f"try:\n    go()\nexcept Exception as e:\n    {step}\n") == [4]


@pytest.mark.parametrize("work", ["save(db)", "self.session.add(row)", "row = get_db().get(Order, 1)", "step = int(body['step'])",
                                  "day = datetime.date.fromisoformat(text)", "kept = json.loads(text)"])
@pytest.mark.parametrize("kinds", ["ValueError", "(TypeError, ValueError)", "RuntimeError"])
def test_the_guard_bites_when_a_refusal_can_be_a_computer_error(work: str, kinds: str) -> None:
    assert _leaks(f"try:\n    {work}\nexcept {kinds} as e:\n    return refused(str(e), 400)\n") == [4]


@pytest.mark.parametrize("source", [
    "try:\n    go()\nexcept Exception as e:\n    logger.error('%s %s', e, traceback.format_exc())\n    raise\n",
    "try:\n    go()\nexcept Exception as e:\n    return own_words(e, '저장하지 못했습니다.'), getattr(e, 'status', 500)\n",
    "try:\n    go()\nexcept Exception as e:\n    log_handled_exception('save')\n    return _refused(e, type(e).__name__)\n",
    "try:\n    go()\nexcept Exception as e:\n    raise Refused('저장하지 못했습니다.') from e\n",
    "try:\n    go()\nexcept Refused as e:\n    return str(e), e.status\n",
    "try:\n    save(db)\nexcept Refused as e:\n    return str(e), e.status\n",
    "try:\n    check(form)\nexcept ValueError as e:\n    return str(e), 400\n",
    "try:\n    save(db)\nexcept ValueError as e:\n    return words_for_screen(e, '저장하지 못했습니다.', 'save'), 400\n",
])
def test_the_guard_lets_the_right_ways_pass(source: str) -> None:
    assert _leaks(source) == []
