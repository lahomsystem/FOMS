"""생산 작업 시트 화면 받기 — 옛 이름으로 부르는 시험을 위해 남겼다. 새로 쓰는 시험은 작업 시트 여는 도우미를 바로 쓴다."""

from __future__ import annotations

from tests.support.production_open_sheet import open_sheet


def get_sheet(client, oid: int, device: dict, *, edit: bool = False) -> str:
    """지금 로그인한 채로 이 기기에서 작업 시트를 열고 화면 글을 돌려준다."""
    return open_sheet(client, None, oid, device=device, edit=edit)
