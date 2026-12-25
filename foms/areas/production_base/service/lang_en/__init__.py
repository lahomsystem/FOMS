"""__init__.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Union

Entry = Union[str, tuple[str, str]]

#: 모든 파일의 ``WORDS`` 를 합친 것(이름 차례 — 겹친 열쇠는 앞 파일 값이 남고 시험이 빨강).
WORDS: dict[str, Entry] = {}

#: 모든 파일의 ``SCRIPT`` 를 합친 것.
SCRIPT: dict[str, Entry] = {}

#: 파일 이름 → 그 파일 모듈(시험이 겹친 열쇠를 찾을 때 쓴다).
PARTS: dict[str, Any] = {}
