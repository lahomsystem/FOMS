"""release_watch.py · release_rollback.py 의 판정을 가짜 답으로 본다. 진짜 서버에는 아무것도 보내지 않는다."""

from __future__ import annotations

import io
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.harness.guard_policy import classify_command
from tools.ops import railway_api, release_ci, release_rollback, release_rollout, release_watch
from tools.ops.release_common import KST

REPO_ROOT = Path(__file__).resolve().parents[2]
NEW, OLD = "a" * 40, "b" * 40
CUSTOMER = "홍길동 010-1234-5678"
NAMES = tuple(railway_api.TARGETS["staging"].services.values())  # FOMS(web) · worker · FOMS-cron · SIDEFX
MARKS = ("preflight_env", "migrate", "predeploy", "wait_for_schema", "start-check")
SCREEN = '<link href="/static/a.css"><script src="/static/a.js"></script><a href="/help">도움말</a>'


class FakeServer:
    """Railway 와 우리 사이트를 대신해 답한다. 시계도 가짜라 시험이 기다리지 않는다."""

    def __init__(self) -> None:
        self.clock = 1000.0
        self.states = {name: ["SUCCESS"] for name in NAMES}  # 새 배포의 상태. 볼 때마다 다음 것으로 넘어간다
        self.old_web_stays = False
        self.rolled_back = False
        self.serving = NEW  # /healthz 가 알려 주는 커밋
        self.environment = railway_api.TARGETS["staging"].environment
        self.pages: dict[str, list[int]] = {}  # 주소마다 차례로 줄 답. 적지 않은 주소는 늘 200
        self.logs = [f"[{mark}] 끝" for mark in MARKS]
        self.new_logs: list[str] = []  # 새 배포에만 있는 줄
        self.night: list[str] = []
        self.night_image = NEW
        self.gathered: list[dict] = []  # 새벽 견주기가 밤마다 맨 끝에 남긴 줄
        self.settings = {"FOMS": ["FOMS_ORDER_HOLD", "SECRET_KEY"], "FOMS-cron": ["WEB__FOMS_ORDER_HOLD"]}
        self.answers_rollback = True
        self.rollbacks: list[str] = []

    def urlopen(self, request: urllib.request.Request, timeout: float | None = None) -> io.BytesIO:
        if request.full_url == railway_api.GRAPHQL_URL:
            asked = json.loads(request.data)
            found = self._railway(asked["query"], asked["variables"])
            return _reply(200, "application/json", json.dumps({"data": found}))
        path = request.full_url.split(".app", 1)[1]
        left = self.pages.get(path, [200])
        status = left.pop(0) if len(left) > 1 else left[0]
        if status != 200:
            raise urllib.error.HTTPError(request.full_url, status, "", None, None)
        if path == "/healthz":
            return _reply(200, "application/json", json.dumps({"commit": self.serving}))
        if path.endswith(".css"):
            return _reply(200, "text/css", "/* @import 를 쓰지 않는다 */ @import url('b.css');")
        return _reply(200, "text/javascript" if path.endswith(".js") else "text/html", SCREEN)

    def _railway(self, query: str, asked: dict) -> dict:
        if "deploymentRollback" in query:
            self.rollbacks.append(asked["id"])
            if not self.answers_rollback:
                raise TimeoutError
            return {"deploymentRollback": True}
        if "deploymentLogs" in query:
            lines = self.logs + (self.new_logs if NEW in asked["id"] else [])
            return {"deploymentLogs": [_line(text, "") for text in lines]}
        if "environmentLogs" in query:
            if "모음" in asked["filter"]:
                return {"environmentLogs": self.gathered}
            return {"environmentLogs": [_line(text, f"FOMS-cron {self.night_image}") for text in self.night]}
        if "variables(" in query:
            return {"variables": dict.fromkeys(self.settings[asked["service"]], CUSTOMER)}
        if "deployments(" in query:
            name = asked["input"]["serviceId"]
            states = self.states[name]
            state = states.pop(0) if len(states) > 1 else states[0]
            rows = [self._deployment(name, commit, state) for commit in (NEW, OLD)]
            if self.rolled_back:
                rows.insert(0, {**rows[0], "id": "되돌려 생긴 배포", "meta": {"commitHash": OLD, "reason": "rollback"}})
            return {"deployments": {"edges": [{"node": row} for row in rows]}}
        if "deployment(" in query:
            name, commit = asked["id"].split()
            return {"deployment": self._deployment(name, commit, self.states[name][0])}
        return {"project": {"services": {"edges": [{"node": {"id": name, "name": name}} for name in NAMES]}}}

    def _deployment(self, name: str, commit: str, state: str) -> dict:
        if commit == OLD:  # 새 배포가 켜지기 전까지는 앞 배포가 그대로 돈다
            state = "REMOVED" if state == "SUCCESS" and not (self.old_web_stays and name == "FOMS") else "SUCCESS"
        return {"id": f"{name} {commit}", "status": state, "canRollback": True, "createdAt": "2026-12-24T14:01:05.000Z",
                "environmentId": self.environment, "serviceId": name, "meta": {"commitHash": commit}}

    def sleep(self, seconds: float) -> None:
        self.clock += seconds


