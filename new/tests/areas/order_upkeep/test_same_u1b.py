"""목록용 칸을 다시 채우는 새 코드가 옛 코드와 같은 파일을 적고 같은 줄을 남기는지 본다.

기록 파일은 시험용 임시 폴더에만 적고, 주문은 시험용으로 만든 DB 에만 심는다.
"""

from __future__ import annotations

import datetime
import hashlib
import itertools
import json
import re
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.areas.order_upkeep.service import flat_artifact as new_artifact
from foms.areas.order_upkeep.service import flat_audit as new_audit
from foms.areas.order_upkeep.service import flat_backfill as new_backfill
from foms.services.orders import erp_flat_artifact as old_artifact
from foms.services.orders import erp_flat_audit as old_audit
from foms.services.orders import erp_flat_backfill as old_backfill
from foms.services.security.backfill import crypto, manifest, runs
from foms.services.security.ops_approval import compute_scope_sha256, nonce_hash_from_secret
from models import Base, OpsApprovalRequest, Order, User
from tests.support.ops_approval_seed import principal_version

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
DB_NAME = "시험-db"
SECRET = b"s" * 32
APPROVAL = "00000000-0000-4000-8000-000000000003"
ADMIN = 1_030_001
FIRST, SECOND, THIRD, MATCHED, MONEY, BROKEN = range(1_130_001, 1_130_007)
OLD = SimpleNamespace(name="old", artifact=old_artifact, audit=old_audit, backfill=old_backfill)
NEW = SimpleNamespace(name="new", artifact=new_artifact, audit=new_audit, backfill=new_backfill)
FILES = ["safe.csv.enc", "ambiguous.csv.enc", "manifest.json", "sha.txt", "approval-scope.json", "summary.json", "key-envelope.json"]


def _attempt(work: Callable[[], Any]) -> Any:
    try:
        return work()
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error), str(error)


# ---- 기록 파일 ----------------------------------------------------------------


@pytest.fixture
def lock(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """윈도우에서만 되는 열쇠 잠그기를 대신하고, 무작위 값이 늘 같은 차례로 나오게 한다. 부르면 처음부터 다시 나온다."""
    def unwrap(wrapped: bytes, entropy: bytes) -> bytes:
        if wrapped[:32] != entropy:
            raise crypto.BackfillCryptoError("열쇠가 맞지 않다")
        return wrapped[32:]

    monkeypatch.setattr(crypto, "_dpapi_protect", lambda data, entropy: entropy + data)
    monkeypatch.setattr(crypto, "_dpapi_unprotect", unwrap)
    for module in (crypto, old_artifact, new_artifact):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)

    def restart() -> None:
        turn = itertools.count(1)
        monkeypatch.setattr(crypto, "os", SimpleNamespace(name="nt", urandom=lambda size: bytes([next(turn)]) * size))

    restart()
    return restart


def _report(code: Any, *, empty: bool = False) -> Any:
    audit = code.audit
    if empty:
        return audit.AuditReport()
    row = audit.FlatColumnAudit
    return audit.AuditReport(
        total=7, counts={"CLEAN": 4, "SAFE": 2, "AMBIGUOUS": 1},
        safe_audits=[row(FIRST, "SAFE", ("erp_stage_code", "phone"), None, "a" * 64), row(SECOND, "SAFE", ("phone",), None, "b" * 64)],
        ambiguous_audits=[row(MONEY, "AMBIGUOUS", ("payment_amount",), "PAYMENT_AMOUNT_DRIFT", "c" * 64)])


def _write(code: Any, root: Path, lock: Callable[[], None], *, empty: bool = False, block: str = "", **asked: Any) -> tuple[Any, Path]:
    """한쪽 코드로 기록을 적는다. ``block`` 은 그 이름을 폴더로 막아 적다가 멈추게 한다."""
    folder = root / code.name / "기록"
    folder.mkdir(parents=True)
    if block:
        (folder / block).mkdir()
    lock()
    answer = _attempt(lambda: code.artifact.write_audit_artifact(folder, _report(code, empty=empty), db_instance_id=DB_NAME, **asked))
    return (_without_folder(answer, root / code.name) if block else answer), folder


