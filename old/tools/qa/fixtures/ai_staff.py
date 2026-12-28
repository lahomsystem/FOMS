"""AI 직원(등록부 · 레벨 · 시험)을 견줄 때 쓰는 준비물. 시험 문제 후보 자료를 이어 쓰고 로그인만 더한다.

실행: python -m tools.qa.fixtures.ai_staff --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from tools.qa.fixtures import serve
from tools.qa.fixtures.eval_grow import seed

LOGINS = {"staff": {"username": "qa_staff", "role": "STAFF", "team": "PRODUCTION", "name": "생산 직원"}}
ENV = {"ANTHROPIC_API_KEY": "synthetic-placeholder", "FOMS_CS_BRAIN_DAILY_USD": "5"}

if __name__ == "__main__":
    serve(seed, logins=LOGINS)
