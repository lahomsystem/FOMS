"""Railway 서비스 설정 비교 도구가 다른 값과 남은 설정 파일을 실제로 잡는지 본다."""

from __future__ import annotations

from copy import deepcopy

import pytest

from tools.ops import railway_service_settings as rss


def _instance(service: str) -> dict:
    deploy = deepcopy(rss.SETTINGS[service])
    return {**deploy, "railwayConfigFile": None,
            "latestDeployment": {"status": "SUCCESS", "meta": {"serviceManifest": {"deploy": deepcopy(deploy)}}}}


@pytest.mark.parametrize("service", sorted(rss.SETTINGS))
def test_same_settings_pass(service: str) -> None:
    assert rss.report(service, _instance(service))


def test_missing_setting_wrong_applied_value_and_leftover_file_fail() -> None:
    missing = _instance("web")
    missing["preDeployCommand"] = None
    applied = _instance("web")
    applied["latestDeployment"]["meta"]["serviceManifest"]["deploy"]["drainingSeconds"] = None
    config_path = _instance("cron")
    config_path["railwayConfigFile"] = "railway-cron.toml"
    from_file = _instance("web")
    from_file["latestDeployment"]["meta"]["fileServiceManifest"] = {"deploy": {"drainingSeconds": 70}}
    assert not rss.report("web", missing)
    assert not rss.report("web", applied)
    assert not rss.report("cron", config_path)
    assert not rss.report("web", from_file)


def test_view_mode_never_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    """--apply 가 없으면 mutation 을 보내지 않고, 있으면 다른 칸만 보낸다."""
    project, environment, names = rss.TARGETS["staging"]
    instances = {service: {**_instance(service), "environmentId": environment} for service in names}
    instances["web"]["drainingSeconds"] = None
    sent: list[dict] = []

    def fake(query: str, variables: dict) -> dict:
        if "mutation" in query:
            sent.append(variables)
            instances["web"].update(variables["input"])
            return {}
        assert variables == {"project": project}
        edges = [{"node": {"id": f"id-{service}", "name": name,
                           "serviceInstances": {"edges": [{"node": instances[service]}]}}}
                 for service, name in names.items()]
        return {"project": {"services": {"edges": edges}}}

    monkeypatch.setattr(rss, "_graphql", fake)
    assert rss.main(["--target", "staging"]) == 1 and sent == []
    assert rss.main(["--target", "staging", "--apply"]) == 0
    assert sent == [{"service": "id-web", "environment": environment, "input": {"drainingSeconds": 70}}]
