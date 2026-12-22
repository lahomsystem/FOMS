"""Railway Docker build contract tests."""

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]


def test_dockerfile_pip_install_is_resilient_to_slow_package_downloads() -> None:
    """Production Docker builds should tolerate transient PyPI read stalls."""
    dockerfile = (_REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "PIP_DISABLE_PIP_VERSION_CHECK=1" in dockerfile
    assert "PIP_DEFAULT_TIMEOUT=120" in dockerfile
    assert "PIP_RETRIES=10" in dockerfile
    assert "PIP_NO_CACHE_DIR=1" in dockerfile
    # pip self-upgrade omitted — Railway builds hit BrokenPipe on pip 25→26 fetch
    assert "for attempt in 1 2 3 4 5" in dockerfile
    assert "python -m pip install --timeout 120 --retries 10 setuptools wheel" in dockerfile
    assert "python -m pip install --timeout 120 --retries 10 -r requirements.txt" in dockerfile


def test_dockerfile_preserves_railway_runtime_entrypoint_contract() -> None:
    """The Docker fallback must keep the shared requirements/start.sh contract."""
    dockerfile = (_REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "COPY requirements.txt ." in dockerfile
    assert 'CMD ["sh", "start.sh"]' in dockerfile


def test_railway_tomls_have_predeploy_commands() -> None:
    """네 서비스 toml 모두 preDeployCommand 가 있고, worker · sidefx · cron 은 wait 갈래다."""
    assert 'preDeployCommand = "sh predeploy.sh"' in (_REPO_ROOT / "railway.toml").read_text(encoding="utf-8")
    for toml, name in (
        ("railway-worker.toml", "worker"),
        ("railway-domain-sidefx.toml", "sidefx"),
        ("railway-cron.toml", "cron"),
    ):
        text = (_REPO_ROOT / toml).read_text(encoding="utf-8")
        assert f'preDeployCommand = "sh predeploy.sh wait {name}"' in text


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
    # (대시보드 Config Path 가 비어 web 용 railway.toml 을 읽는 worker — 막으면 옛 배포에 묶인다).
    guard = code.split('if [ "$1" = "wait" ]; then', 1)[0]
    assert '[ "${USE_RQ_WORKER:-}" = "1" ]' in guard
    assert "set -- wait worker" in guard and "RAILWAY_SERVICE_NAME" in guard
    assert "run_migrations" not in guard and "exit 1" not in guard
    assert code.index("set -- wait worker") < code.index('if [ "$1" = "wait" ]; then')
    assert "\r" not in text and text.startswith("#!/bin/sh\n")