def _without_folder(answer: object, folder: Path) -> str:
    """오류 글에서 폴더 이름을 뺀다. 윈도우는 오류를 글로 바꿀 때마다 빗금을 곱절로 적는다."""
    return re.sub(r"\\+", "/", str(answer)).replace(folder.as_posix(), "")


def _files(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}


@pytest.mark.parametrize("asked", [
    {}, {"now": datetime.datetime(2025, 5, 6, 7, 8, 9)}, {"expected_run_row_version": 4}, {"empty": True}])
def test_writes_the_same_files(tmp_path: Path, lock: Callable[[], None], asked: dict[str, Any]) -> None:
    (was, old_folder), (now, new_folder) = (_write(code, tmp_path, lock, **asked) for code in (OLD, NEW))
    assert (now, list(now)) == (was, list(was))
    files = _files(new_folder)
    assert files == _files(old_folder)
    assert sorted(files) == sorted(FILES)
    scope = json.loads(files["approval-scope.json"])
    assert {name: scope[name] for name in now} == now


@pytest.mark.parametrize("block", FILES)
def test_stops_at_the_same_file(tmp_path: Path, lock: Callable[[], None], block: str) -> None:
    (was, old_folder), (now, new_folder) = (_write(code, tmp_path, lock, block=block) for code in (OLD, NEW))
    assert now == was
    assert block in now
    assert _files(new_folder) == _files(old_folder)
    assert set(_files(new_folder)) == set(FILES[:FILES.index(block)])


def _change_json(name: str, change: Callable[[dict[str, Any]], Any]) -> Callable[[Path], None]:
    def spoil(folder: Path) -> None:
        data = json.loads((folder / name).read_text(encoding="utf-8"))
        change(data)
        (folder / name).write_text(json.dumps(data), encoding="utf-8")
    return spoil


def _change_manifest(folder: Path) -> None:
    """요약의 칸 목록 해시를 바꾸고, 요약을 가리키는 두 자리까지 맞춰 둔다."""
    _change_json("manifest.json", lambda data: data.update(column_schema_sha256="0" * 64))(folder)
    digest = hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest()
    (folder / "sha.txt").write_text(digest + "\n", encoding="utf-8")
    _change_json("approval-scope.json", lambda data: data.update(manifest_sha256=digest))(folder)


SPOILS: dict[str, tuple[Callable[[Path], Any], str | None]] = {
    "그대로": (lambda folder: None, None),
    "건수 없음": (_change_json("approval-scope.json", lambda data: data.pop("masked_counts")), None),
    "요약 바뀜": (lambda folder: (folder / "manifest.json").write_bytes(b"{}"), "sha.txt does not match"),
    "다른 요약의 승인": (_change_json("approval-scope.json", lambda data: data.update(manifest_sha256="0" * 64)), "does not bind"),
    "문서 해시 없음": (_change_json("approval-scope.json", lambda data: data.pop("source_composite_sha256")), "source_composite_sha256"),
    "문서 해시 다름": (_change_json("approval-scope.json", lambda data: data.update(source_composite_sha256="0" * 64)), ""),
    "목록 해시 없음": (_change_json("approval-scope.json", lambda data: data.pop("mapping_sha256")), "mapping_sha256"),
    "칸 목록 다름": (_change_manifest, ""),
    "열쇠 종류 다름": (_change_json("key-envelope.json", lambda data: data.update(provider="다름")), "provider mismatch"),
    **{f"{name} 없음": ((lambda folder, name=name: (folder / name).unlink()), name)
       for name in FILES if name not in ("ambiguous.csv.enc", "summary.json")},
    "범위와 열쇠 없음": (lambda folder: [(folder / name).unlink() for name in ("key-envelope.json", "approval-scope.json")], "approval-scope.json"),
    "문서 해시와 열쇠 없음": (
        lambda folder: (SPOILS["문서 해시 없음"][0](folder), (folder / "key-envelope.json").unlink()), "source_composite_sha256"),
}


@pytest.mark.parametrize("spoil", SPOILS)
def test_reads_the_same_record(tmp_path: Path, lock: Callable[[], None], spoil: str) -> None:
    _, folder = _write(OLD, tmp_path, lock)
    change, complaint = SPOILS[spoil]
    change(folder)
    was, now = (_attempt(lambda code=code: asdict(code.artifact.load_audit_artifact(folder, db_instance_id=DB_NAME))) for code in (OLD, NEW))
    assert now == was
    if complaint is None:
        assert now["safe_targets"] == [(FIRST, "a" * 64), (SECOND, "b" * 64)]
        assert now["masked_counts"] == ({} if spoil == "건수 없음" else {"total": 7, "safe": 2, "ambiguous": 1, "clean": 4})
    else:
        assert complaint in now[1]


