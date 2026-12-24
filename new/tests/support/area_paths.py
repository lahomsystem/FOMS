"""옛 코드와 새 코드를 같은 시험으로 돌릴 수 있게, 이름마다 어디 있는지 적은 표를 읽는다."""
from __future__ import annotations

import importlib
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

#: 새 코드로 시험할 구역을 쉼표로 적는 환경변수. foms/platform/area_switch.py 의 LOCAL_ENV 와 같다.
AREAS_ENV = "FOMS_NEW_AREAS"
#: 아직 옮기는 중인 구역을 시험할 때 1 로 둔다. 새 자리가 빈 이름은 옛 자리를 쓴다.
#: 다 옮긴 구역은 이 값 없이 돌려야 빠뜨린 자리가 드러난다.
PARTIAL_ENV = "FOMS_NEW_AREAS_PARTIAL"

#: (옛 자리, 새 자리). 코드의 자리는 "모듈:이름" 이나 "모듈" 이고, 화면 파일의 자리는 경로다.
CodePlace = tuple[str, str]
FilePlace = tuple[str, str] | tuple[tuple[str, ...], tuple[str, ...]]


class NewPlaceMissingError(RuntimeError):
    """새 코드로 시험하라고 했는데 표에 새 자리가 적혀 있지 않다."""


@dataclass(frozen=True)
class AreaPaths:
    """구역 하나의 표.

    Attributes:
        area: 구역 이름. 환경변수에 적는 이름과 같다.
        code: 시험이 부르는 함수 · 상수 · 모듈의 자리.
        patches: 시험이 바꿔치기하는 자리. 만든 모듈이 아니라 그 이름을 읽어 쓰는 모듈을 적는다.
        files: 템플릿 · CSS · JS 파일의 자리.
    """

    area: str
    code: Mapping[str, CodePlace]
    patches: Mapping[str, CodePlace]
    files: Mapping[str, FilePlace]

    def get(self, name: str) -> Any:
        """표에서 이름을 찾아 함수 · 상수 · 모듈이나 파일 경로를 준다.

        Raises:
            AttributeError: 표에 없는 이름이다.
            NewPlaceMissingError: 새 코드로 시험하는데 새 자리가 비어 있다.
        """
        if name in self.files:
            return self._pick(name, self.files[name])
        if name not in self.code:
            raise AttributeError(f"{self.area} 표에 {name} 이(가) 없습니다")
        module, attribute = _split(self._pick(name, self.code[name]))
        return getattr(module, attribute) if attribute else module

    def patch_target(self, name: str) -> tuple[ModuleType, str]:
        """``monkeypatch.setattr(*patch_target(이름), 새것)`` 에 넣을 (모듈, 속성 이름)을 준다."""
        return _split(self._pick(name, self.patches[name]))

    def _pick(self, name: str, place: tuple[Any, Any]) -> Any:
        old, new = place
        if self.area not in os.environ.get(AREAS_ENV, "").split(","):
            return old
        if not new and os.environ.get(PARTIAL_ENV) == "1":
            return old
        if not new:
            raise NewPlaceMissingError(
                f"{self.area} 구역을 새 코드로 시험하려는데 {name} 의 새 자리가 비어 있습니다. "
                f"tests/support/{self.area}_paths.py 표에 새 자리를 적어 주세요."
            )
        return new


def _split(place: str) -> tuple[ModuleType, str]:
    module, _, attribute = place.partition(":")
    return importlib.import_module(module), attribute
