"""wait_for_schema · preflight_env 단위 시험 (DB 없이)."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "ops"))

import preflight_env as pf  # noqa: E402
import wait_for_schema as ws  # noqa: E402

HEAD = "h2"
KNOWN = {"h0", "h1", "h2"}


class _Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def _run(reads, timeout=30, report=None):
    clock = _Clock()
    it = iter(reads)

    def read():
        v = next(it)
        if isinstance(v, Exception):
            raise v
        return v

    ok = ws.wait_for_schema(timeout, read_version=read, code_head=HEAD, known=KNOWN,
                            sleep=clock.sleep, clock=clock.now, report=report or (lambda m: None))
    return ok, clock.t


def test_same_version_passes_immediately():
    assert _run(["h2"]) == (True, 0.0)


def test_behind_waits_then_passes():
    ok, t = _run(["h0", "h1", "h2"])
    assert ok and t == 6.0


def test_ahead_unknown_version_warns_and_passes(capsys):
    ok, _ = _run(["zz_future"])
    assert ok
    assert "모르는 번호" in capsys.readouterr().out


def test_timeout_exceeded_fails_prints_versions_and_reports(capsys):
    reported = []
    ok, _ = _run(["h0"] * 50, timeout=9, report=reported.append)
    out = capsys.readouterr().out
    assert not ok and "h0" in out and HEAD in out
    assert len(reported) == 1 and "h0" in reported[0] and HEAD in reported[0]


def test_reaching_head_does_not_report():
    reported = []
    assert _run(["h0", "h2"], report=reported.append)[0] and reported == []


def test_report_timeout_is_silent_without_sentry_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    ws.report_timeout("x")  # DSN 이 없으면 아무것도 불러오지 않고 지나간다


def test_connection_error_retries():
    ok, _ = _run([RuntimeError("boom"), RuntimeError("boom"), "h2"])
    assert ok


def test_zero_timeout_passes_without_reading():
    assert ws.wait_for_schema(0, read_version=lambda: 1 / 0) is True


def test_real_code_head_is_single_revision():
    assert ws.get_code_head() in ws.known_revisions()


def test_default_timeout_covers_web_worst_case():
    # 잠금 600 + 쉬는 5+10+20+30+30 + 실행 상한 120 x 6 = 1415초보다 넉넉해야 한다
    assert ws.DEFAULT_TIMEOUT >= 1415 + 600


def test_main_timeout_argument(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@127.0.0.1/db")
    monkeypatch.setattr(ws, "wait_for_schema", lambda t: t == 600.0)
    assert ws.main(["--timeout", "600"]) == 0


def test_main_env_default(monkeypatch):
    seen = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@127.0.0.1/db")
    monkeypatch.setattr(ws, "wait_for_schema", lambda t: seen.append(t) or False)
    monkeypatch.setenv("FOMS_SCHEMA_WAIT_SECONDS", "42")
    assert ws.main([]) == 1 and seen == [42.0]
    monkeypatch.delenv("FOMS_SCHEMA_WAIT_SECONDS")
    assert ws.main([]) == 1 and seen == [42.0, float(ws.DEFAULT_TIMEOUT)]


def test_main_non_numeric_env_fails_at_once(monkeypatch, capsys):
    seen = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@127.0.0.1/db")
    monkeypatch.setattr(ws, "wait_for_schema", lambda t: seen.append(t) or True)
    monkeypatch.setenv("FOMS_SCHEMA_WAIT_SECONDS", "15m")
    assert ws.main([]) == 1 and seen == []
    assert "숫자가 아니다" in capsys.readouterr().out


def test_main_missing_database_url_fails_at_once(monkeypatch):
    seen = []
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(ws, "wait_for_schema", lambda t: seen.append(t) or True)
    assert ws.main(["--timeout", "600"]) == 1 and seen == []
    assert ws.main(["--timeout", "0"]) == 0  # 끄는 스위치(0)는 DB 를 읽지 않으니 그대로 통과


def _full_env(service):
    env = {"RAILWAY_ENVIRONMENT": "production"}
    for k in pf.REQUIRED_BY_SERVICE[service]:
        env[k] = "secret-value-xyz"
    env["R2_ENDPOINT"] = "secret-value-xyz"
    return env


def test_preflight_outside_railway_passes():
    assert pf.main(["web"], env={}) == 0


def test_preflight_full_env_passes():
    for svc in pf.REQUIRED_BY_SERVICE:
        assert pf.main([svc], env=_full_env(svc)) == 0


def test_preflight_missing_keys_by_service(capsys):
    env = _full_env("web")
    del env["CHANNEL_GROUP_AS"]
    assert pf.main(["web"], env=env) == 1
    assert "CHANNEL_GROUP_AS" in capsys.readouterr().out
    # sidefx 는 채널톡 방 여섯 개를 요구하지 않는다(긴급방 키만 요구)
    env["CHANNEL_GROUP_URGENT_MEASURE"] = "room"
    assert pf.main(["sidefx"], env=env) == 0
    env2 = _full_env("cron")
    del env2["FOMS_BASE_URL"]
    assert pf.main(["cron"], env=env2) == 1


def test_preflight_r2_account_id_replaces_endpoint():
    env = _full_env("worker")
    del env["R2_ENDPOINT"]
    assert pf.main(["worker"], env=env) == 1
    env["R2_ACCOUNT_ID"] = "acct"
    assert pf.main(["worker"], env=env) == 0


def test_preflight_never_prints_values(capsys):
    env = _full_env("web")
    del env["R2_BUCKET_NAME"]
    pf.main(["web"], env=env)
    assert "secret-value-xyz" not in capsys.readouterr().out


def test_urgent_room_key_is_required_only_for_sidefx(capsys):
    key = "CHANNEL_GROUP_URGENT_MEASURE"
    assert key not in pf.REQUIRED_BY_SERVICE["web"] and key not in pf.REQUIRED_BY_SERVICE["worker"]
    for svc in ("web", "worker"):
        env = _full_env(svc)
        assert pf.main([svc], env=env) == 0  # 이 키가 없어도 web · worker 는 통과
    env = _full_env("sidefx")
    assert pf.main(["sidefx"], env=env) == 0
    del env[key]
    assert pf.main(["sidefx"], env=env) == 1
    assert key in capsys.readouterr().out


def test_sidefx_urgent_room_empty_value_means_deliberately_off():
    env = _full_env("sidefx")
    env["CHANNEL_GROUP_URGENT_MEASURE"] = ""
    assert pf.main(["sidefx"], env=env) == 0
    env["CHANNEL_GROUP_URGENT_MEASURE"] = "   "
    assert pf.main(["sidefx"], env=env) == 0
    # 다른 필수 키는 여전히 빈 값을 허용하지 않는다
    env["R2_BUCKET_NAME"] = ""
    assert pf.main(["sidefx"], env=env) == 1


def test_preflight_railway_detection_matches_storage_adapter():
    from foms.services.railway_env import is_railway

    for k in ("RAILWAY_ENVIRONMENT", "RAILWAY_SERVICE_NAME", "RAILWAY_PROJECT_ID"):
        env = {k: "x"}
        assert is_railway(env)
        assert pf.main(["web"], env=env) == 1  # Railway 로 보고 검사해 빠진 키로 실패
    assert not is_railway({})
