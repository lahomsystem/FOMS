"""master brain — 사진 신호 규칙(상담 AI 지시문 13번)을 회사 지식 노드로 올리는 '사장님 승인 제안' 관리자 스크립트(사장님 12-07 승인).

**기본은 미리 보기다**: 지금 상태(노드 · 열린 제안 · 연결)와 할 일의 이름만 낸다(brain 쓰기 0, 글 없음). ``--apply`` 를 줘야 제안을 만든다.

- 제안만 만든다 — **승인 · 반영은 하지 않는다**(사장님이 승인 화면에서 누른다). 노드 종류는 이미 있는 ``image_read_rule``, 제품과는 기존
  ``applies_to``. 노드 글은 지금 박힌 지시문 13번 글 그대로다(:mod:`foms.services.cs_agent.photo_rule_node`).
- 노드가 반영되기 전에는 연결 제안을 만들 수 없다. 사장님이 노드를 승인한 뒤 ``--product-key`` 를 주고 한 번 더 돌린다
  (``--product-key`` 는 제품 라인 · 옵션 노드 키, 여러 번 줄 수 있다). 미리 보기에서 ``links[].state`` 가 ``would_file`` 이어야 만든다.
- 멱등 — 이미 노드 · 열린 제안 · 연결이 있으면 건너뛴다. 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정을
  그대로 쓴다 — local · staging 밖은 ``--i-have-owner-approval`` 없이 만들지 않는다. ``--apply`` 에는 ``--actor``(켜진 ADMIN 아이디)가 필요하다.

사용 예 (PowerShell 5.x)::

    python scripts/maintenance/brain_photo_rule_node.py
    python scripts/maintenance/brain_photo_rule_node.py --apply --actor <ADMIN 아이디> [--i-have-owner-approval]
    python scripts/maintenance/brain_photo_rule_node.py --product-key <제품 노드 키> --apply --actor <ADMIN 아이디>
"""
import argparse
import importlib.util
import json
import os
import sys
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain.errors import BrainError  # noqa: E402
from foms.services.cs_agent import photo_rule_node  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1


def _knowledge_tool() -> Any:
    """기준 답 관리자 스크립트(환경 판정 · ADMIN 확인 · 멈춤 까닭)를 그대로 불러 쓴다."""
    path = os.path.join(ROOT, "tools", "ops", "cs_agent_knowledge.py")
    spec = importlib.util.spec_from_file_location("cs_agent_knowledge_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _knowledge_tool()
Refused = TOOL.Refused


def parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    """CLI 인자."""
    parser = argparse.ArgumentParser(description="master brain — file the photo-signal rule node as an open proposal "
                                                 "(default preview, never applies).")
    parser.add_argument("--apply", action="store_true", help="실제로 제안을 만든다(기본은 미리 보기 — 쓰기 0)")
    parser.add_argument("--product-key", dest="product_keys", action="append", default=[], metavar="KEY",
                        help="applies_to 로 이을 제품 라인 · 옵션 노드 키(여러 번 — 노드가 반영된 뒤에만 연결 제안이 만들어진다)")
    parser.add_argument("--actor", help="--apply 때 꼭: 제안하는 사람(켜진 ADMIN 아이디)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 만들 때 꼭: 사장님이 제안 올리기를 승인했다")
    return parser.parse_args(argv)


def check_apply(args: argparse.Namespace, environment: str) -> None:
    """``--apply`` 앞 검사 — DB 를 건드리기 전에 모두 본다."""
    if not args.actor:
        raise Refused("ACTOR_REQUIRED", "--apply 에는 --actor(켜진 ADMIN 아이디)가 있어야 한다")
    if TOOL.needs_owner_approval(environment) and not args.owner_approval:
        raise Refused("OWNER_APPROVAL_REQUIRED",
                      f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 만들지 않는다")


def work(session: Any, args: argparse.Namespace) -> dict:
    """미리 보기 · 제안 만들기."""
    if not args.apply:
        return {"mode": "preview", "plan": photo_rule_node.plan(session, args.product_keys)}
    actor_id = TOOL.resolve_actor(session, args.actor)
    out = {"mode": "apply", "plan": photo_rule_node.plan(session, args.product_keys),
           "filed": photo_rule_node.file_proposals(session, actor_id=actor_id, product_keys=args.product_keys)}
    session.commit()
    return out


def _print(out: dict) -> None:
    """JSON 출력(PS-ENC-01 — cp949 콘솔에서도 한글이 깨지지 않게 UTF-8 로)."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 보기 · 제안 만듦 — 막힌 것이 있어도), 1 = 쓰지 않고 멈춤(운영 막기 · ADMIN 아님).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply:
            check_apply(args, environment)
        with app.app_context():
            try:
                out.update(work(db_session, args))
            finally:
                db_session.rollback()  # 미리 보기 · 멈춤의 트랜잭션을 닫는다(만든 것은 이미 커밋)
                db_session.remove()
    except (Refused, BrainError) as exc:
        out.update(ok=False, error=getattr(exc, "code", "ERROR"), message=str(exc))
        _print(out)
        return EXIT_REFUSED
    out["ok"] = True
    out["applied"] = bool(args.apply)
    _print(out)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(run())
