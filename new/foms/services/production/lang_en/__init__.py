"""생산 화면 영어 표 — 화면 묶음마다 파일 하나(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §3 · §4-1).

이 폴더의 파일(``_`` 로 시작하지 않는 모듈)을 이름 차례로 모두 읽어 두 표로 합친다 — 새 화면을 옮길 때 **파일 하나만 더하면** 되고
이 파일은 고치지 않는다(여러 일꾼이 화면별로 같이 줄을 보태도 서로 부딪히지 않게).

파일마다 두 dict 를 둔다(없으면 빈 것으로 본다):

* ``WORDS`` — 화면 틀(``T('…')``)과 파이썬(``t('…', lang)``)이 쓰는 글.
* ``SCRIPT`` — 화면 스크립트(``T('…')``)가 쓰는 글. 영어 계정일 때만 ``data-foms-prod-words`` JSON 하나로 화면에 실린다 — 스크립트가 쓰는
  글만 둔다(표 전체를 싣지 않는다).

값은 글 하나, 또는 수에 따라 갈리는 영어 ``('{n} drawing', '{n} drawings')``(자리 ``n`` 이 1 이면 앞). 열쇠는 한글 글 자체이고
자리 이름(``{n}`` · ``{md}`` …)은 한글 · 영어가 같아야 한다. 같은 한글 열쇠를 두 파일에 다른 영어로 적지 않는다 — 시험
(``tests/domains/test_production_lang_words.py``)이 빠진 글 · 자리 이름 · 겹친 열쇠 · 낱말 한결같음(설계서 §3 표)을 본다.

파일 나눔(새 화면은 새 파일로):

* ``common.py`` — 여러 화면이 같이 쓰는 낱말: 설계서 §3 뼈대 낱말(``CORE``) · 공정 이름 · 상태 글 · 요일 · 날 말 · 위 줄(탭 · 방금 받음 ·
  소리 · 다시 받기 · 글자 · [한 | EN]) · 단계 큰 글.
* ``date.py`` — 태블릿 날짜 탭: 왼쪽 날짜 칸 · 장 머리 · 묶음 머리 · 줄 · 칸 · 늦음 줄 · 빈 화면 글.
* 다음 화면(예): ``board.py``(도면 판) · ``crew.py``(작업 중) · ``steps.py``(남은 공정) · ``changes.py``(바뀐 것) · ``search.py``(찾기) ·
  ``defects.py``(불량) · ``dialogs.py``(확인 창 · 불량 알리기 · 도면 수정 요청 · 펜 도구) · ``sheet.py``(작업 시트) · ``pc.py``(PC).
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import Any, Union

Entry = Union[str, tuple[str, str]]

#: 모든 파일의 ``WORDS`` 를 합친 것(이름 차례 — 겹친 열쇠는 앞 파일 값이 남고 시험이 빨강).
WORDS: dict[str, Entry] = {}
#: 모든 파일의 ``SCRIPT`` 를 합친 것.
SCRIPT: dict[str, Entry] = {}
#: 파일 이름 → 그 파일 모듈(시험이 겹친 열쇠를 찾을 때 쓴다).
PARTS: dict[str, Any] = {}

for _info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
    if _info.name.startswith("_"):
        continue
    _module = importlib.import_module(f"{__name__}.{_info.name}")
    PARTS[_info.name] = _module
    for _key, _value in getattr(_module, "WORDS", {}).items():
        WORDS.setdefault(_key, _value)
    for _key, _value in getattr(_module, "SCRIPT", {}).items():
        SCRIPT.setdefault(_key, _value)

__all__ = ["Entry", "PARTS", "SCRIPT", "WORDS"]
