"""시공 작업자 명부."""

from __future__ import annotations

import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from foms.areas.ship_assign.queries import crew
from foms.services.datetime_kst import now_utc_naive
from models import InstallationWorker

EXTERNAL_ID_MAX = 64
DISPLAY_NAME_MAX = 120
PHONE_MAX = 40


class CrewError(RuntimeError):
    """명부 일을 못 한 까닭의 바탕. ``status_code`` 가 답의 상태 번호가 된다."""

    status_code = 409
    error_code = "CREW_ERROR"


class CrewValidationError(CrewError):
    """받은 값이 틀렸다(빈 칸 · 너무 긴 글). 422 다."""

    status_code = 422
    error_code = "CREW_VALIDATION"


class WorkerNotFoundError(CrewError):
    """명부에 없는 작업자다. 404 다."""

    status_code = 404
    error_code = "WORKER_NOT_FOUND"

    def __init__(self, worker_id: int):
        super().__init__(f"installation worker {worker_id} not found.")
        self.worker_id = worker_id


class DuplicateExternalWorkerIdError(CrewError):
    """같은 외부 번호를 쓰는 작업자가 이미 있다. 409 다."""

    status_code = 409
    error_code = "DUPLICATE_EXTERNAL_WORKER_ID"

    def __init__(self, external_worker_id: str):
        super().__init__(
            f"active installation worker with external id {external_worker_id!r} "
            "already exists."
        )
        self.external_worker_id = external_worker_id


class LinkedUserInvalidError(CrewValidationError):
    """이어 줄 계정이 없거나 꺼져 있다. 422 다."""

    error_code = "LINKED_USER_INVALID"

    def __init__(self, user_id: int):
        super().__init__(f"linked user {user_id} does not exist or is inactive.")
        self.user_id = user_id


class WorkerInUseError(CrewError):
    """아직 주문에 붙어 있는 작업자를 쉬게 하려 한다. 409 다."""

    status_code = 409
    error_code = "WORKER_IN_USE"

    def __init__(self, worker_id: int, active_count: int):
        super().__init__(
            f"installation worker {worker_id} has {active_count} active assignment(s); "
            "release them before deactivating."
        )
        self.worker_id = worker_id
        self.active_count = active_count


def _clean_required(value: Optional[str], *, field: str, max_len: int) -> str:
    """꼭 있어야 하는 글을 다듬는다. 비었거나 너무 길면 오류다."""
    trimmed = (value or "").strip()
    if not trimmed:
        raise CrewValidationError(f"{field} is required.")
    if len(trimmed) > max_len:
        raise CrewValidationError(f"{field} exceeds {max_len} chars.")
    return trimmed


def _clean_optional(value: Optional[str], *, field: str, max_len: int) -> Optional[str]:
    """없어도 되는 글을 다듬는다. 비었으면 None 이고, 너무 길면 오류다."""
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if len(trimmed) > max_len:
        raise CrewValidationError(f"{field} exceeds {max_len} chars.")
    return trimmed


def _validate_linked_user(session: Session, user_id: Optional[int]) -> Optional[int]:
    """이어 줄 계정이 있고 켜져 있는지 본다. None 이면 그대로 None 을 준다."""
    if user_id is None:
        return None
    user = crew.find_user(session, user_id)
    if user is None or not user.is_active:
        raise LinkedUserInvalidError(user_id)
    return user_id


def _get_worker(session: Session, worker_id: int) -> InstallationWorker:
    """작업자 한 사람을 읽는다. 없으면 404 다."""
    worker = crew.find_worker(session, worker_id)
    if worker is None:
        raise WorkerNotFoundError(worker_id)
    return worker


