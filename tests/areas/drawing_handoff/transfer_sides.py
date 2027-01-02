"""도면 전달의 옛 주소와 새 주소를 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 수정 요청 시험의 ``RevisionSides`` 를 그대로 쓴다. 가로챌 모듈과 지금 시각, 저장소만 바꾼다.
"""

from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace
from typing import Any, Iterable

import pytest

import foms.api.drawing.erp_orders_drawing as old
import foms.api.drawing.wizard as old_wizard
import foms.areas.drawing_base.service.gate_followups as new_followups
import foms.areas.drawing_fix.service.hotfix_factory as new_factory
import foms.areas.drawing_fix.service.transfer as new_fix
import foms.areas.drawing_handoff.queries.transfer as new_queries
import foms.areas.drawing_handoff.routes.transfer as new_routes
import foms.areas.drawing_handoff.service.transfer as new
import foms.areas.drawing_handoff.service.transfer_after as new_after
import foms.areas.drawing_handoff.service.transfer_check as new_check
import foms.areas.drawing_handoff.service.transfer_hotfix as new_hotfix
import foms.areas.drawing_handoff.service.transfer_notice as new_notice
import foms.areas.drawing_wizard.service.pending_versions as new_versions
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.notifications.production_change as production_change
import foms.services.notifications.push_sender as push_sender
import foms.services.notifications.realtime_notifications as realtime
import foms.services.notifications.remake_notice as remake_notice
import foms.services.orders.drawing_fix_transfer as old_fix
import foms.services.orders.drawing_gate_followups as old_followups
import foms.services.orders.drawing_hotfix_factory as old_factory
import foms.services.orders.regional_auto_share as regional_share
import foms.services.orders.remake_service as remake_service
import foms.services.orders.revision as revision
import foms.services.partners.notify as partner_notify
import foms.services.production.part_steps_sync as steps_sync
from tests.areas.drawing_confirm import revision_sides
from tests.areas.drawing_confirm.revision_sides import RevisionSides, order_with, people
from tests.areas.drawing_fix.both_sides import NOW
from tests.support.drawing_fix_transfer_seed import key, manual_key

MODULES = (old, old_fix, old_factory, old_followups, new_routes, new, new_queries, new_after, new_check, new_hotfix, new_notice,
           new_fix, new_factory, new_followups, production_change, push_sender, realtime, remake_notice, partner_notify,
           regional_share, remake_service, dashboard_cache, revision, steps_sync)

#: 저장한 뒤 사람에게 바로 닿는 일의 이름.
PHONE = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids", "badge",
         "emit_production_drawing_changed", "enqueue_auto_bundle_send")
SEND_VIEW = "api_order_transfer_drawing"


class _FixedClock(datetime.datetime):
    """늘 같은 때를 주는 시계."""

    @classmethod
    def now(cls, tz: Any = None) -> datetime.datetime:
        """정해 둔 때를 준다."""
        return NOW.replace(tzinfo=tz)


class RecordingStorage:
    """한 일을 자취에 적는 가짜 저장소."""

    def __init__(self, both: "TransferSides") -> None:
        self.both = both

    def upload_file(self, file: Any, filename: str, folder: str) -> dict[str, Any]:
        """올린 이름과 내용을 적는다. ``both.upload_answer`` 를 정해 두면 그 답을 준다."""
        self.both.trace.append(["올림", folder, filename, file.read().decode()])
        return self.both.upload_answer or {"success": True, "key": f"{folder}/{filename}"}

    def read_file_bytes(self, found: str) -> bytes | None:
        """저장된 파일은 없다고 답한다."""
        self.both.trace.append(["읽음", found])
        return None

    def delete_file(self, found: str) -> bool:
        """지운 자리를 적는다."""
        self.both.trace.append(["지움", found])
        return True

    def object_exists(self, found: str) -> bool:
        """``both.stored`` 에 있는 파일인지."""
        self.both.trace.append(["있는지", found])
        return found in self.both.stored

    def get_file_type(self, filename: str) -> str:
        """이름 끝으로 갈래를 가른다."""
        return {"png": "image", "mp4": "video", "pdf": "document"}.get(filename.rsplit(".", 1)[-1], "unknown")