def _reply(status: int, kind: str, body: str) -> io.BytesIO:
    reply = io.BytesIO(body.encode("utf-8"))
    reply.status, reply.headers = status, {"Content-Type": kind}
    return reply


def _line(text: str, deployment: str) -> dict:
    an_hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    return {"message": text, "timestamp": an_hour_ago, "tags": {"deploymentId": deployment, "deploymentInstanceId": "1"}}


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeServer:
    fake = FakeServer()
    clock = SimpleNamespace(monotonic=lambda: fake.clock, sleep=fake.sleep, strftime=time.strftime)
    monkeypatch.setenv("RAILWAY_TOKEN", "시험용")
    monkeypatch.setattr(urllib.request, "urlopen", fake.urlopen)
    monkeypatch.setattr(railway_api, "RETRY_WAIT_SECONDS", 0)
    monkeypatch.setattr(release_rollout, "time", clock)
    monkeypatch.setattr(release_ci, "time", clock)
    return fake


@pytest.fixture
def saved(tmp_path: Path) -> str:
    """앞 배포를 되돌릴 자리로 적어 둔 파일."""
    path = tmp_path / "before.json"
    path.write_text(json.dumps({name: {"deployment": f"{name} {OLD}"} for name in NAMES}), encoding="utf-8")
    return str(path)


@pytest.mark.parametrize(("states", "expected"), [
    (["QUEUED", "BUILDING", "SUCCESS"], 0),
    (["BUILDING", "FAILED"], 1),
    (["BUILDING"], 4),
])
def test_watch_tells_done_failed_and_out_of_time(server: FakeServer, states: list[str], expected: int) -> None:
    server.states["worker"] = states
    assert release_watch.main(["watch", NEW, "--target", "staging", "--minutes", "5"]) == expected


