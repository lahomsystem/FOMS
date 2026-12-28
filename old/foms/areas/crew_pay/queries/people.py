"""기사님 전화번호를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import InstallationWorker


def _phone_rows(db: Any) -> list:
    return (db.query(InstallationWorker.user_id, InstallationWorker.display_name, InstallationWorker.phone)
            .filter(InstallationWorker.is_active.is_(True), InstallationWorker.phone.isnot(None))
            .order_by(InstallationWorker.id).all())
