"""지금 생산 화면에 뜨는 확정 도면의 가벼운 그림(720 · 1,920)을 미리 만들어 두는 ops CLI.

web 스위치 ``FOMS_PART_THUMB_WORKER`` 를 켜면 새로 전달하는 도면은 워커가 미리 만든다. 그 전에 전달한 도면은 저장본이 없어
처음 볼 때 원본(0.8 ~ 2.4MB)이 나가므로, 스위치를 켤 때 이 도구를 한 번 돌린다.

* 기본은 dry-run 이다. 만들 장 수만 센다. ``--apply`` 를 줘야 만든다.
* 원본과 DB 는 바꾸지 않는다. 원본 옆에 파생 그림만 저장하고, 이미 있으면 건너뛴다(여러 번 돌려도 된다).
* 워커 줄을 쓰지 않고 이 프로세스가 한 장씩 만든다. 다른 워커 일을 막지 않는다.
* 주문 번호 · 고객 · 파일 이름은 찍지 않는다. 건수만 찍는다.

    python tools/ops/fill_part_pictures.py [--days 30] [--apply]

exit code: 0 성공, 1 저장하지 못한 그림이 있음.
"""
from __future__ import annotations

import argparse
import datetime
import sys
from collections import Counter
from pathlib import Path
from typing import Any

# 저장소 루트를 import 경로에 넣는다 — `python tools/ops/...` 로 직접 부르면 tools/ops 만 들어간다.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sqlalchemy import or_  # noqa: E402

from foms.services.datetime_kst import get_today_kst  # noqa: E402
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files  # noqa: E402
from foms.services.files.part_thumb import (  # noqa: E402
    RESULT_STORE_FAILED,
    create_part_thumb,
    is_part_thumb_source,
    part_thumb_key,
)
from foms.services.files.part_view import create_part_view, part_view_key  # noqa: E402
from foms.services.production.drawing_notes_read import PRODUCTION_CATEGORY  # noqa: E402
from foms.services.production.part_board import is_part_thumb_image  # noqa: E402
from foms.services.production_home_read_model import PRODUCTION_HOME_STAGE_CODES  # noqa: E402
from models import Order, OrderAttachment  # noqa: E402

DEFAULT_DAYS = 30


def picture_keys(db: Any, days: int) -> tuple[list[str], list[str]]:
    """생산 화면에 뜨는 주문의 (확정 도면 key, 펜 기록 그림 key). 시공일이 가까운 쪽(늦은 날짜)부터.

    Args:
        db: DB 세션.
        days: 시공일이 오늘보다 이만큼 넘게 지난 주문은 뺀다(시공일이 없으면 넣는다).
    """
    since = (get_today_kst() - datetime.timedelta(days=days)).isoformat()
    day = Order.erp_construction_date
    rows = (
        db.query(Order.id, Order.structured_data)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True), Order.erp_stage_code.in_(PRODUCTION_HOME_STAGE_CODES),
                or_(day.is_(None), day == '', day >= since))
        .order_by(day.desc(), Order.id.desc())
        .all()
    )
    drawings = [f["key"] for row in rows for f in resolve_final_drawing_files(row.structured_data)
                if is_part_thumb_image(f) and is_part_thumb_source(f["key"])]
    notes = [key for (key,) in db.query(OrderAttachment.storage_key)
             .filter(OrderAttachment.order_id.in_([row.id for row in rows]),
                     OrderAttachment.category == PRODUCTION_CATEGORY, OrderAttachment.deleted_at.is_(None))
             if is_part_thumb_image({"key": key}) and is_part_thumb_source(key)]
    return list(dict.fromkeys(drawings)), list(dict.fromkeys(notes))


def fill(drawings: list[str], notes: list[str], storage: Any, *, apply: bool) -> Counter[str]:
    """없는 그림을 만든다(dry-run 이면 세기만). 펜 기록은 크게 보기 그림만 쓴다.

    Returns:
        결과별 장 수. dry-run 은 ``missing`` · ``exists``.
    """
    jobs = [(key, part_thumb_key, create_part_thumb) for key in drawings]
    jobs += [(key, part_view_key, create_part_view) for key in drawings + notes]
    done: Counter[str] = Counter()
    for key, saved_key, create in jobs:
        if apply:
            done[create(key, storage)] += 1
        else:
            done["exists" if storage.object_exists(saved_key(key)) else "missing"] += 1
    return done


def main(argv: list[str] | None = None) -> int:
    """CLI 입구."""
    parser = argparse.ArgumentParser(description="생산 화면 도면의 가벼운 그림을 미리 만든다")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    from db import db_session
    from foms.services.storage import get_storage

    try:
        drawings, notes = picture_keys(db_session, args.days)
    finally:
        db_session.remove()
    done = fill(drawings, notes, get_storage(), apply=args.apply)
    print(f"{'apply' if args.apply else 'dry-run'} drawings={len(drawings)} notes={len(notes)} " +
          " ".join(f"{name}={count}" for name, count in sorted(done.items())), flush=True)
    return 1 if done[RESULT_STORE_FAILED] else 0


if __name__ == "__main__":
    raise SystemExit(main())
