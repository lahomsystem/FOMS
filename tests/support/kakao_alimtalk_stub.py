"""알림톡 성공 스텁 도우미 — `ata_stub` fixture 본문(복사본을 모았다)."""

from __future__ import annotations


def install_ata_stub(monkeypatch, ka, env_keys) -> list:
    """`ka._solapi_send` 를 성공 스텁으로 바꾸고 기본 HAUD env 를 심는다. 호출 인자 목록을 돌려준다."""
    calls = []

    def _fake(**kwargs):
        calls.append(kwargs)
        return 'ATA-1'

    monkeypatch.setattr(ka, '_solapi_send', _fake)
    for name in env_keys:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('SOLAPI_PF_ID_HAUD', 'PF-HAUD')
    monkeypatch.setenv('SOLAPI_TEMPLATE_SHARE_ID_HAUD', 'TPL-HAUD')
    monkeypatch.setenv('SOLAPI_SENDER_PHONE_HAUD', '15660703')
    return calls
