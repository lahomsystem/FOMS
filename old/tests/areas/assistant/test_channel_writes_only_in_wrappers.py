"""새 상담 AI 자리도 채널톡에 쓰는 길은 감싸개 둘(내부 메모 · 손님 공개 글)뿐이다."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.domains.test_cs_memo import _WRITE_NAMES

_AREA = Path(__file__).resolve().parents[3] / "foms" / "areas" / "assistant"
#: 쓰기 감싸개 → (그 안에서 부르는 단 하나의 쓰기 이름, 채널 상수, 봇 이름 상수).
_WRAPPERS = {
    "service/memo.py": ("send_private_memo", "MEMO_CHANNEL_ID", "MEMO_BOT_NAME"),
    "service/send/reply.py": ("send_public_bot_message", "SEND_CHANNEL_ID", "SEND_BOT_NAME"),
}


def _called(node: ast.Call) -> str | None:
    return getattr(node.func, "attr", getattr(node.func, "id", None))


def _write_calls(area: Path, module: str) -> list[ast.Call]:
    tree = ast.parse((area / module).read_text(encoding="utf-8"))
    return [node for node in ast.walk(tree) if isinstance(node, ast.Call) and _called(node) in _WRITE_NAMES]


def _strays(area: Path) -> list[str]:
    """감싸개 밖에서 쓰기 이름을 적거나, 어디서든 HTTP 쓰기를 직접 부르는 곳."""
    found = []
    for path in sorted(area.rglob("*.py")):
        module, text = path.relative_to(area).as_posix(), path.read_text(encoding="utf-8")
        if module not in _WRAPPERS:
            found += [f"{module}:{name}" for name in _WRITE_NAMES if name in text]
        found += [f"{module}:{node.lineno}" for node in ast.walk(ast.parse(text))
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and node.func.attr in ("post", "put", "patch", "delete", "request")]
    return found


def test_only_the_wrappers_write_to_channel_talk():
    assert len(list(_AREA.rglob("*.py"))) > 10
    assert _strays(_AREA) == []
    for module, (name, channel, bot) in _WRAPPERS.items():
        calls = _write_calls(_AREA, module)
        assert [_called(call) for call in calls] == [name], f"{module} 안 채널톡 쓰기는 {name} 한 곳이어야 한다"
        sent = {keyword.arg: keyword.value for keyword in calls[0].keywords}
        assert getattr(sent["channel_id"], "id", None) == channel
        assert getattr(sent["bot_name"], "id", None) == bot


def test_the_memo_stays_private_and_the_reply_carries_a_request_id():
    memo = {kw.arg: kw.value for kw in _write_calls(_AREA, "service/memo.py")[0].keywords}
    assert isinstance(memo["private"], ast.Constant) and memo["private"].value is True
    reply = {kw.arg: kw.value for kw in _write_calls(_AREA, "service/send/reply.py")[0].keywords}
    assert "private" not in reply and "options" not in reply
    assert isinstance(reply["request_id"], ast.Call) and _called(reply["request_id"]) == "request_id_for"


@pytest.mark.parametrize("rogue", ["channel_send.send_public_bot_message('a', 'b')", "requests.post('a')"])
def test_a_mutated_extra_writer_is_caught(tmp_path, rogue):
    (tmp_path / "rogue.py").write_text(rogue + "\n", encoding="utf-8")
    assert _strays(tmp_path)
