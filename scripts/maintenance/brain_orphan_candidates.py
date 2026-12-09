"""회사 지식 외톨이(살아 있는데 지금 유효한 연결이 없는 항목)마다 이을 후보를 뽑아 JSON 으로 쓴다 — 읽기 전용.

DB 는 환경변수 ``DATABASE_URL`` 로 받는다(``db`` 모듈이 읽는다). 세션은 읽기 전용 트랜잭션으로 열어 필요한 행을 다 읽은 뒤 바로 되돌려 닫는다(코사인 계산은 그 뒤).
주소 · 비밀은 내지 않는다. 결과 JSON 은 **저장소 밖** 경로에 쓴다(항목 이름이 들어 있다).

사용 예 (Git Bash)::

    DATABASE_URL=... python scripts/maintenance/brain_orphan_candidates.py --out c:/tmp/foms-onto-1209/orphan_candidates.json
"""
import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

DEFAULT_OUT = r"c:\tmp\foms-onto-1209\orphan_candidates.json"


def main(argv=None) -> int:
    """외톨이 후보를 뽑아 JSON 으로 쓰고, 요약 숫자만 화면에 낸다."""
    parser = argparse.ArgumentParser(description="master brain orphan link candidates (read-only).")
    parser.add_argument("--out", default=DEFAULT_OUT, help="결과 JSON 경로(저장소 밖)")
    args = parser.parse_args(argv)
    if not os.getenv("DATABASE_URL"):
        print("DATABASE_URL 환경변수가 없다")
        return 1
    out = os.path.abspath(args.out)
    if os.path.splitdrive(out)[0].lower() == os.path.splitdrive(ROOT)[0].lower() and os.path.commonpath([out, ROOT]) == ROOT:
        print("결과 경로는 저장소 밖이어야 한다")
        return 1

    from sqlalchemy import text

    from db import db_session
    from foms.services.brain.orphan_candidates import dumps, load_context, report_from

    try:
        db_session.execute(text("SET TRANSACTION READ ONLY")) if db_session.get_bind().dialect.name == "postgresql" else None
        ctx = load_context(db_session)  # 필요한 행을 다 읽는다
        db_session.expunge_all()  # 읽은 줄을 세션에서 떼어 닫은 뒤에도 쓴다
    finally:
        db_session.rollback()  # 트랜잭션을 닫는다 — 계산은 그 뒤에
        db_session.remove()
    data = report_from(None, ctx)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(dumps(data))
    print(dumps({"summary": data["summary"], "out": out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
