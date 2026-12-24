"""이미 공장에 뜬 빈 도면 카드를 확정 도면에서 빼는 정리 도구(설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md (A) 3).

그림 없이 자리표 · 제목 칸만 있는 시트(판정 :mod:`foms.services.orders.drawing_blank_sheet`)가 보내진 도면을
``drawing_current_files`` 에서 ``drawing_excluded_files`` 로 옮긴다(이유 ``blank_sheet`` — 화면에는 "그림 없는 장").
판정 · 옮기기 · 되돌리기는 :mod:`foms.services.orders.drawing_blank_cleanup` 에 있다.

* 기본은 미리 보기 — CSV(주문 번호 · 상태 · 시트 번호 · 시트 이름 · 파일 key · 판정)를 쓰고 건수만 찍는다.
  손님 이름 · 전화 · 주소와 DB 주소는 쓰지 않는다.
* 건너뜀: 빼면 남는 도면이 0장인 주문 · 끝난 주문(완료 · AS완료 · 삭제) · 시트 번호 없는 파일(손으로 올린 파일) · 시트를 못 찾은 파일.
* ``--apply`` — 주문마다 한 거래로 옮기고, 묶음 번호와 옛 목록을 되돌리기 파일(JSON)로 남긴다.
  카드 그림은 보낸 순간의 그림이라 그 뒤 시트를 비웠으면 판정이 틀린다 — 적용 전에 CSV 의 그림을 눈으로 맞춰 본다.
* ``--revert <되돌리기 파일>`` — 그 묶음에서 뺀 파일을 원래 자리(차례 그대로)로 돌린다. 그 사이 도면 목록이 바뀐 주문은 건너뛴다.
  '작업 멈춤'으로 닫힌 작업 기록은 되살리지 않는다.
* 앱을 띄우지 않고 DB 세션만 연다(``close_cs_stage_orders.py`` 와 같은 방식) — 알림 · 외부 발송이 깨어나지 않는다.
  DB 주소는 환경변수로만 받는다(``DATABASE_URL`` · ``PG*`` — :func:`prepare_database_url_env`).

사용:
    python tools/ops/exclude_blank_drawing_sheets.py [--order-ids 1,2] [--csv 경로]
    python tools/ops/exclude_blank_drawing_sheets.py --apply --actor-user-id <처리자 user id> [--order-ids 1,2]
    python tools/ops/exclude_blank_drawing_sheets.py --revert <되돌리기 파일> --actor-user-id <처리자 user id>
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from foms.services.db_url_resolver import prepare_database_url_env, sqlalchemy_url  # noqa: E402
from foms.services.orders import drawing_blank_cleanup as cleanup  # noqa: E402
from models import User  # noqa: E402

SUMMARY_LABELS = (
    ("orders_with_blank", "빈 장이 있는 주문"),
    ("orders_to_apply", "뺄 주문"),
    ("files_to_exclude", "뺄 도면"),
    ("skip_finished_orders", "끝난 주문이라 건너뜀"),
    ("skip_zero_left_orders", "빼면 0장이라 건너뜀"),
    ("skip_keyless_orders", "key 없는 도면 줄이 있어 건너뜀"),
    ("skip_no_sheet_id_files", "시트 번호 없는 파일(건너뜀)"),
    ("skip_sheet_missing_files", "시트를 못 찾은 파일(건너뜀)"),
)


def _stamp() -> str:
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def parse_order_ids(raw: Optional[str]) -> Optional[list[int]]:
    """``"1,2"`` → ``[1, 2]``. 비면 ``None``(전체)."""
    if not raw:
        return None
    return [int(x) for x in raw.split(",") if x.strip()]


def write_csv(path: str, scans: list[cleanup.OrderScan]) -> int:
    """판정 줄을 CSV 로 쓴다(엑셀이 한글을 읽도록 BOM 붙인 UTF-8). 쓴 줄 수."""
    rows = [r for s in scans for r in s.rows]
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=cleanup.CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def print_summary(summary: dict[str, int]) -> None:
    for key, label in SUMMARY_LABELS:
        print(f"  {label}: {summary[key]}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="공장에 뜬 빈 도면 카드를 확정 도면에서 뺀다(기본은 미리 보기)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="실제로 뺀다(되돌리기 파일을 남긴다)")
    mode.add_argument("--revert", metavar="FILE", help="--apply 가 남긴 되돌리기 파일로 되돌린다")
    parser.add_argument("--order-ids", help="이 주문만 본다(쉼표로 구분, 예 1,2)")
    parser.add_argument("--actor-user-id", type=int, default=None, help="처리자 user id(--apply · --revert 때 필수)")
    parser.add_argument("--csv", help="미리 보기 CSV 경로(기본 blank_sheets_preview-<시각>.csv)")
    parser.add_argument("--revert-file", help="--apply 되돌리기 파일 경로(기본 blank_sheets_revert-<묶음>.json)")
    return parser


def _run(session: Session, args: argparse.Namespace) -> int:
    ids = parse_order_ids(args.order_ids)
    actor = None
    if args.apply or args.revert:
        actor = session.get(User, args.actor_user_id)
        if actor is None:
            print(f"처리자 user id {args.actor_user_id} 를 찾지 못했습니다.", file=sys.stderr)
            return 2

    if args.revert:
        with open(args.revert, encoding="utf-8") as fh:
            doc = json.load(fh)
        result = cleanup.revert(session, actor, doc)
        print(f"[되돌리기] 묶음 {doc.get('batch_id')}")
        print(f"  되돌림 {len(result['reverted'])}건: " + (", ".join(f"#{i}" for i in result["reverted"]) or "없음"))
        print(f"  그 사이 도면이 바뀌어 건너뜀 {len(result['changed'])}건: "
              + (", ".join(f"#{i}" for i in result["changed"]) or "없음"))
        if result["failed"]:
            print(f"  되돌리지 못함 {len(result['failed'])}건: " + ", ".join(f"#{i}" for i in result["failed"]))
        return 0

    scans = cleanup.preview(session, ids)
    path = args.csv or f"blank_sheets_preview-{_stamp()}.csv"
    count = write_csv(path, scans)
    print(f"[{'적용' if args.apply else '미리 보기'}] CSV {count}줄 → {path}")
    print_summary(cleanup.summarize(scans))
    if not args.apply:
        print("실제로 빼려면 --apply --actor-user-id <처리자 user id> 를 붙이세요.")
        return 0

    doc = cleanup.apply(session, actor, ids)
    out = args.revert_file or f"blank_sheets_revert-{doc['batch_id']}.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    print(f"  뺌 {len(doc['orders'])}건 · 도면 {sum(len(o['excluded_keys']) for o in doc['orders'])}장 (묶음 {doc['batch_id']})")
    if doc["skipped"]:
        print(f"  훑은 뒤 바뀌어 건너뜀 {len(doc['skipped'])}건: " + ", ".join(f"#{s['order_id']}" for s in doc["skipped"]))
    if doc["failed"]:
        print(f"  빼지 못함 {len(doc['failed'])}건: " + ", ".join(f"#{s['order_id']}" for s in doc["failed"]))
    print(f"  되돌리기 파일 → {out}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """엔트리포인트. DB 주소는 환경변수로만 받고 찍지 않는다."""
    args = build_parser().parse_args(argv)
    if (args.apply or args.revert) and args.actor_user_id is None:
        print("--apply · --revert 에는 --actor-user-id 가 필요합니다.", file=sys.stderr)
        return 2
    url = prepare_database_url_env()
    if not url:
        print("DB 주소 환경변수(DATABASE_URL 또는 PG*)가 없습니다.", file=sys.stderr)
        return 2
    engine = create_engine(sqlalchemy_url(url), future=True)
    try:
        with Session(engine) as session:
            return _run(session, args)
    finally:
        engine.dispose()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
