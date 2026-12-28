"""회사 관리 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import ROOT, AreaPaths

_VIEWS = "foms.web.auth.routes"
_SERVICE = "foms.areas.company_admin.service"

_CODE = {
    # 사용자 관리
    "_AUDITED_USER_FIELDS": (f"{_VIEWS}:_AUDITED_USER_FIELDS", f"{_SERVICE}.user_audit:AUDITED_FIELDS"),
    "_held_marks_note": (f"{_VIEWS}:_held_marks_note", f"{_SERVICE}.user_save:held_marks_note"),
    "_user_audit_snapshot": (f"{_VIEWS}:_user_audit_snapshot", f"{_SERVICE}.user_audit:snapshot"),
    # 계정을 끄거나 지울 때 걸린 자료 정리. 시험이 모듈 안의 표를 바꿔치기하므로 모듈째로 준다.
    "UserDeletionBlockedError": ("foms.services.user_deletion:UserDeletionBlockedError", f"{_SERVICE}.user_removal:UserDeletionBlockedError"),
    "detach_user_references_for_delete": ("foms.services.user_deletion:detach_user_references_for_delete", f"{_SERVICE}.user_removal:detach_user_references_for_delete"),
    "user_deletion": ("foms.services.user_deletion", f"{_SERVICE}.user_removal"),
}

_PATCHES = {
    "validate_notif_off": (f"{_VIEWS}:validate_notif_off", f"{_SERVICE}.user_form:validate_off"),
}

_FILES = {
    "USER_ADD_TEMPLATES": (
        ("templates/auth/add_user.html",),
        ("templates/company_admin/user_work_fields.html", "templates/company_admin/user_add.html"),
    ),
    "USER_EDIT_TEMPLATES": (
        ("templates/auth/edit_user.html",),
        ("templates/company_admin/user_work_fields.html", "templates/company_admin/user_edit.html"),
    ),
    "USER_LIST_TEMPLATES": (("templates/auth/user_list.html",), ("templates/company_admin/users.html",)),
}

_TABLE = AreaPaths("company_admin", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def template_source(name: str) -> str:
    """화면 하나를 이루는 템플릿의 내용을 이어 붙여 준다. 예: ``template_source("USER_EDIT_TEMPLATES")``."""
    return "\n".join((ROOT / path).read_text(encoding="utf-8") for path in _TABLE.get(name))
