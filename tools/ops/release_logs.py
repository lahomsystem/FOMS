"""배포 로그로 확인하는 네 가지: 배포 직전 검사 · 새로 생긴 오류 · 밤 작업 · 밤마다 견준 결과.

로그에는 고객 이름이나 전화번호가 섞일 수 있다. 그래서 내용은 어디에도 출력하지 않고 앞머리 표시 · 시각 · 종류 · 줄 수만 보여 준다.
새벽 견주기의 결과는 수만 적힌 줄이라 그대로 보여 준다(tools/cron/compare_areas.py).
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from itertools import count

from tools.cron.compare_areas import SWITCH, WEB_PREFIX
from tools.ops.railway_api import LIVE, TARGETS, commit_of, deployment, graphql
from tools.ops.release_common import KST, TRIES, Service, korean_time, list_services, recent

#: 배포 직전 검사가 차례로 남기는 앞머리(predeploy.sh). web 은 마이그레이션을 하고, 나머지는 그것을 기다렸다가 켜 본다.
#: 한 단계가 실패하면 거기서 멈추므로 마지막 줄이 있으면 앞 단계도 통과한 것이다.
_WEB_MARKS = ("[preflight_env]", "[predeploy]", "[migrate]")
_OTHER_MARKS = ("[preflight_env]", "[wait_for_schema]", "[start-check]")
#: Railway 는 대소문자를 가리지 않고 넉넉하게 걸러 준다. 받은 줄은 kind_of 로 다시 고른다.
_SUSPECT = "ERROR OR CRITICAL OR Traceback OR WARN OR Exception OR Timeout"
_NOT_A_WARNING = ("Traceback", "CRITICAL", "ERROR")
_MOST_LINES = 1000
#: 밤 작업은 하루에 한 번 돌고 단계마다 한 줄씩 남긴다. 한 단계는 길어야 20분이다(tools/cron/nightly.py).
_NIGHTLY_LINES = 40
_ONE_NIGHT = timedelta(hours=25)
_LONGEST_SILENCE = timedelta(minutes=30)

_LEVEL = re.compile(r"\b(?:Traceback|CRITICAL|ERROR|WARNING|WARN)\b", re.ASCII)
_APP_LINE = re.compile(r"\d{4}-\S+ \S+ [A-Z]+ \[[^\]]*\] ([\w.]+)", re.ASCII)  # 날짜 시각 수준 [요청 번호] 모듈 이름
_SETTING_NAME = re.compile(r"\b[A-Z]+(?:_[A-Z]+)+\b", re.ASCII)
_ERROR_NAME = re.compile(r"\b[A-Z][A-Za-z]+(?:Error|Exception|Timeout|Warning)\b", re.ASCII)
_RAISED = re.compile(r"(?:\w+\.)*[A-Z]\w*(?:Error|Exception|Timeout|Exit)(?=:|$)", re.ASCII)
_NIGHT_DONE = re.compile(r"\[nightly\] done steps=(\d+) failed=([\w,]+)", re.ASCII)
#: 새벽 견주기가 멈춘 까닭 하나. 오류의 종류와 파일의 줄뿐이다.
_REASON = r"[A-Za-z]\w*(?: \w+\.py:\d+)?"
#: 새벽 견주기가 구역마다 남기는 줄. 꼴이 조금이라도 다르면 보여 주지 않는다.
_COMPARED = re.compile(
    r"미리 견주기 [a-z_]+: (?:비교 \d+ · 다름 \d+ · 그사이 바뀜 \d+ · 못 봄 \d+ · 저장하려 함 \d+"
    rf"|견주지 못함(?: \({_REASON}(?: <- {_REASON})*\))?)", re.ASCII)
#: 다른 것도 못 본 것도 없는 구역의 줄. 구역이 일흔 개가 넘어, 이런 구역은 맨 끝의 모음으로만 보여 준다.
_CLEAN = re.compile(r" · 다름 0 · .* · 못 봄 0 · ", re.ASCII)
#: 새벽 견주기가 맨 끝에 남기는 줄의 한 칸. 결과와 구역의 수, 구역의 이름이다.
_KIND = re.compile(r" · (같음|본 만큼 같음|열린 것 없음|다름|다 못 봄|견주지 못함) \d+\(([a-z_,]*)\)", re.ASCII)
#: 그 줄. 첫 괄호가 있으면 웹 서버의 스위치를 받지 못한 밤이다.
_GATHERED = re.compile(rf"미리 견주기 모음(\(스위치 없이\))?: 비교 \d+(?:{_KIND.pattern})+", re.ASCII)
_MOST_NIGHTS = 60

_LOGS = """
query($id: String!, $filter: String, $limit: Int) { deploymentLogs(deploymentId: $id, filter: $filter, limit: $limit) {
  message timestamp tags { deploymentInstanceId } } }
