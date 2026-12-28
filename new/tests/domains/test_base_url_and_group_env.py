"""서버 주소 · 채널톡 방 번호는 환경변수에서만 읽는다 — 코드에 기본값을 두지 않는다."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.support.channel_push_paths import policy as channel_policy
from foms.platform.base_url import get_base_url

_KINDS = {
    "measurement": "CHANNEL_GROUP_MEASUREMENT",
    "drawing": "CHANNEL_GROUP_DRAWING",
    "estimate": "CHANNEL_GROUP_ESTIMATE",
    "as": "CHANNEL_GROUP_AS",
    "measure_room": "CHANNEL_GROUP_MEASURE_ROOM",
    "drawing_room": "CHANNEL_GROUP_DRAWING_ROOM",
}


@pytest.mark.parametrize("kind,env_name", sorted(_KINDS.items()))
def test_group_env_missing_or_blank_raises(monkeypatch, kind, env_name) -> None:
    monkeypatch.delenv(env_name, raising=False)
    with pytest.raises(channel_policy.ChannelGroupUnconfiguredError) as caught:
        channel_policy.get_routing_group_id("manual", {"push_kind": kind})
    assert caught.value.env_name == env_name

    monkeypatch.setenv(env_name, "   ")
    with pytest.raises(channel_policy.ChannelGroupUnconfiguredError):
        channel_policy.get_routing_group_id("manual", {"push_kind": kind})


@pytest.mark.parametrize("kind,env_name", sorted(_KINDS.items()))
def test_group_env_present_returns_value(monkeypatch, kind, env_name) -> None:
    monkeypatch.setenv(env_name, " room-1 ")
    assert channel_policy.get_routing_group_id("manual", {"push_kind": kind}) == "room-1"


def test_unconfigured_and_retired_share_blocked_parent() -> None:
    assert issubclass(channel_policy.ChannelGroupUnconfiguredError, channel_policy.ChannelGroupBlockedError)
    assert issubclass(channel_policy.ChannelGroupRetiredError, channel_policy.ChannelGroupBlockedError)


def test_urgent_room_blank_means_off(monkeypatch) -> None:
    monkeypatch.delenv("CHANNEL_GROUP_URGENT_MEASURE", raising=False)
    assert channel_policy.get_routing_group_id("manual", {"push_kind": "urgent_measure"}) == ""
    monkeypatch.setenv("CHANNEL_GROUP_URGENT_MEASURE", "urgent-1")
    assert channel_policy.get_routing_group_id("manual", {"push_kind": "urgent_measure"}) == "urgent-1"


def test_base_url_helper(monkeypatch) -> None:
    monkeypatch.delenv("FOMS_BASE_URL", raising=False)
    assert get_base_url() is None
    monkeypatch.setenv("FOMS_BASE_URL", "  ")
    assert get_base_url() is None
    monkeypatch.setenv("FOMS_BASE_URL", "https://example.test/")
    assert get_base_url() == "https://example.test"


def test_order_link_omitted_without_base_url(monkeypatch) -> None:
    monkeypatch.delenv("FOMS_BASE_URL", raising=False)
    data = {"order_id": 7, "text": "고객명 홍길동"}
    assert "http" not in channel_policy.build_message_template("manual", data)
    assert all("link" not in b["value"] for b in channel_policy.build_message_blocks("manual", data))
    monkeypatch.setenv("FOMS_BASE_URL", "https://example.test")
    assert "https://example.test/erp/orders/7/mobile" in channel_policy.build_message_template("manual", data)


def test_share_consult_sends_no_link_message_without_base_url(monkeypatch) -> None:
    from foms.services import share_consult

    monkeypatch.delenv("FOMS_BASE_URL", raising=False)
    with pytest.raises(share_consult.BaseUrlMissingError):
        share_consult._public_url("tok")
    assert "http" not in share_consult._order_url(5)
    monkeypatch.setenv("FOMS_BASE_URL", "https://example.test")
    assert share_consult._public_url("tok") == "https://example.test/s/tok"


# 닫은 방 번호(차단 목록)는 숫자 그대로 두는 게 맞다 — 나머지 방 번호 · 서버 주소는 코드에 남으면 안 된다.
_ALLOWED_NUMBERS = {"554075"}


def test_no_hardcoded_room_numbers_or_server_urls_in_foms() -> None:
    root = Path(__file__).resolve().parents[2] / "foms"
    bad: list[str] = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if re.search(r"https?://[\w.-]*(railway\.app|lahom)", line):
                if "*.up.railway.app" in line:  # 보안 헤더 주석
                    continue
                bad.append(f"{path.name}:{lineno} 서버 주소: {line.strip()[:80]}")
            if "CHANNEL_GROUP" in line or "_group" in line.lower() or "room" in line.lower():
                for num in re.findall(r"(?<!\d)2[0-9]{5}(?!\d)", line):
                    if num not in _ALLOWED_NUMBERS:
                        bad.append(f"{path.name}:{lineno} 방 번호 {num}: {line.strip()[:80]}")
    assert not bad, "\n".join(bad)
