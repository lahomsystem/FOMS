"""AI 직원 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표.

모듈은 짧은 이름으로 통째로 받고(`loop.run_pass`), 함수와 상수는 제 이름으로 받는다. 옮긴 뒤에도 모듈 안의 이름은
옛것 그대로라 바꿔치기도 받은 모듈에 바로 한다(`monkeypatch.setattr(loop, "이름", 새것)`).
"""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.ai_staff"
_SERVICE = "foms.areas.ai_staff.service"
_SCHEMAS = "foms.areas.ai_staff.schemas"
_ROUTES = "foms.areas.ai_staff.routes"

#: 짧은 이름 → (옛 모듈, 새 모듈).
_MODULES = {
    "ai_staff_api": ("foms.api.ai_staff", f"{_ROUTES}.api"),
    "evals_band": (f"{_OLD}.evals_band", f"{_SCHEMAS}.evals.band"),
    "evals_calibrate": (f"{_OLD}.evals_calibrate", f"{_SCHEMAS}.evals.calibrate"),
    "ask_eval": (f"{_OLD}.ask_eval", f"{_SERVICE}.ask_eval"),
    "evals_added": (f"{_OLD}.evals_added", f"{_SERVICE}.evals.added"),
    "evals": (f"{_OLD}.evals", f"{_SERVICE}.evals.base"),
    "evals_context": (f"{_OLD}.evals_context", f"{_SERVICE}.evals.context"),
    "evals_cq": (f"{_OLD}.evals_cq", f"{_SERVICE}.evals.cq"),
    "evals_grow": (f"{_OLD}.evals_grow", f"{_SERVICE}.evals.grow"),
    "evals_handoff": (f"{_OLD}.evals_handoff", f"{_SERVICE}.evals.handoff"),
    "evals_marks": (f"{_OLD}.evals_marks", f"{_SERVICE}.evals.marks"),
    "evals_meaning": (f"{_OLD}.evals_meaning", f"{_SERVICE}.evals.meaning"),
    "evals_quote": (f"{_OLD}.evals_quote", f"{_SERVICE}.evals.quote"),
    "evals_repeat": (f"{_OLD}.evals_repeat", f"{_SERVICE}.evals.repeat"),
    "evals_restart": (f"{_OLD}.evals_restart", f"{_SERVICE}.evals.restart"),
    "evals_resume": (f"{_OLD}.evals_resume", f"{_SERVICE}.evals.resume"),
    "evals_run": (f"{_OLD}.evals_run", f"{_SERVICE}.evals.run"),
    "evals_settings": (f"{_OLD}.evals_settings", f"{_SERVICE}.evals.settings"),
    "evals_view": (f"{_OLD}.evals_view", f"{_SERVICE}.evals.view"),
    "evals_weekly": (f"{_OLD}.evals_weekly", f"{_SERVICE}.evals.weekly"),
    "instructions": (f"{_OLD}.instructions", f"{_SERVICE}.instructions"),
    "levels": (f"{_OLD}.levels", f"{_SERVICE}.levels"),
    "registry": (f"{_OLD}.registry", f"{_SERVICE}.registry"),
    "sweeps": (f"{_OLD}.sweeps", f"{_SERVICE}.sweeps"),
    "views": (f"{_OLD}.views", f"{_SERVICE}.views"),
}

#: 모듈의 짧은 이름 → 시험이 그 모듈에서 바로 가져오는 이름.
_NAMES = {
    "evals_calibrate": (
        "MIN_EACH", "MIN_GRADED", "binomial_cdf", "bootstrap_range", "calibrate", "quantile", "rogan_gladen",
        "wilson_range",
    ),
    "evals_cq": ("TAGS_KEY", "cq_exam", "read_tags", "verdict"),
    "evals_repeat": ("AUDIT_SET_EXCLUDED", "AUDIT_SET_FIXED", "Tally"),
    "evals_settings": ("ADDED_CAP", "EvalError"),
    "levels": ("AUDIT_LEVELS_SAVED", "LevelError", "levels_view", "save_levels"),
    "registry": ("AGENTS", "SETTINGS_KEY", "TOOLS", "level_of"),
    "views": ("staff_detail", "staff_list", "staff_viewer"),
}


def _place(module: str, name: str) -> tuple[str, str]:
    """그 모듈에 있는 이름의 (옛 자리, 새 자리)."""
    old, new = _MODULES[module]
    return f"{old}:{name}", f"{new}:{name}"


_CODE = {
    **_MODULES,
    **{name: _place(module, name) for module, names in _NAMES.items() for name in names},
}
_TABLE = AreaPaths("ai_staff", _CODE, patches={}, files={})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