"""
_NIGHTLY = """
query($environment: String!, $filter: String, $now: String, $count: Int) { environmentLogs(
  environmentId: $environment, filter: $filter, anchorDate: $now, beforeLimit: $count) {
  message timestamp tags { deploymentId deploymentInstanceId } } }
"""
_SETTINGS = """
query($project: String!, $environment: String!, $service: String!) {
  variables(projectId: $project, environmentId: $environment, serviceId: $service, unrendered: true) }
"""


def check_logs(target: str) -> bool:
    """배포 직전 검사가 네 서비스에서 모두 돌았고 새로 생긴 오류가 없으면 참."""
    ran = {service: _ran(target, service) for service in list_services(target)}
    print("배포 직전 검사")
    checked = [_check_predeploy(service, rows) for service, rows in ran.items()]
    print("오류와 경고 (종류마다 몇 줄인지)")
    # 밤 작업은 하루에 한 번만 돌아서 night-job 으로 따로 본다.
    clean = [_compare_errors(service, rows) for service, rows in ran.items() if service.key != "cron"]
    return all(checked) and all(clean)


def night_job(target: str) -> int:
    """마지막 밤 작업이 지금 버전으로 끝났는지 본다. 끝났으면 0, 문제가 있으면 1, 지금 버전으로는 아직이면 4."""
    cron = next(service for service in list_services(target) if service.key == "cron")
    lines = _last_night(target, cron)
    print(f"밤 작업 ({target})")
    if not lines:
        print("실패: 지난 25시간 안에 돌지 않았다.")
        return 1
    place = lines[-1]["tags"]
    ran = commit_of(deployment(place["deploymentId"], tries=TRIES))
    now = "".join(commit_of(row) for row in _ran(target, cron)[:1])
    first, last = (korean_time(line["timestamp"]) for line in (lines[0], lines[-1]))
    print(f"  {first:%m-%d %H:%M} ~ {last:%H:%M} · 돈 버전 {ran[:9]} · 지금 버전 {now[:9] or '없음'}")
    print(f"  오류와 경고: {_told(_count_kinds(_that_night(place, _SUSPECT)))}")
    for line in _that_night(place, '"미리 견주기"'):
        told = _GATHERED.match(said := line["message"].strip()) or _COMPARED.match(said)
        if told and not _CLEAN.search(told[0]):
            print(f"  {told[0]}")
    return _judge_night(lines, is_current=ran == now)


def night_areas(target: str) -> int:
    """구역마다 며칠 밤 내리 똑같았는지 센다. 구역을 켤지 정할 때 본다. 지난밤에 견준 기록이 없거나 모르는 스위치가 있으면 1.

    다른 것이나 못 본 것이 있던 밤, 견주지 못한 밤, 웹 서버의 스위치를 받지 못한 밤에서 끊긴다.
    그 밤 몫만 보는 구역은 따로 적는다. 구역을 켜는 근거는 주소를 모두 본 밤뿐이다.
    """
    services = {service.key: service for service in list_services(target)}
    cron = services["cron"]
    whole: dict[date, set[str]] = {}
    seen: dict[date, set[str]] = {}
    shut: dict[date, set[str]] = {}
    for line in _from_cron(target, cron, '"미리 견주기 모음"', _MOST_NIGHTS):
        found, day = _GATHERED.match(line["message"].strip()), korean_time(line["timestamp"]).date()
        kinds = {kind: set(filter(None, areas.split(","))) for kind, areas in _KIND.findall(found[0])} if found and not found[1] else {}
        wholly = kinds.get("같음", set())
        for nights, same in ((whole, wholly), (seen, wholly | kinds.get("본 만큼 같음", set())), (shut, kinds.get("열린 것 없음", set()))):
            nights[day] = nights.get(day, same) & same  # 하룻밤에 두 번 돌았으면 두 번 다 같아야 한다
    print(f"밤마다 견준 결과 ({target}) · 기록이 있는 밤 {len(seen)}번")
    today = datetime.now(KST).date()
    last = today if today in seen else today - timedelta(days=1)  # 새벽 2시 전에는 어제가 마지막 밤이다
    if last not in seen:
        print("실패: 지난밤에 견준 기록이 없다.")
        return 1
    ready = {area: row for area, row in _in_a_row(whole, last).items() if row}
    _tell_rows("주소를 모두 본 구역", ready)
    _tell_rows("그날 몫만 본 구역", {area: row for area, row in _in_a_row(seen, last).items() if area not in ready})
    if shut[last]:
        print(f"  지난밤에 열린 주소가 하나도 없어 견준 것이 없는 구역 {len(shut[last])}개: {', '.join(sorted(shut[last]))}")
    unknown = _not_handed_over(target, services)
    if unknown:
        print(f"실패: 웹 서버의 스위치 {len(unknown)}개를 새벽 작업이 모른다: {', '.join(unknown)}\n"
              f"  이 스위치로 달라지는 화면은 견주지 못했다. {cron.name} 에 {WEB_PREFIX}<이름> 을 이어 준 뒤의 밤부터 센다.")
    return int(bool(unknown))


def _in_a_row(nights: dict[date, set[str]], last: date) -> dict[str, int]:
    """구역마다 `last` 부터 거슬러 며칠 밤 내리 들어 있는지."""
    return {area: next(row for row in count() if area not in nights.get(last - timedelta(days=row), ()))
            for area in sorted(set().union(*nights.values()))}


def _tell_rows(said: str, rows: dict[str, int]) -> None:
    if rows:
        print(f"  {said}")
    for row in sorted(set(rows.values()), reverse=True):
        areas = [area for area, its in rows.items() if its == row]
        print(f"    {row}밤 내리 같음 {len(areas)}개: {', '.join(areas)}")


def _not_handed_over(target: str, services: dict[str, Service]) -> list[str]:
    """웹 서버에는 있는데 새벽 견주기에 넘기지 않은 기능 스위치의 이름. 값은 어디에도 남기지 않는다."""
    project, environment, _names = TARGETS[target]
    web, cron = (graphql(_SETTINGS, {"project": project, "environment": environment, "service": services[key].id},
                         tries=TRIES)["variables"] for key in ("web", "cron"))
    return sorted(name for name in web if SWITCH.fullmatch(name) and WEB_PREFIX + name not in cron)


def _that_night(place: dict, wanted: str) -> list[dict]:
    """그 밤 작업이 남긴 로그에서 ``wanted`` 에 걸리는 줄."""
    return [line for line in _logs(place["deploymentId"], wanted)
            if line["tags"]["deploymentInstanceId"] == place["deploymentInstanceId"]]


def kind_of(message: str) -> str:
    """로그 한 줄의 종류. 수준과, 코드에서 쓰는 이름만 남긴다. 오류도 경고도 아니면 빈 문자열."""
    raised, level, name = _RAISED.match(message), _LEVEL.search(message), _ERROR_NAME.search(message)
    if raised:
        return f"Traceback {raised[0]}"
    if not level:
        return name[0] if name else ""
    app_line, setting = _APP_LINE.match(message), _SETTING_NAME.search(message)
    place = app_line[1] if app_line else setting[0] if setting else ""
    return " ".join(filter(None, (level[0], place, name[0] if name else "")))


def _ran(target: str, service: Service) -> list[dict]:
    """지금 돌고 있는 배포와 그 앞에 돌던 배포. 돌고 있는 것이 없으면 빈 목록."""
    rows = [row for row in recent(target, service, 20) if row["status"] in LIVE or row["status"] == "REMOVED"]
    while rows and rows[0]["status"] not in LIVE:
        rows.pop(0)
    return rows[:2]


def _logs(number: str, wanted: str) -> list[dict]:
    """그 배포의 로그에서 ``wanted`` 에 걸리는 줄. 오래된 것부터."""
    return graphql(_LOGS, {"id": number, "filter": wanted, "limit": _MOST_LINES}, tries=TRIES)["deploymentLogs"]


def _check_predeploy(service: Service, rows: list[dict]) -> bool:
    if not rows:
        print(f"  {service.name:<10} 돌고 있는 배포가 없다")
        return False
    marks = _WEB_MARKS if service.key == "web" else _OTHER_MARKS
    seen: dict[str, str] = {}
    for line in _logs(rows[0]["id"], " OR ".join(f'"{mark}"' for mark in marks)):
        for mark in marks:
            if line["message"].lstrip().startswith(mark):
                seen[mark] = f"{korean_time(line['timestamp']):%H:%M:%S}"
    passed = marks[-1] in seen
    # 컨테이너가 막 떴을 때의 첫 줄을 Railway 가 가끔 놓친다.
    missing = "기록만 빠짐" if passed else "없음"
    told = " · ".join(f"{mark} {seen.get(mark, missing)}" for mark in marks)
    print(f"  {service.name:<10} {commit_of(rows[0])[:9]}  {told}")
    return passed


def _compare_errors(service: Service, rows: list[dict]) -> bool:
    """새 배포와 앞 배포를 나란히 보여 준다. 새 배포에서 처음 나온 오류가 있으면 거짓."""
    logs = [_logs(row["id"], _SUSPECT) for row in rows]
    counts = [_count_kinds(lines) for lines in logs]
    for label, row, kinds in zip(("새 배포", "앞 배포"), rows, counts):
        deployed = f"{korean_time(row['createdAt']):%m-%d %H:%M}"
        print(f"  {service.name:<10} {label} {commit_of(row)[:9]} ({deployed})  {_told(kinds)}")
    if len(counts) < 2:
        return bool(counts)
    fresh = [kind for kind in counts[0] if kind not in counts[1] and kind.startswith(_NOT_A_WARNING)]
    for kind in fresh:
        first = next(line["timestamp"] for line in logs[0] if kind_of(line["message"].strip()) == kind)
        print(f"    앞 배포에는 없던 오류: {kind} ({korean_time(first):%H:%M:%S} 에 처음). 내용은 Railway 로그에서 본다.")
    return not fresh


def _count_kinds(lines: list[dict]) -> Counter[str]:
    return Counter(kind for line in lines if (kind := kind_of(line["message"].strip())))


def _told(kinds: Counter[str]) -> str:
    return " · ".join(f"{kind} {times}줄" for kind, times in kinds.most_common()) or "없음"


def _last_night(target: str, cron: Service) -> list[dict]:
    """가장 최근 밤 작업이 남긴 줄. 그 뒤로 배포가 여러 번 바뀌었어도 찾는다. 하루가 지났으면 빈 목록."""
    lines = _from_cron(target, cron, '"[nightly]"', _NIGHTLY_LINES)
    if not lines or datetime.now(timezone.utc) - korean_time(lines[-1]["timestamp"]) > _ONE_NIGHT:
        return []
    return [line for line in lines if line["tags"] == lines[-1]["tags"]]


def _from_cron(target: str, cron: Service, wanted: str, most: int) -> list[dict]:
    """밤 작업 서비스가 남긴 줄에서 ``wanted`` 에 걸리는 것을 뒤에서부터 ``most`` 줄까지. 배포가 바뀌었어도 이어서 본다."""
    return graphql(_NIGHTLY, {
        "environment": TARGETS[target].environment, "filter": f"@service:{cron.id} {wanted}",
        "now": datetime.now(timezone.utc).isoformat(), "count": most,
    }, tries=TRIES)["environmentLogs"]


def _judge_night(lines: list[dict], is_current: bool) -> int:
    """밤 작업이 어떻게 끝났는지 알려 주고 종료 코드를 정한다."""
    done = next((found for line in lines if (found := _NIGHT_DONE.search(line["message"]))), None)
    if any("schema not ready" in line["message"] for line in lines):
        print("실패: 데이터베이스가 새 버전으로 바뀌지 않아 한 단계도 돌지 않았다.")
        return 1
    if done is None:
        finished = sum(" rc=" in line["message"] for line in lines)
        stopped = datetime.now(timezone.utc) - korean_time(lines[-1]["timestamp"]) > _LONGEST_SILENCE
        print(f"실패: 단계 {finished}개를 마친 뒤 멈췄다." if stopped else f"아직 도는 중이다. 단계 {finished}개를 마쳤다.")
        return 1 if stopped else 4
    if done[2] != "none":
        print(f"실패: 단계 {done[1]}개 가운데 실패한 단계가 있다 — {done[2]}")
        return 1
    if not is_current:
        print(f"단계 {done[1]}개를 모두 마쳤지만 옛 버전으로 돌았다. 지금 버전은 새벽 2시가 지난 뒤에 다시 확인한다.")
        return 4
    print(f"성공: 지금 버전으로 단계 {done[1]}개를 모두 마쳤다.")
    return 0