def test_other_db_or_folder_cannot_open(tmp_path: Path, lock: Callable[[], None]) -> None:
    _, folder = _write(NEW, tmp_path, lock)
    moved = folder.rename(folder.with_name("다른 폴더"))
    for name in ("다른-db", DB_NAME):
        was, now = (_attempt(lambda code=code, name=name: code.artifact.load_audit_artifact(moved, db_instance_id=name)) for code in (OLD, NEW))
        assert now == was
        assert now[0] is crypto.BackfillCryptoError and "entropy check mismatch" in now[1]


def test_errors_are_the_old_ones() -> None:
    assert new_artifact.ArtifactError is old_artifact.ArtifactError
    assert new_backfill.ApplyAuthorizationError is old_backfill.ApplyAuthorizationError


# ---- 다시 채우기 --------------------------------------------------------------


def _order(number: int, document: Any, **flat: Any) -> Order:
    return Order(id=number, received_date="2026-01-01", customer_name="홍길동", phone="010-0000-0000", address="서울", product="장",
                 status="RECEIVED", is_erp_order=True, created_at=NOW, structured_data=document, **flat)


def _seed(db: Session) -> None:
    db.add(User(id=ADMIN, username="same_u1b", password="x", name="김철수", role="ADMIN", is_active=True))
    db.add_all([
        _order(FIRST, {"workflow": {"stage": "MEASURE"}, "parties": {"manager": {"name": "이영희"}}}),
        _order(SECOND, {"workflow": {"stage": "DRAWING"}, "parties": {"customer": {"phone": "010-0000-1111"}}}),
        _order(THIRD, {"workflow": {"stage": "CONFIRM"}}),
        _order(MATCHED, {}),
        _order(MONEY, {"payment": {"deposit": 50000}}, payment_amount=0),
        _order(BROKEN, ["목록"]),
    ])
    db.commit()
    old_backfill.sync_erp_flat_columns(db.get(Order, MATCHED), {})
    db.commit()


class Desk:
    """옛 코드나 새 코드 하나로 다시 채우는 자리. 나간 SQL 과 커밋 자리를 차례대로 적는다."""

    def __init__(self, db: Session, code: Any, patch: pytest.MonkeyPatch, log: list[str]) -> None:
        self.db, self.code, self.patch, self.log = db, code, patch, log
        self.audit = code.audit.audit_orders(db)
        self.targets = self.audit.safe_targets()

    def approve(self) -> Callable[[Session, Any], None]:
        """승인 줄을 심고, 그 승인을 쓰는 함수를 준다."""
        audit = self.audit
        scope = manifest.build_approval_scope(
            packet_id=self.code.audit.PACKET_ID, phase=self.code.audit.PHASE, manifest_sha256=audit.manifest_sha256(),
            mapping_sha256=audit.mapping_sha256(), db_instance_id=DB_NAME, source_composite_sha256=audit.source_composite_sha256(),
            expected_run_row_version=1, masked_counts=audit.masked_counts())
        asked = runs.ops_scope_for_backfill(scope, "BACKFILL_APPLY")
        version = principal_version(self.db, ADMIN)
        self.db.add(OpsApprovalRequest(
            id=APPROVAL, operation_type="BACKFILL_APPLY", scope_sha256=compute_scope_sha256(asked),
            artifact_sha256=asked["artifact_sha256"], expected_version=asked["expected_version"],
            nonce_hash=nonce_hash_from_secret(SECRET), expires_at=NOW + datetime.timedelta(minutes=10), state="APPROVED",
            approved_by_user_id=ADMIN, approved_principal_version=version, approved_at=NOW, operator_identity_hash="0" * 64, created_at=NOW))
        self.db.commit()

        def consume(session: Session, run: Any) -> None:
            self.log.append("승인 씀")
            runs.consume_backfill_apply(session, run.run_id, approval_scope=scope, approval_id=APPROVAL,
                                        admin_principal_version=version, raw_secret=SECRET, now=NOW)
        return consume

    def run(self, **asked: Any) -> Any:
        """한 번 돌린다. 막히면 되돌린다."""
        self.log.append("시작")
        try:
            report = self.code.backfill.run_backfill(self.db, **{
                "db_instance_id": DB_NAME, "owner_identity": "김철수", "safe_targets": self.targets, "now": NOW,
                "manifest_sha256": self.audit.manifest_sha256(), "mapping_sha256": self.audit.mapping_sha256(), **asked})
        except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
            self.db.rollback()
            return type(error), str(error)
        self.log.append("돌아옴")
        return asdict(report)

    def breaks_at_third(self, **asked: Any) -> Any:
        """셋째 주문을 채우다 끊기게 해서 한 번 돌린다."""
        real = self.code.backfill.sync_erp_flat_columns

        def breaks(order: Any, document: Any) -> None:
            if order.id == THIRD:
                raise RuntimeError("끊김")
            real(order, document)

        with self.patch.context() as patch:
            patch.setattr(self.code.backfill, "sync_erp_flat_columns", breaks)
            return self.run(**asked)

    def left(self) -> int:
        """아직 어긋난 주문 수. 없는 주문 하나를 섞어 묻는다."""
        return self.code.backfill.count_flat_drift(self.db, [FIRST, SECOND, THIRD, BROKEN + 1])


