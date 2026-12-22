"""배포 교체 때 옛 web 이 하던 요청을 끝낼 시간을 지키는 계약(2026-12-21).

Railway 는 SIGTERM 뒤 drainingSeconds(기본 0초)가 지나면 SIGKILL 한다. gunicorn
--graceful-timeout 이 그보다 길면 듣지 않으므로, 둘의 크기 관계를 고정한다.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _graceful(path: str) -> int:
    text = (ROOT / path).read_text(encoding="utf-8")
    found = re.findall(r"--graceful-timeout\s+(\d+)", text)
    assert found, f"{path} 에 --graceful-timeout 이 없다"
    return int(found[-1])


def test_draining_longer_than_gunicorn_graceful():
    deploy = tomllib.loads((ROOT / "railway.toml").read_text(encoding="utf-8"))["deploy"]
    draining = int(deploy.get("drainingSeconds", 0))
    assert draining >= 60, "drainingSeconds 가 없거나 짧으면 배포 때 진행 중 요청이 끊긴다"
    # 헬스체크 세 번 실패(≈100초)면 옛 컨테이너가 재시작돼 진행 중 요청이 502 로 끊긴다.
    assert draining <= 90, "drainingSeconds 가 길면 드레인 중 헬스체크 실패로 옛 컨테이너가 다시 켜진다"
    for path in ("start.sh", "Procfile"):
        graceful = _graceful(path)
        assert 30 <= graceful < draining, f"{path} graceful={graceful} draining={draining}"


def test_predeploy_runs_no_out_of_chain_ddl():
    """alembic 밖에서 ALTER 하던 ensure_schema.py 는 2026-12-22 걷어 냈다 — 다시 부르지 않는다."""
    text = (ROOT / "predeploy.sh").read_text(encoding="utf-8")
    calls = [ln for ln in text.splitlines() if "ensure_schema" in ln and not ln.lstrip().startswith("#")]
    assert calls == []
    assert not (ROOT / "tools" / "ops" / "ensure_schema.py").exists()