def create_worker(
    session: Session, *, external_worker_id: str, display_name: str,
    phone: Optional[str] = None, user_id: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> InstallationWorker:
    """작업자를 명부에 올린다.

    Args:
        external_worker_id: 외부 번호. 쉬지 않는 사람끼리는 겹칠 수 없다.
        display_name: 화면에 보일 이름.
        phone: 전화번호. 없어도 된다.
        user_id: 이 사람의 계정. 없어도 된다.
        now: 적을 때. 시험에서만 넘긴다.
    """
    ts = now or now_utc_naive()
    ext = _clean_required(external_worker_id, field="external_worker_id", max_len=EXTERNAL_ID_MAX)
    name = _clean_required(display_name, field="display_name", max_len=DISPLAY_NAME_MAX)
    phone_clean = _clean_optional(phone, field="phone", max_len=PHONE_MAX)
    linked = _validate_linked_user(session, user_id)
    if crew.active_external_id_exists(session, ext):
        raise DuplicateExternalWorkerIdError(ext)
    worker = InstallationWorker(
        external_worker_id=ext, display_name=name, phone=phone_clean, user_id=linked,
        is_active=True, created_at=ts, updated_at=ts,
    )
    session.add(worker)
    session.flush()
    return worker


# '안 보냄'과 '비우라고 None 을 보냄'을 가르는 표시.
_UNSET = object()


def update_worker(
    session: Session, worker_id: int, *, display_name: Optional[str] = None,
    phone=_UNSET, user_id=_UNSET, now: Optional[datetime.datetime] = None,
) -> InstallationWorker:
    """작업자의 이름 · 전화번호 · 계정을 고친다.

    ``phone`` 과 ``user_id`` 는 안 보내면 그대로 두고 None 을 보내면 비운다. 이름은 None 이면 그대로
    둔다. 외부 번호는 여기서 못 바꾼다. 바꾸려면 쉬게 한 뒤 새로 올린다.
    """
    ts = now or now_utc_naive()
    worker = _get_worker(session, worker_id)
    if display_name is not None:
        worker.display_name = _clean_required(
            display_name, field="display_name", max_len=DISPLAY_NAME_MAX)
    if phone is not _UNSET:
        worker.phone = _clean_optional(phone, field="phone", max_len=PHONE_MAX)
    if user_id is not _UNSET:
        worker.user_id = _validate_linked_user(session, user_id)
    worker.updated_at = ts
    session.flush()
    return worker


def deactivate_worker(
    session: Session, worker_id: int, *, now: Optional[datetime.datetime] = None,
) -> InstallationWorker:
    """작업자를 쉬게 한다. 아직 주문에 붙어 있으면 409, 없는 사람이면 404 다."""
    ts = now or now_utc_naive()
    worker = _get_worker(session, worker_id)
    if not worker.is_active:
        return worker  # 이미 쉬고 있으면 그대로 둔다.
    active_count = crew.count_active_assignments(session, worker_id)
    if active_count:
        raise WorkerInUseError(worker_id, active_count)
    worker.is_active = False
    worker.deactivated_at = ts
    worker.updated_at = ts
    session.flush()
    return worker


def _project(worker: InstallationWorker) -> dict:
    """작업자를 화면에 보일 사전으로 바꾼다. 안에서만 쓰는 칸은 뺀다."""
    return {
        "id": worker.id,
        "external_worker_id": worker.external_worker_id,
        "display_name": worker.display_name,
        "phone": worker.phone,
        "user_id": worker.user_id,
    }


def list_active_workers(session: Session) -> List[dict]:
    """고르기 창에 보일 작업자. 쉬는 사람은 빼고 이름 차례로 준다."""
    return [_project(w) for w in crew.active_workers_by_name(session)]


def get_worker(session: Session, worker_id: int) -> dict:
    """작업자 한 사람을 화면에 보일 사전으로 준다. 없으면 404 다."""
    return _project(_get_worker(session, worker_id))


__all__ = [
    "EXTERNAL_ID_MAX", "DISPLAY_NAME_MAX", "PHONE_MAX",
    "CrewError", "CrewValidationError", "WorkerNotFoundError",
    "DuplicateExternalWorkerIdError", "LinkedUserInvalidError", "WorkerInUseError",
    "create_worker", "update_worker", "deactivate_worker",
    "list_active_workers", "get_worker",
]