Both = Callable[[Callable[[Desk], Any]], tuple[Any, list[str]]]


@pytest.fixture
def both(pg_engine: Engine) -> Iterator[Both]:
    """이야기를 옛 코드와 새 코드로 돌려 답 · 모든 표의 줄 · SQL 차례 · 커밋 자리가 같은지 본다. 끝나면 모두 되돌린다."""
    assert (pg_engine.url.database or "").startswith("foms_test_")
    with pg_engine.connect() as conn:
        outer = conn.begin()
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            _seed(db)

        def once(code: Any, story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]], list[str]]:
            log: list[str] = []

            def note(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any) -> None:
                log.append(re.sub(r"sa_savepoint_\d+", "<자리>", f"{statement} {values}"))

            start = conn.begin_nested()
            for table in ("maintenance_backfill_checkpoints", "maintenance_backfill_approvals"):
                conn.execute(text(f"ALTER SEQUENCE {table}_id_seq RESTART WITH 1130001"))
            event.listen(conn, "before_cursor_execute", note)
            try:
                with pytest.MonkeyPatch.context() as patch, Session(conn, join_transaction_mode="create_savepoint") as db:
                    turn = itertools.count(1)
                    patch.setattr(runs, "new_lease_token", lambda: (bytes([next(turn)]) * 32, "쓰지 않는 값"))
                    for module in (runs, code.backfill):
                        patch.setattr(module, "now_utc_naive", lambda: NOW)
                    event.listen(db, "after_commit", lambda _db: log.append("커밋"))
                    event.listen(db, "after_rollback", lambda _db: log.append("되돌리기"))
                    answer = story(Desk(db, code, patch, log))
            finally:
                event.remove(conn, "before_cursor_execute", note)
            rows = {table.name: sorted(str(tuple(row)) for row in conn.execute(select(table))) for table in Base.metadata.sorted_tables}
            start.rollback()
            return answer, rows, log

        def run(story: Callable[[Desk], Any]) -> tuple[Any, list[str]]:
            was, now = once(OLD, story), once(NEW, story)
            for before, after in zip(was, now, strict=True):
                assert after == before
            return now[0], now[2]

        yield run
        outer.rollback()


