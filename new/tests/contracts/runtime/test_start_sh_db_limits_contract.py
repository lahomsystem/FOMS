"""start.sh 계약: web DB 연결 상한 처음 값은 web 갈래에서만 준다 (설계서 2026-12-21 3.1).

진짜 ``sh`` 로 start.sh 를 돌리되, ``gunicorn`` · ``python`` 을 env 만 찍는 가짜로 바꿔 끼운다.
WORKER 갈래(USE_RQ_WORKER=1)가 음성 대조군이다. SIDEFX · cron 은 start.sh 를 안 거친다
(railway-domain-sidefx.toml · railway-cron.toml 의 startCommand) — 그것도 함께 지킨다.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
START_SH = ROOT / "start.sh"
KEYS = ("FOMS_DB_STATEMENT_TIMEOUT_MS", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS")

_FAKE = '#!/bin/sh\necho "STMT=${FOMS_DB_STATEMENT_TIMEOUT_MS-unset}"\necho "IDLE=${FOMS_DB_IDLE_IN_TX_TIMEOUT_MS-unset}"\n'


def _sh_path(path: Path) -> str:
    """Git Bash(Windows) PATH 는 ``:`` 로 나뉘므로 ``C:/x`` 를 ``/c/x`` 로 바꾼다."""
    posix = path.as_posix()
    if os.name == "nt" and len(posix) > 1 and posix[1] == ":":
        posix = "/" + posix[0].lower() + posix[2:]
    return posix


def _run_start_sh(tmp_path: Path, extra_env: dict[str, str]) -> dict[str, str]:
    sh = shutil.which("sh")
    if not sh:
        pytest.skip("sh 가 없어 start.sh 를 돌려 볼 수 없다")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("gunicorn", "python"):
        fake = bin_dir / name
        fake.write_text(_FAKE, encoding="utf-8", newline="\n")
        fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k not in KEYS and k != "USE_RQ_WORKER"}
    env.update(extra_env)
    script = 'PATH="$1:$PATH"; export PATH; exec sh "$2"'
    result = subprocess.run(
        [sh, "-c", script, "sh", _sh_path(bin_dir), _sh_path(START_SH)],
        env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, result.stderr
    pairs = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    return pairs


def test_start_sh_web_branch_sets_default_limits(tmp_path) -> None:
    assert _run_start_sh(tmp_path, {}) == {"STMT": "60000", "IDLE": "300000"}


def test_start_sh_web_branch_keeps_existing_env(tmp_path) -> None:
    out = _run_start_sh(tmp_path, {"FOMS_DB_STATEMENT_TIMEOUT_MS": "0", "FOMS_DB_IDLE_IN_TX_TIMEOUT_MS": "1234"})
    assert out == {"STMT": "0", "IDLE": "1234"}


def test_start_sh_worker_branch_sets_no_limits(tmp_path) -> None:
    """음성 대조군: WORKER 갈래는 상한을 주지 않는다."""
    out = _run_start_sh(tmp_path, {"USE_RQ_WORKER": "1", "REDIS_URL": "redis://x"})
    assert out == {"STMT": "unset", "IDLE": "unset"}


def test_start_sh_limits_only_inside_web_branch() -> None:
    text = START_SH.read_text(encoding="utf-8")
    else_at = text.index("\nelse\n")
    for key in KEYS:
        assert text.count(key) == 2, key  # export 한 줄에 두 번 = 한 곳에만
        assert text.index(key) > else_at, f"{key} 가 web 갈래(else) 밖에 있다"


@pytest.mark.parametrize("toml", ["railway-domain-sidefx.toml", "railway-cron.toml"])
def test_start_sh_not_used_by_sidefx_or_cron(toml) -> None:
    text = (ROOT / toml).read_text(encoding="utf-8")
    assert "start.sh" not in text.split("startCommand", 1)[1].splitlines()[0]
    for key in KEYS:
        assert key not in text