class TransferSides(RevisionSides):
    """도면 전달의 옛 쪽과 새 쪽을 돌려 견준다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(revision_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        self.stored: set[str] = set()
        self.upload_answer: dict[str, Any] | None = None
        self._watch()
        self._fix_clock()
        for module in (old, old_wizard, new_routes, new_versions):
            monkeypatch.setattr(module, "get_storage", lambda: RecordingStorage(self))

    def _watch(self) -> None:
        """부르는 차례를 적을 이름들. 진짜로 돌아야 줄이 생기는 것은 끝까지 부른다."""
        for module in (old, new_after):
            self._spy(module, "emit_production_drawing_changed")
            self._spy(module, "schedule_list_thumbs")
            self._spy(module, "schedule_part_thumbs")
            self._spy(module, "invalidate_after_drawing_transfer", go_on=True)
            self._spy(module, "notify_partner_drawing_ready", go_on=True)
            self._spy(module, "resolve_notification_recipient_user_ids", go_on=True)
            self.patch.setattr(module, "part_thumb_worker_enabled", lambda: True)
        self._spy(new_after, "invalidate_dashboard_families")
        self._spy(regional_share, "after_drawing_transfer", go_on=True)
        self._spy(regional_share, "enqueue_auto_bundle_send")
        for module in (old, new_queries):
            self._spy(module, "fan_out_new_notification", go_on=True)
            self._spy(module, "mark_tables_dirty", go_on=True)
        for module in (production_change, new_notice):
            self._spy(module, "apply_production_change_alert", go_on=True)
        for module in (old, new):
            self._spy(module, "sync_steps_in_drawing_write", go_on=True)

    def _fix_clock(self) -> None:
        """시계를 바로 읽는 여섯 파일을 정해 둔 때로 맞춘다."""
        for module in (old, new_hotfix):
            self.patch.setattr(module, "datetime", _FixedClock)
        clock = SimpleNamespace(datetime=_FixedClock, timezone=datetime.timezone)
        for module in (old_fix, new_fix):
            self.patch.setattr(module, "datetime", clock)
        for module in (old_wizard, new_versions):
            self.patch.setattr(module, "now_kst", lambda: NOW)

    def send(self, who: Any, order_id: int, *bodies: Any, **more: Any) -> dict[str, Any]:
        """도면을 본문마다 한 번씩 보낸다."""
        sends = [{"json": body, **more} for body in bodies] or [more]
        return self.views(getattr(old, SEND_VIEW), getattr(new_routes, SEND_VIEW), who and who.id, sends, order_id)


def sheets(order_id: int, *names: str, version: str = "v2") -> list[dict[str, Any]]:
    """마법사가 만든 그림들."""
    return [{"key": key(order_id, f"{name}-{version}"), "filename": f"{name}-{version}.png", "sheet_id": name} for name in names]


def upload(order_id: int, name: str, replace_of: str | None = None) -> dict[str, Any]:
    """직접 올린 파일 하나."""
    return {"key": manual_key(order_id, name), "filename": f"{name}.pdf", **({"replace_of": replace_of} if replace_of else {})}


def drawn_order(drawing: str | None, *drawers: Any, stage: str = "DRAWING", sheets: int = 2, requests: Iterable[Any] = (),
                extra: dict[str, Any] | None = None, **columns: Any) -> int:
    """도면 담당이 ``drawers`` 인 주문. ``drawing`` 이 비면 아직 보낸 적이 없는 주문이다."""
    more = {"assignments": {"drawing_assignee_user_ids": [d.id for d in drawers]}, **copy.deepcopy(extra or {})}
    if drawing is None:
        more |= {"drawing_current_files": [], "drawing_transfer_history": []}
    return order_with(drawing, sheets=sheets, stage=stage, requests=requests, extra=more, **columns)


@pytest.fixture
def transfer(app: Any, monkeypatch: Any) -> TransferSides:
    """도면 전달의 옛 쪽과 새 쪽을 견주는 도구."""
    return TransferSides(app, monkeypatch)


@pytest.fixture
def crew(app: Any) -> SimpleNamespace:
    """시험에 나오는 사람들."""
    return people()
