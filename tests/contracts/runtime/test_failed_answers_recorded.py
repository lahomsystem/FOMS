"""새 코드가 잡은 오류를 500 으로 답할 때는 기록을 남기거나 다시 낸다. DB 오류는 503 으로 답할 때도 그렇다.

기록이 없으면 까닭을 알 수 없고, 오류가 이어져도 옛 코드로 저절로 돌아가지 못한다.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
#: 오류를 기록하는 이름. ``logger.warning`` 은 오류로 세지 않아 여기에 없다.
RECORDERS = ("log_handled_exception", "words_for_screen", "logger.error", "logger.exception")


def _silent_failures(source: str) -> list[int]:
    """잡은 오류를 아무 기록 없이 실패로 답하는 ``except`` 의 줄 번호."""
    tree = ast.parse(source)
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    return [node.lineno for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler) and _is_silent(node, functions)]


def _is_silent(handler: ast.ExceptHandler, functions: dict[str, ast.FunctionDef]) -> bool:
    """답을 같은 파일의 다른 함수가 만들면 그 함수까지 함께 본다."""
    caught = ast.unparse(handler.type) if handler.type else ""
    failures = {500, 503} if "SQLAlchemyError" in caught else {500}
    called = {node.func.id for node in ast.walk(handler) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    parts = [handler, *(functions[name] for name in called & functions.keys())]
    return any(_answers(part, failures) for part in parts) and not any(_is_recorded(part) for part in parts)


def _answers(part: ast.AST, failures: set[int]) -> bool:
    return any(isinstance(value, ast.Constant) and value.value in failures
               for node in ast.walk(part) if isinstance(node, ast.Return) for value in ast.walk(node))


def _is_recorded(part: ast.AST) -> bool:
    return any(isinstance(node, ast.Raise) or (isinstance(node, ast.Call) and ast.unparse(node.func).endswith(RECORDERS))
               for node in ast.walk(part))


def test_every_failed_answer_is_recorded():
    silent = [f"{path.relative_to(ROOT).as_posix()}:{line}" for path in sorted((ROOT / "foms/areas").rglob("*.py"))
              for line in _silent_failures(path.read_text(encoding="utf-8"))]
    assert not silent, "500 으로 답하기 전에 log_handled_exception 으로 기록을 남긴다:\n" + "\n".join(silent)


def test_check_sees_a_silent_failure():
    """지키는 시험이 정말 잡는지 본다. 경고만 남긴 것도 기록이 없는 것으로 친다."""
    code = "try:\n    save()\nexcept ValueError:\n    {}\n    return fail(500, 'x')\n"
    assert _silent_failures(code.format("db.rollback()")) == [3]
    assert _silent_failures(code.format("logger.warning('x')")) == [3]
    assert _silent_failures(code.format("log_handled_exception('x')")) == []
    assert _silent_failures(code.format("raise")) == []


def test_check_follows_the_helper_that_answers():
    code = "def refused():\n    {}\n    return fail('x', 500)\ndef save():\n    try:\n        write()\n    except ValueError:\n        return refused()\n"
    assert _silent_failures(code.format("pass")) == [7]
    assert _silent_failures(code.format("log_handled_exception('x')")) == []


def test_db_error_answered_as_unavailable_is_recorded_too():
    code = "try:\n    read()\nexcept {}:\n    logger.warning('x')\n    return 503, {{}}\n"
    assert _silent_failures(code.format("(SQLAlchemyError, OSError)")) == [3]
    assert _silent_failures(code.format("ChannelReadError")) == []
