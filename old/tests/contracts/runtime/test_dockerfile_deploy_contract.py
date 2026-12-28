"""Railway Docker build contract tests."""

from pathlib import Path

from tools.ops.railway_service_settings import SETTINGS

_REPO_ROOT = Path(__file__).resolve().parents[3]


def test_dockerfile_installs_the_locked_packages_and_tolerates_slow_downloads() -> None:
    """이미지는 uv.lock 그대로 깔고(개발 도구 빼고), 내려받기가 느려도 여러 번 다시 해 본다."""
    dockerfile = (_REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "RUN uv sync --locked --no-dev" in dockerfile
    assert "UV_HTTP_TIMEOUT=120" in dockerfile
    assert "UV_HTTP_RETRIES=10" in dockerfile


def test_dockerfile_preserves_railway_runtime_entrypoint_contract() -> None:
    """The Docker image installs from the lock file and starts through start.sh."""
    dockerfile = (_REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "COPY pyproject.toml uv.lock ./" in dockerfile
    assert 'CMD ["sh", "start.sh"]' in dockerfile


def test_every_railway_service_has_a_predeploy_command() -> None:
    """마이그레이션은 web 만 하고, worker · sidefx · cron 은 wait 갈래다."""
    assert {name: values["preDeployCommand"] for name, values in SETTINGS.items()} == {
        "web": ["sh predeploy.sh"],
        "worker": ["sh predeploy.sh wait worker"],
        "sidefx": ["sh predeploy.sh wait sidefx"],
        "cron": ["sh predeploy.sh wait cron"],
    }


def test_predeploy_sh_has_no_bare_alembic_and_wait_branch_has_no_migration() -> None:
    """맨몸 alembic upgrade 가 없고, wait 갈래에는 마이그레이션이 없다."""
    text = (_REPO_ROOT / "predeploy.sh").read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "alembic upgrade" not in code
    assert "python tools/ops/run_migrations.py" in code
    assert "preflight_env.py" in code
    wait_branch = code.split('if [ "$1" = "wait" ]; then', 1)[1].split("\nfi", 1)[0]
    assert "wait_for_schema.py" in wait_branch
    assert "preflight_env.py" in wait_branch
    # 앱은 스키마가 맞아야 켜진다 — 켜 보기는 반드시 기다린 뒤에 한다.
    assert wait_branch.index("wait_for_schema.py") < wait_branch.index('start_check.py "$service"')
    assert "run_migrations" not in wait_branch and "alembic" not in wait_branch
    # 인자 없이 불렸는데 worker(USE_RQ_WORKER=1)면 마이그레이션 없이 wait worker 로 돌려야 한다
    # (서비스 설정이 web 것으로 잘못 들어간 worker — 막으면 옛 배포에 묶인다).
    guard = code.split('if [ "$1" = "wait" ]; then', 1)[0]
    assert '[ "${USE_RQ_WORKER:-}" = "1" ]' in guard
    assert "set -- wait worker" in guard and "RAILWAY_SERVICE_NAME" in guard
    assert "run_migrations" not in guard and "exit 1" not in guard
    assert code.index("set -- wait worker") < code.index('if [ "$1" = "wait" ]; then')
    assert "\r" not in text and text.startswith("#!/bin/sh\n")
