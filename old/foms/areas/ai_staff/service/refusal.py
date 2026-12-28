"""설정 고치기를 거절할 때 쓰는 오류의 바탕."""

from __future__ import annotations

from typing import ClassVar, Mapping


class Refusal(Exception):
    """거절 — ``code`` 는 :attr:`messages` 열쇠, ``fields`` 는 틀린 칸 이름."""

    #: 실패 코드 → 화면 말.
    messages: ClassVar[Mapping[str, str]] = {}

    def __init__(self, code: str, fields: tuple[str, ...] = ()) -> None:
        super().__init__(code)
        self.code, self.fields = code, tuple(fields)

    @property
    def message(self) -> str:
        """화면 말."""
        return self.messages[self.code]