def test_watch_fails_when_a_page_broke_on_the_way(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.pages["/login"] = [200, 502, 200]
    server.states["FOMS"] = ["BUILDING", "SUCCESS"]
    assert release_watch.main(["--target", "staging", "watch", NEW]) == 1
    assert "나쁨 1번" in capsys.readouterr().out


def test_watch_fails_when_the_site_still_serves_another_commit(server: FakeServer) -> None:
    server.serving = OLD
    assert release_watch.main(["--target", "staging", "watch", NEW]) == 1


def test_watch_keeps_calling_until_the_old_web_has_left(server: FakeServer) -> None:
    server.old_web_stays = True
    assert release_watch.main(["--target", "staging", "watch", NEW]) == 0
    assert server.clock - 1000 >= release_rollout.OLD_WEB_LEAVES_SECONDS


def test_rollback_sends_nothing_without_yes(server: FakeServer, saved: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert release_rollback.main(["--target", "staging", "all", "--points", saved]) == 0
    assert server.rollbacks == []
    assert "아직 아무것도 보내지 않았다" in capsys.readouterr().out


@pytest.mark.parametrize(("answers", "expected"), [(True, 0), (False, 1)])
def test_rollback_sends_once_even_without_an_answer(server: FakeServer, saved: str, answers: bool, expected: int) -> None:
    server.answers_rollback = answers
    server.states["SIDEFX"] = ["FAILED"]  # 새 배포가 실패해 앞 배포가 그대로 돈다. 보낼 것이 없다
    assert release_rollback.main(["--target", "staging", "all", "--points", saved, "--yes"]) == expected
    assert server.rollbacks == [f"{name} {OLD}" for name in NAMES if name != "SIDEFX"]


def test_after_a_rollback_watch_passes_and_nothing_is_sent_again(server: FakeServer, saved: str) -> None:
    """되돌리면 같은 커밋의 새 배포가 생기고, 되돌린 web 의 /healthz 에는 커밋이 비어 있다."""
    server.rolled_back, server.serving = True, ""
    assert release_watch.main(["--target", "staging", "watch", OLD]) == 0
    assert release_rollback.main(["--target", "staging", "all", "--points", saved, "--yes"]) == 0
    assert server.rollbacks == []


def test_rollback_refuses_a_deployment_of_another_server(server: FakeServer, saved: str) -> None:
    server.environment = railway_api.TARGETS["production"].environment
    assert release_rollback.main(["--target", "staging", "web", "--points", saved, "--yes"]) == 1
    assert server.rollbacks == []


def test_logs_show_kinds_but_never_what_they_say(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.logs += [
        f"2026-12-24 23:00:00,123 ERROR [r1] foms.api.orders {CUSTOMER} 저장 실패",
        f"sqlalchemy.exc.DataError: {CUSTOMER}",
        f"[WARN] REDIS_URL {CUSTOMER}",
    ]
    server.night = [f"[nightly] step={CUSTOMER} rc=0", "[nightly] done steps=1 failed=none"]
    assert release_watch.main(["--target", "staging", "check"]) == 0
    assert release_watch.main(["--target", "staging", "night-job"]) == 0
    told = capsys.readouterr().out
    for kind in ("ERROR foms.api.orders 1줄", "Traceback sqlalchemy.exc.DataError 1줄", "WARN REDIS_URL 1줄"):
        assert kind in told
    assert "홍길동" not in told and "1234" not in told


@pytest.mark.parametrize("broken", ["/static/b.css", "/static/new.js"])
def test_check_finds_a_file_that_one_server_does_not_have(server: FakeServer, broken: str) -> None:
    server.pages[broken] = [200, 200, 404, 200] if broken.endswith(".js") else [404]
    assert release_watch.main(["--target", "staging", "check", "--file", "C:/Program Files/Git/static/new.js"]) == 1


def test_check_fails_on_an_error_the_last_deployment_did_not_have(
    server: FakeServer, capsys: pytest.CaptureFixture[str],
) -> None:
    server.new_logs = [f"ValueError: {CUSTOMER}"]
    assert release_watch.main(["--target", "staging", "check"]) == 1
    assert "앞 배포에는 없던 오류: Traceback ValueError" in capsys.readouterr().out


def test_check_fails_when_a_predeploy_step_is_missing(server: FakeServer) -> None:
    server.logs.remove("[start-check] 끝")
    assert release_watch.main(["--target", "staging", "check"]) == 1


def test_check_passes_when_only_the_first_line_was_lost(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.logs.remove("[preflight_env] 끝")
    assert release_watch.main(["--target", "staging", "check"]) == 0
    assert "[preflight_env] 기록만 빠짐" in capsys.readouterr().out


@pytest.mark.parametrize(("lines", "image", "expected"), [
    (["[nightly] done steps=18 failed=none"], NEW, 0),
    (["[nightly] done steps=18 failed=purge_audit_logs"], NEW, 1),
    (["[nightly] step=purge_audit_logs rc=0"], NEW, 1),
    ([], NEW, 1),
    (["[nightly] done steps=18 failed=none"], OLD, 4),
])
def test_night_job(server: FakeServer, lines: list[str], image: str, expected: int) -> None:
    server.night, server.night_image = lines, image
    assert release_watch.main(["--target", "staging", "night-job"]) == expected


def test_night_job_shows_how_the_comparison_went(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.night = ["[nightly] done steps=19 failed=none"]
    shown = [
        "미리 견주기 records: 비교 93 · 다름 2 · 그사이 바뀜 2 · 못 봄 0 · 저장하려 함 1",
        "미리 견주기 history: 비교 90 · 다름 0 · 그사이 바뀜 0 · 못 봄 3 · 저장하려 함 0",
        "미리 견주기 share: 견주지 못함 (StartupReadinessError app_init.py:90 <- gaierror outbound_guard.py:50)",
        _gathered(same="completion", unlike="records"),
    ]
    clean = "미리 견주기 completion: 비교 10 · 다름 0 · 그사이 바뀜 2 · 못 봄 0 · 저장하려 함 1"
    server.new_logs = [*shown, clean, f"미리 견주기 flow: 견주지 못함 ({CUSTOMER})", f"미리 견주기 {CUSTOMER}"]
    assert release_watch.main(["--target", "staging", "night-job"]) == 0
    said = capsys.readouterr().out
    assert all(f"  {line}\n" in said for line in shown) and clean not in said
    assert "미리 견주기 flow: 견주지 못함\n" in said and "홍길동" not in said


def _gathered(same: str = "", unlike: str = "", kind: str = "모음", partly: str = "", shut: str = "") -> str:
    return (f"미리 견주기 {kind}: 비교 9 · 같음 1({same}) · 본 만큼 같음 1({partly}) · 열린 것 없음 1({shut})"
            f" · 다름 1({unlike}) · 다 못 봄 0() · 견주지 못함 0()")


def _nights(*said: str | None) -> list[dict]:
    """오늘 새벽부터 하루씩 거슬러 올라가며 남은 줄. None 은 돌지 않은 밤이다."""
    dawn = datetime.now(KST).replace(hour=0, minute=1)
    return [{**_line(text, ""), "timestamp": (dawn - timedelta(days=days)).astimezone(timezone.utc).isoformat()}
            for days, text in enumerate(said) if text][::-1]


def test_night_areas_counts_the_nights_in_a_row(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = _nights(
        _gathered("completion,records,share"), _gathered("completion,records", "share"),
        _gathered("completion", "records"), None, _gathered("completion,records,share"))
    assert release_watch.main(["--target", "staging", "night-areas"]) == 0
    assert capsys.readouterr().out == (
        "밤마다 견준 결과 (staging) · 기록이 있는 밤 4번\n"
        "  주소를 모두 본 구역\n"
        "    3밤 내리 같음 1개: completion\n    2밤 내리 같음 1개: records\n    1밤 내리 같음 1개: share\n")


def test_nights_that_saw_only_a_part_are_counted_apart(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = _nights(
        _gathered("completion", partly="files,records"), _gathered(partly="completion,files", unlike="records"), _gathered("files"))
    assert release_watch.main(["--target", "staging", "night-areas"]) == 0
    assert capsys.readouterr().out.split("번\n")[1] == (
        "  주소를 모두 본 구역\n    1밤 내리 같음 1개: completion\n"
        "  그날 몫만 본 구역\n    3밤 내리 같음 1개: files\n    1밤 내리 같음 1개: records\n")


def test_areas_where_nothing_opened_are_told_and_not_counted(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = _nights(_gathered("completion", shut="files,channel_inbound"), _gathered("completion,files"))
    assert release_watch.main(["--target", "staging", "night-areas"]) == 0
    assert capsys.readouterr().out.endswith(
        "    2밤 내리 같음 1개: completion\n  그날 몫만 본 구역\n    0밤 내리 같음 1개: files\n"
        "  지난밤에 열린 주소가 하나도 없어 견준 것이 없는 구역 2개: channel_inbound, files\n")


def test_a_night_without_the_switches_breaks_the_row(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = _nights(_gathered("completion"), _gathered("completion", kind="모음(스위치 없이)"), _gathered("completion"))
    assert release_watch.main(["--target", "staging", "night-areas"]) == 0
    assert capsys.readouterr().out.endswith("  1밤 내리 같음 1개: completion\n")


def test_a_night_that_ran_twice_must_be_clean_both_times(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = [*_nights(None, _gathered("completion,records")), *_nights(_gathered("completion,records")),
                       *_nights(_gathered("completion", "records"))]
    assert release_watch.main(["--target", "staging", "night-areas"]) == 0
    assert capsys.readouterr().out.endswith(
        "    2밤 내리 같음 1개: completion\n  그날 몫만 본 구역\n    0밤 내리 같음 1개: records\n")


def test_night_areas_tells_which_switches_the_night_did_not_know(server: FakeServer, capsys: pytest.CaptureFixture[str]) -> None:
    server.gathered = _nights(_gathered("completion"))
    server.settings["FOMS"] += ["FOMS_NEW_THING", "FOMS_SHARED_KEY"]
    assert release_watch.main(["--target", "staging", "night-areas"]) == 1
    said = capsys.readouterr().out
    assert "1밤 내리 같음 1개: completion\n실패: 웹 서버의 스위치 1개를 새벽 작업이 모른다: FOMS_NEW_THING\n" in said
    assert CUSTOMER not in said


def test_night_areas_fails_without_last_night(server: FakeServer) -> None:
    assert release_watch.main(["--target", "staging", "night-areas"]) == 1
    server.gathered = _nights(None, None, _gathered("completion"))
    assert release_watch.main(["--target", "staging", "night-areas"]) == 1


@pytest.mark.parametrize(("conclusions", "expected"), [
    (["success"] * 4, 0),
    (["success"] * 3 + ["cancelled"], 1),
    (["success"] * 3, 4),
    (["success"] * 3 + [""], 4),
])
def test_ci(server: FakeServer, monkeypatch: pytest.MonkeyPatch, conclusions: list[str], expected: int) -> None:
    checks = [
        {"databaseId": 1, "workflowName": "CI", "status": "completed" if said else "in_progress", "conclusion": said}
        for said in conclusions
    ]
    monkeypatch.setattr(release_ci, "gh_ready", lambda: (True, ""))
    monkeypatch.setattr(release_ci, "run_gh", lambda _args: (0, json.dumps(checks), ""))
    assert release_watch.main(["--target", "staging", "ci", NEW]) == expected


def test_target_must_be_written() -> None:
    with pytest.raises(SystemExit) as stopped:
        release_watch.main(["night-job"])
    assert stopped.value.code == 2


@pytest.mark.parametrize(("expected", "command"), [
    ("ask", "python tools/ops/release_rollback.py --target production all"),
    ("ask", "python tools/ops/railway_service_settings.py --target production"),
    ("allow", f"python tools/ops/release_watch.py watch {NEW} --target production"),
])
def test_guard_asks_before_the_server_changes(expected: str, command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(REPO_ROOT)
    assert classify_command(command, project_root=str(REPO_ROOT))[0] == expected
