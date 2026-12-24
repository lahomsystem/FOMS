"""Railway 위에서 R2 키가 빠졌을 때 local 로 조용히 넘어가지 않는지 확인."""

import pytest

from foms.services import storage as storage_module
from foms.services.storage import StorageAdapter

_R2_KEYS = (
    "R2_ACCOUNT_ID",
    "R2_ENDPOINT",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_BUCKET_NAME",
)
_CLEAR = _R2_KEYS + (
    "STORAGE_TYPE",
    "FOMS_ALLOW_LOCAL_STORAGE",
    "RAILWAY_ENVIRONMENT",
    "RAILWAY_SERVICE_NAME",
    "RAILWAY_PROJECT_ID",
)


@pytest.fixture
def env(monkeypatch):
    for k in _CLEAR:
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def _detect():
    return StorageAdapter.__new__(StorageAdapter)._detect_storage_type()


def _set_r2(env):
    env.setenv("R2_ACCOUNT_ID", "acct-secret-value")
    env.setenv("R2_ACCESS_KEY_ID", "ak-secret-value")
    env.setenv("R2_SECRET_ACCESS_KEY", "sk-secret-value")
    env.setenv("R2_BUCKET_NAME", "bucket")


def test_railway_without_keys_raises_with_names_only(env):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    env.setenv("R2_BUCKET_NAME", "bucket-secret-value")
    with pytest.raises(RuntimeError) as exc:
        _detect()
    msg = str(exc.value)
    assert "R2_ACCESS_KEY_ID" in msg
    assert "R2_SECRET_ACCESS_KEY" in msg
    assert "R2_BUCKET_NAME" not in msg
    assert "bucket-secret-value" not in msg


def test_railway_without_keys_with_escape_switch_falls_back_to_local(env):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    env.setenv("FOMS_ALLOW_LOCAL_STORAGE", "1")
    assert _detect() == "local"


def test_outside_railway_is_local(env):
    assert _detect() == "local"


def test_railway_with_keys_is_r2(env):
    env.setenv("RAILWAY_SERVICE_NAME", "web")
    _set_r2(env)
    assert _detect() == "r2"


def test_railway_with_endpoint_instead_of_account_id_is_r2(env):
    env.setenv("RAILWAY_PROJECT_ID", "p")
    _set_r2(env)
    env.delenv("R2_ACCOUNT_ID")
    env.setenv("R2_ENDPOINT", "https://example.invalid")
    assert _detect() == "r2"


# --- STORAGE_TYPE 를 직접 적은 갈래 · boto3 없음 · 클라이언트 생성 실패: Railway 위에서는 local 로 안 넘어간다 ---


def _build(tmp_path, env):
    env.setenv("UPLOAD_FOLDER", str(tmp_path / "uploads"))
    return StorageAdapter()


def test_explicit_r2_without_keys_on_railway_raises(env, tmp_path):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    env.setenv("STORAGE_TYPE", "r2")
    env.setattr(storage_module, "BOTO3_AVAILABLE", True)
    env.setenv("R2_BUCKET_NAME", "bucket-secret-value")
    with pytest.raises(RuntimeError) as exc:
        _build(tmp_path, env)
    msg = str(exc.value)
    assert "R2_ACCESS_KEY_ID" in msg and "R2_SECRET_ACCESS_KEY" in msg
    assert "bucket-secret-value" not in msg
    assert "시작을 멈춥니다" not in msg


def test_explicit_r2_without_keys_with_escape_switch_is_local(env, tmp_path):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    env.setenv("FOMS_ALLOW_LOCAL_STORAGE", "1")
    env.setenv("STORAGE_TYPE", "r2")
    env.setattr(storage_module, "BOTO3_AVAILABLE", True)
    assert _build(tmp_path, env).storage_type == "local"


def test_explicit_r2_without_keys_outside_railway_is_local(env, tmp_path):
    env.setenv("STORAGE_TYPE", "r2")
    env.setattr(storage_module, "BOTO3_AVAILABLE", True)
    assert _build(tmp_path, env).storage_type == "local"


def test_missing_boto3_on_railway_raises(env, tmp_path):
    env.setenv("RAILWAY_SERVICE_NAME", "web")
    _set_r2(env)
    env.setattr(storage_module, "BOTO3_AVAILABLE", False)
    with pytest.raises(RuntimeError) as exc:
        _build(tmp_path, env)
    assert "boto3" in str(exc.value)
    assert "ak-secret-value" not in str(exc.value)


def test_missing_boto3_outside_railway_or_with_escape_switch_is_local(env, tmp_path):
    env.setenv("STORAGE_TYPE", "r2")
    env.setattr(storage_module, "BOTO3_AVAILABLE", False)
    assert _build(tmp_path, env).storage_type == "local"
    env.setenv("RAILWAY_PROJECT_ID", "p")
    env.setenv("FOMS_ALLOW_LOCAL_STORAGE", "1")
    assert _build(tmp_path, env).storage_type == "local"


class _BrokenBoto3:
    @staticmethod
    def client(*_args, **_kwargs):
        raise ValueError("endpoint-secret-value 가 잘못됨")


def test_client_creation_failure_on_railway_raises_without_leaking_detail(env, tmp_path):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    _set_r2(env)
    env.setattr(storage_module, "BOTO3_AVAILABLE", True)
    env.setattr(storage_module, "boto3", _BrokenBoto3, raising=False)
    with pytest.raises(RuntimeError) as exc:
        _build(tmp_path, env)
    assert "ValueError" in str(exc.value)
    assert "endpoint-secret-value" not in str(exc.value)


def test_client_creation_failure_with_escape_switch_is_local(env, tmp_path):
    env.setenv("RAILWAY_ENVIRONMENT", "production")
    env.setenv("FOMS_ALLOW_LOCAL_STORAGE", "1")
    _set_r2(env)
    env.setattr(storage_module, "BOTO3_AVAILABLE", True)
    env.setattr(storage_module, "boto3", _BrokenBoto3, raising=False)
    assert _build(tmp_path, env).storage_type == "local"