@pytest.mark.parametrize("batch_size", [500, 3, 2, 1])
def test_fills_every_batch(both: Both, batch_size: int) -> None:
    def story(desk: Desk) -> Any:
        found = [number for number, _ in desk.targets]
        return found, desk.left(), desk.run(batch_size=batch_size, activate_approval=desk.approve()), desk.left()

    (found, before, report, after), log = both(story)
    assert (found, before, after) == ([FIRST, SECOND, THIRD], 3, 0)
    batches = -(-3 // batch_size)
    assert {name: report[name] for name in ("state", "total_rows", "completed_rows", "resynced_orders", "batches", "stopped_drift")} == {
        "state": "DONE", "total_rows": 3, "completed_rows": 3, "resynced_orders": 3, "batches": batches, "stopped_drift": False}
    # 승인을 쓴 뒤 · 차례를 잡은 뒤 · 묶음마다 · 끝낼 때 커밋한다.
    assert log[log.index("시작"):log.index("돌아옴")].count("커밋") == 3 + batches


def test_order_of_targets_and_default_time(both: Both) -> None:
    """목록이 뒤섞여도 번호 차례로 채우고, 때를 넘기지 않으면 지금으로 적는다."""
    report, _ = both(lambda desk: desk.run(safe_targets=desk.targets[::-1], batch_size=1, now=None, activate_approval=desk.approve()))
    assert report["state"] == "DONE"


@pytest.mark.parametrize(("batch_size", "done"), [(1, 1), (2, 0), (500, 0)])
def test_stops_when_an_order_changed(both: Both, batch_size: int, done: int) -> None:
    def story(desk: Desk) -> Any:
        consume = desk.approve()
        desk.db.get(Order, SECOND).structured_data = {"workflow": {"stage": "CONFIRM"}}
        desk.db.commit()
        return (desk.run(batch_size=batch_size, activate_approval=consume), desk.left(),
                desk.run(batch_size=batch_size, now=NOW + datetime.timedelta(minutes=5)))

    (report, left, again), _ = both(story)
    assert (report["state"], report["stopped_drift"], report["completed_rows"], report["batches"]) == ("STOPPED_DRIFT", True, done, done + 1)
    assert left == 3 - done
    assert again[0] is runs.BackfillRunError or again["stopped_drift"]


@pytest.mark.parametrize("batch_size", [1, 2])
def test_goes_on_after_a_break(both: Both, batch_size: int) -> None:
    """셋째 주문에서 끊긴 뒤 다시 돌리면 남은 것만 채운다. 승인은 다시 쓰지 않는다."""
    def story(desk: Desk) -> Any:
        consume = desk.approve()
        broken = desk.breaks_at_third(batch_size=batch_size, activate_approval=consume)
        held = desk.run(batch_size=batch_size, activate_approval=consume)
        later = desk.run(batch_size=batch_size, now=NOW + datetime.timedelta(minutes=5), activate_approval=consume)
        return broken, held, later, desk.left()

    (broken, held, later, left), log = both(story)
    assert broken == (RuntimeError, "끊김")
    assert held[0] is runs.BackfillLeaseError
    assert (later["state"], later["completed_rows"], later["resynced_orders"], later["batches"], left) == ("DONE", 3, 1, 1, 0)
    assert log.count("승인 씀") == 1


def test_nothing_starts_without_approval(both: Both) -> None:
    (answer, left), _ = both(lambda desk: (desk.run(), desk.left()))
    assert (answer[0], left) == (runs.BackfillLeaseError, 3)


def test_odd_targets(both: Both) -> None:
    """채울 것이 없을 때, 없는 주문이나 문서가 깨진 주문이 섞였을 때, 묶음 크기가 0 일 때."""
    def story(desk: Desk) -> Any:
        consume = desk.approve()
        source = desk.code.audit.source_sha
        odd = [(BROKEN, source(["목록"])), (BROKEN + 1, source(None)), *desk.targets]
        later = NOW + datetime.timedelta(minutes=5)
        return (desk.run(batch_size=0, activate_approval=consume), desk.run(safe_targets=odd, now=later),
                desk.run(safe_targets=[], now=later + datetime.timedelta(minutes=5)))

    (no_size, odd, empty), _ = both(story)
    assert no_size[0] is ZeroDivisionError
    assert odd["resynced_orders"] == 3
    assert (empty["total_rows"], empty["batches"]) == (0, 0)


def test_goes_on_with_another_batch_size(both: Both) -> None:
    """한 건씩 채우다 끊긴 뒤 두 건씩으로 바꿔 이으면, 옛것처럼 묶음 번호가 겹쳐 막힌다."""
    def story(desk: Desk) -> Any:
        broken = desk.breaks_at_third(batch_size=1, activate_approval=desk.approve())
        return broken, desk.run(batch_size=2, now=NOW + datetime.timedelta(minutes=5)), desk.left()

    (broken, later, left), _ = both(story)
    assert broken == (RuntimeError, "끊김")
    assert later[0] is IntegrityError and "uq_maintenance_backfill_checkpoint_seq" in later[1]
    assert left == 1
