"""WDC_LINK PG 시험 두 파일이 똑같이 복사해 쓰던 준비 함수 모음(견적 · 주문 · 경계 표식 · 정적 검사용 코드 읽기)."""

from __future__ import annotations

import ast
import inspect
import uuid

from sqlalchemy import text


def make_estimate(session, customer="고객") -> int:
    from wdcalculator_models import Estimate

    e = Estimate(customer_name=customer, estimate_data={"items": []})
    session.add(e)
    session.flush()
    return e.id


def make_order(session, order_id, sd):
    from models import Order

    o = Order(
        id=order_id, received_date="2026-07-26", customer_name="WDCLINK_TEST",
        phone="010-0000-0000", address="서울", product="침대", structured_data=sd,
    )
    session.add(o)
    session.commit()


def seed_marker(session, uid):
    """generic feature_cutover_markers 에 WDC_LINK marker 를 심는다(canonical 경계). ``uid`` 는 승인자 id."""
    session.execute(
        text(
            "INSERT INTO feature_cutover_markers (family, cutover_sha, cutover_generation, "
            "minimum_compatibility_generation, readiness_artifact_sha256, ops_approval_id, "
            "approved_by_admin_user_id) VALUES (:f, :sha, 1, 1, :art, :oid, :uid)"
        ),
        {"f": "WDC_LINK", "sha": "0" * 64, "art": "0" * 64, "oid": str(uuid.uuid4()), "uid": uid},
    )
    session.commit()


def code_without_docstrings(module) -> str:
    """모듈 소스에서 docstring(설명문)을 지운 실행 코드만 반환(정적 불변식 검사용)."""
    tree = ast.parse(inspect.getsource(module))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                body[0].value.value = ""
    return ast.unparse(tree)
