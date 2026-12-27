"""옛 화면과 새 화면을 견주는 도구들(tools/qa/)의 셈을 본다. GitHub 와 브라우저는 부르지 않는다.

표(tools/qa/profiles/)에 적은 파일과 묶음이 정말 있는지, 견주기 결과를 옳게 읽는지, 손님 이름을 가리는지가 여기서 드러난다.
"""
from __future__ import annotations

import importlib
import shlex
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from sqlalchemy import create_engine, text

from foms.platform.area_switch import SETTING_KEY
from foms.services.common.erp_navigation_contract import ERP_FRAGMENT_READY_PATHS
from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun, ScreenRun, area_names, profile_of
from tools.qa.area_tests import LISTS, environments, listed
from tools.qa.before_after import read_list
from tools.qa.behave.tab import merged_reads, request_line, request_lines
from tools.qa.compare_area import chosen, jobs, judge, run_here
from tools.qa.compare_server import SQL_HEADER, SWITCH_KEY, SqlCounter
from tools.qa.fixture_browser import AreaSwitch, chosen_mode, shows_new_code
from tools.qa.leaving import GO, entering_scenes, go_by_shell, leaving_scenes, through_scenes
from tools.qa.page_steps import click, fill, go, key, narrow
from tools.qa.page_text import Screen, read, rounded
from tools.qa.remote_run.run import NEVER_RAN, Job, exit_code, is_working_folder
from tools.qa.same_actions import STOPPED, Record, differences, verdict
from tools.qa.same_styles import Scene, compare_scene
from tools.qa.side_by_side import differ
from tools.qa.wrong_copies import read_report
from tools.qa.states import STATES
from tools.qa.wrong_copies import verdict as wrong_verdict
from tools.qa.wrong_list import Wrong, wrongs_in

QA = Path(__file__).resolve().parents[2] / "tools/qa"

# 구역 표


@pytest.mark.parametrize("area", area_names())
def test_everything_the_table_names_is_there(area):
    profile = profile_of(area)
    assert (QA.parents[1] / "foms/areas" / area).is_dir()
    assert (QA / "fixtures" / f"{profile.fixture}.py").is_file()
    assert all((QA / "urls" / run.urls).is_file() for run in (*profile.api, *profile.screens))
    assert listed(read_list(str(LISTS / profile.tests)))


@pytest.mark.parametrize("area", area_names())
def test_every_group_of_scenes_is_run_by_the_table(area):
    """장면을 만들어 놓고 표에 적지 않거나, 표에 적은 이름이 틀리면 그 장면은 아무도 돌리지 않는다."""
    runs = profile_of(area).behave
    for script in {run.script for run in runs}:
        scenes = importlib.import_module(f"tools.qa.behave.{script}").RUNS
        names = [(name,) for run in runs if run.script == script for name in run.only] or [()]
        assert [shape for shape in names if not any(scene.chosen(shape) for scene in scenes)] == []
        assert [scene.name for scene in scenes if not any(scene.chosen(shape) for shape in names)] == []


def test_an_unknown_area_says_what_is_there():
    with pytest.raises(LookupError, match=", ".join(area_names())):
        profile_of("no_such_area")


# 견주기를 GitHub 로 보내는 명령

MADE_UP = AreaProfile(
    page="/erp/made-up", root=".made-up", fixture="made_up", tests="made_up.txt",
    api=(ApiRun("read-phone", "made_up_read.txt", phone=True), ApiRun("read-pg", "made_up_read.txt", pg=True)),
    screens=(ScreenRun("desk", "made_up_pc.txt", ("pc", "tablet")),),
    behave=(BehaveRun("pc", "made_up", ("pc_search", "pc_days")), BehaveRun("photo", "made_up_photo")),
)


def test_each_comparison_becomes_a_command():
    work = jobs("made_up", MADE_UP)
    phone, desk, scenes = work["api-read-phone"], work["screens-desk-tablet"], work["behave-pc"]
    assert "--phone" in phone.command and not phone.pg
    assert work["api-read-pg"].pg and "--db pg" in work["api-read-pg"].command
    assert "--sizes tablet" in desk.command and "tools/qa/urls/made_up_pc.txt" in desk.command
    assert "same_actions.py made_up " in scenes.command and "--only pc_search,pc_days" in scenes.command
    assert all("--new-env FOMS_NEW_AREAS=made_up --must-run foms/areas/made_up" in job.command for job in work.values())


def test_a_screen_run_can_choose_its_data_and_leave_a_part_out():
    late = ScreenRun("late", "made_up_home.txt", ("pc",), env=("FOMS_FIXTURE_BEAT=late",), without=("#tabs", ".tab-body > p"))
    job = jobs("made_up", replace(MADE_UP, screens=(late,)))["screens-late-pc"]
    assert job.env == ("FOMS_FIXTURE_BEAT=late",)
    assert shlex.split(job.command)[-4:] == ["--without", "#tabs", "--without", ".tab-body > p"]


# 구역 화면을 떠난 뒤


@pytest.mark.parametrize("size", ["pc", "tablet", "phone"])
def test_a_screen_the_shell_swaps_is_also_watched_after_leaving(size):
    """셸 목록에 있는 화면은 표에 적지 않아도 떠난 뒤를 본다. 목록에 없는 화면은 떠나면 새 문서가 열려 볼 것이 없다."""
    work = jobs("made_up", replace(MADE_UP, page="/erp/history/"))
    assert "--leave /erp/history/" in work[f"screens-leave-{size}"].command and f"--sizes {size}" in work[f"screens-leave-{size}"].command
    assert jobs("completion", profile_of("completion"))[f"screens-leave-{size}"].env == ("FOMS_FIXTURE_WHOLE_RECORDS=1",)
    assert not [name for name in jobs("settlement", profile_of("settlement")) if "leave" in name]


def test_what_the_new_screen_dropped_is_also_left_out_after_leaving():
    """요소 수가 다르면 나머지를 견주지 못한다. 구역 화면에서 뺀 것은 떠난 뒤에도 뺀다."""
    screens = (ScreenRun("one", "made_up_home.txt", without=("#tabs",)), ScreenRun("two", "made_up_home.txt", without=("#tabs", "#chain")))
    words = shlex.split(jobs("made_up", replace(MADE_UP, page="/erp/history/", screens=screens))["screens-leave-pc"].command)
    assert words[-4:] == ["--without", "#chain", "--without", "#tabs"]


def test_what_the_old_screen_left_behind_is_left_out_only_after_leaving():
    work = jobs("made_up", replace(MADE_UP, page="/erp/history/", screens=(ScreenRun("one", "made_up_home.txt"),), left_behind=("#old-window",)))
    assert shlex.split(work["screens-leave-pc"].command)[-2:] == ["--without", "#old-window"]
    assert "#old-window" not in work["screens-one-pc"].command


def test_leaving_goes_to_every_other_tab_and_through_the_screen():
    scenes = leaving_scenes("/erp/completion?week=1")
    direct, through = scenes[:-2], scenes[-2:]
    assert len(direct) == len(set(direct)) == len(ERP_FRAGMENT_READY_PATHS) - 1
    assert all(one.startswith("/erp/completion?week=1 >> 가기:/erp/") and "가기:/erp/completion" not in one for one in direct)
    assert through == ["/erp/dashboard >> 가기:/erp/completion?week=1 >> 가기:/erp/measurement",
                       "/erp/measurement >> 가기:/erp/completion?week=1 >> 가기:/erp/dashboard"]
    assert leaving_scenes("/erp/history") and not leaving_scenes("/erp/settlement")


@pytest.mark.parametrize("size", ["pc", "tablet", "phone"])
def test_a_screen_the_shell_swaps_is_also_watched_after_entering(size):
    """다른 탭의 CSS 가 남은 채로 들어온 구역 화면도 표에 적지 않아도 본다. 떠난 뒤와 같은 것을 빼고 본다."""
    work = jobs("made_up", replace(MADE_UP, page="/erp/history/", left_behind=("#old-window",)))
    leave, enter = (work[f"screens-{way}-{size}"] for way in ("leave", "enter"))
    assert enter.command == leave.command.replace("--leave /erp/history/", "--enter /erp/history/") != leave.command
    assert enter.env == leave.env and enter.name != leave.name
    assert not [name for name in jobs("settlement", profile_of("settlement")) if "enter" in name]


def test_entering_comes_from_every_other_tab_and_back_again():
    scenes = entering_scenes("/erp/completion?week=1")
    others = len(ERP_FRAGMENT_READY_PATHS) - 1
    first, back = scenes[:others], scenes[others:]
    assert len(set(first)) == len(set(back)) == others
    assert all(one.startswith("/erp/") and one.endswith(" >> 가기:/erp/completion?week=1") and one.count(" >> ") == 1 for one in first)
    assert all(one.startswith("/erp/completion?week=1 >> 가기:") and one.endswith(" >> 가기:/erp/completion?week=1") for one in back)
    assert not [one for one in first if one.startswith("/erp/completion")]
    assert entering_scenes("/erp/history") and not entering_scenes("/erp/settlement")


def test_what_must_be_pressed_is_pressed_after_passing_every_other_tab():
    """창이나 펼친 상세에 걸린 CSS 는 들어온 모습만 보아서는 드러나지 않는다."""
    listed = ["/erp/completion", "/erp/completion?week=1 >> .row >> #tab-photo", "@sales /erp/completion >> .row",
              "/erp/completion >> .row >> 가기:/erp/as", "/erp/settlement >> .row"]
    others = [path for path in ERP_FRAGMENT_READY_PATHS if path != "/erp/completion"]
    way = " >> ".join([others[0], *(f"가기:{path}" for path in others[1:])])
    assert through_scenes(listed) == [f"{way} >> 가기:/erp/completion?week=1 >> .row >> #tab-photo"]


def test_only_screens_with_something_to_press_get_the_pressing_lanes():
    work = jobs("completion", profile_of("completion"))
    through = {name: job for name, job in work.items() if name.startswith("screens-through-")}
    assert through and all("--through tools/qa/urls/completion_screens" in job.command for job in through.values())
    assert all("FOMS_FIXTURE_WHOLE_RECORDS=1" in job.env and job.name.startswith("completion-screens-through-") for job in through.values())
    assert not [name for name in jobs("settlement", profile_of("settlement")) if "through" in name]
    pages_only = replace(MADE_UP, page="/erp/history/", screens=(ScreenRun("one", "measure_screens.txt"),))
    assert not [name for name in jobs("made_up", pages_only) if "through" in name]


def test_going_by_the_shell_is_read_from_the_list():
    scene = Scene.parse("@shipper /erp/dashboard >> #open >> 가기:/erp/measurement", "admin", "pc", 1)
    assert (scene.who, scene.clicks, scene.leaves) == ("shipper", ("#open", GO + "/erp/measurement"), True)
    assert Scene.parse("/erp/dashboard >> 가기:/erp/measurement >> #open", "admin", "pc", 1).leaves
    assert not Scene.parse("/erp/dashboard >> #open", "admin", "pc", 1).leaves


class _Opened:
    """링크를 누르자 새 문서가 열린 화면 흉내. 그 문서의 응답 상태와 닿은 주소만 안다."""

    def __init__(self, status, url):
        self.url, self._status = url, status

    def on(self, _name, hear):
        self._hear = hear

    def evaluate(self, _script, _path):
        self._hear(SimpleNamespace(status=self._status, request=SimpleNamespace(is_navigation_request=lambda: True)))

    def wait_for_function(self, _script, timeout):
        return SimpleNamespace(json_value=lambda: "새 문서")


@pytest.mark.parametrize(
    ("status", "url", "stuck"),
    [
        (200, "http://x/erp/as/", ""),
        (500, "http://x/erp/as", "가기:/erp/as?week=1 열리지 않음(500 /erp/as)"),
        (200, "http://x/login", "가기:/erp/as?week=1 열리지 않음(200 /login)"),
    ],
)
def test_an_error_page_is_not_taken_for_the_tab(status, url, stuck):
    assert go_by_shell(_Opened(status, url), "/erp/as?week=1") == (stuck, True)


def _seen(rules=("a { }",), look=1, reopened=(), stuck="", motion=(), odd=""):
    """화면 하나를 읽은 결과. odd 는 그 상태에서만 모양이 다른 상태의 이름."""
    return {"seen": {"rules": list(rules), "els": [["p", look, 0, 0, "글"]]}, "sent": [], "stuck": stuck, "reopened": list(reopened),
            "motion": list(motion), "states": {name: [["p", 2 if name == odd else look, 0, 0, "글"]] for name in STATES}}


@pytest.mark.parametrize(
    ("line", "new", "same", "why"),
    [
        ("/a >> 가기:/b", _seen(rules=("a { }", "b { }")), True, ""),
        ("/a >> #b", _seen(rules=("a { }", "b { }")), False, "CSS 규칙만"),
        ("/a >> 가기:/b", _seen(rules=("a { }", "b { }"), look=2), False, "요소"),
        ("/a >> 가기:/b", _seen(reopened=("/b",)), False, "한쪽만 새 문서"),
        ("/a >> #b", _seen(motion=[[["fade"], [], []]]), False, "움직임"),
        *(("/a >> #b", _seen(odd=name), False, name) for name in STATES),
        ("/a >> 가기:/b", _seen(stuck="가기:/b 가지 않음"), False, "한쪽만 못 누름"),
    ],
)
def test_after_leaving_only_what_is_seen_counts(line, new, same, why):
    """남은 규칙만으로는 다르다고 하지 않고, 요소가 하나라도 달라지면 다르다고 한다."""
    old, scene = _seen(), Scene.parse(line, "admin", "pc", 1)
    detail = [{"rules": [], "look": {}}]
    browsers = [SimpleNamespace(base="http://x", visit=lambda work, one=one: [one if work[0][2] is None else {"seen": detail}]) for one in (old, new)]
    answer, summary, lines = compare_scene(scene, (old, new), browsers, 5)
    word = "같음" if answer else "다름"
    assert answer is same
    assert judge(int(not same), [f"{word} {scene.text}  {summary}", *("       " + one for one in lines)])[1] == f"견줌 1{f' · {why} 1' if why else ''}"


def test_comparisons_are_picked_by_kind_and_name():
    work = jobs("made_up", MADE_UP)
    assert [job.name for job in chosen(work, "screens", "")] == ["made-up-screens-desk-pc", "made-up-screens-desk-tablet"]
    assert [job.name for job in chosen(work, "all", "*-photo")] == ["made-up-behave-photo"]
    with pytest.raises(LookupError):
        chosen(work, "api", "behave-*")


def test_the_remote_script_keeps_the_exit_code():
    script = Job("one", "python x.py", env=("A=b c",)).script()
    assert "export 'A=b c'" in script and script.endswith("exit $code\n")
    assert (exit_code(["비교 3", "exit 1"]), exit_code([]), exit_code(["준비하다 멈춤"])) == (1, NEVER_RAN, NEVER_RAN)


def test_a_comparison_can_run_on_this_computer(tmp_path):
    words = shlex.join(["python", "-c", "import os, sys; print(os.environ['A'], os.getcwd()); sys.exit(3)"])
    result = run_here(Job("one", words, env=("A=b=c",)), tmp_path, tmp_path / "out")
    assert (result.code, result.lines) == (3, [f"b=c {tmp_path}"])
    assert (tmp_path / "out/one/run.log").exists()


def test_folders_where_people_work_are_not_sent(tmp_path):
    copy, worktree, main = (tmp_path / name for name in ("copy", "worktree", "main"))
    (copy / ".git").mkdir(parents=True)
    (main / ".git/worktrees/worktree").mkdir(parents=True)
    (worktree / "foms").mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: ../main/.git/worktrees/worktree")
    assert [is_working_folder(folder) for folder in (copy, worktree, worktree / "foms", main)] == [False, True, True, True]


# 결과 읽기

SAME_LINES = ["같음 DB 10줄", "같음 새 코드가 돌았음", "같음 200 5자  /api/x"]


@pytest.mark.parametrize(
    ("code", "lines", "verdict_word", "why"),
    [
        (0, SAME_LINES, "같음", "견줌 1"),
        (0, [*SAME_LINES, "같음 admin pc a: 장면 9 · 2번째에 같아짐"], "같음", "견줌 2 · 다시 해서 같아짐 1"),
        (1, [*SAME_LINES, "다름 200 5자 -> 6자  /api/y", "     -a", "     +b"], "다름 1", "견줌 2 · 내용 1"),
        (1, ["빈 장면 admin pc a: 장면 1", "멈춤 admin pc b: 장면 4"], "다름 2", "견줌 2 · 빈 장면 1 · 멈춤 1"),
        (1, ["다름 pc /x", "      요소 1,204 가운데 0 다름 · 규칙 27"], "다름 1", "견줌 1 · CSS 규칙만 1"),
        (1, ["다름 pc /x", "      요소 1,204 가운데 3 다름 · 규칙 27"], "다름 1", "견줌 1 · 요소 1"),
        (1, ["다름 pc /x  누르지 못함: 옛 화면 눌림 · 새 화면 [y] 없음"], "다름 1", "견줌 1 · 한쪽만 못 누름 1"),
        (1, ["다름 pc /x  누르지 못함: 옛 화면 [y] 없음 · 새 화면 [y] 없음"], "다름 1", "견줌 1 · 둘 다 못 누름 1"),
        (1, [*SAME_LINES, "다름 DB 1줄", "다름 저장된 줄  PUT /api/z"], "다름 2", "견줌 1 · DB 1 · 저장한 것 1"),
        (1, SAME_LINES, "못 돎", "종료 코드 1"),
        (0, ["같음 DB 10줄"], "못 돎", "종료 코드 0"),
        (NEVER_RAN, [], "못 돎", "종료 코드 3"),
    ],
)
def test_a_comparison_passes_only_when_it_saw_something_and_all_of_it_is_the_same(code, lines, verdict_word, why):
    said, more = judge(code, lines)
    assert said == verdict_word and more.startswith(why)


def test_reading_the_switch_itself_is_not_counted():
    engine = create_engine("sqlite://")

    def app(_environ, start_response):
        with engine.connect() as db:
            for name in (SWITCH_KEY, "another", "another"):
                db.execute(text("select :name as system_settings"), {"name": name})
        return start_response("200 OK", [])

    assert SqlCounter(engine).wrap(app)({}, lambda _status, headers: headers) == [(SQL_HEADER, "2")]
    assert SWITCH_KEY == SETTING_KEY


SCENES = ["### 처음", "DIV||가", "### 둘", "보냄 GET /a", "### 셋", "DIV||나"]


def test_two_records_are_the_same_only_when_they_saw_enough():
    full = Record(SCENES, saw_area=True)
    assert verdict(full, Record(SCENES, saw_area=True)) == "같음"
    assert verdict(full, Record([*SCENES, "DIV||다"], saw_area=True)) == "다름"
    assert verdict(Record(SCENES, saw_area=False), full) == "빈 장면"
    assert verdict(Record(SCENES[:3], True), Record(SCENES[:3], True)) == "빈 장면"
    stopped = Record([*SCENES, STOPPED + "끊김"], True)
    assert verdict(stopped, stopped) == "멈춤"


def test_differences_show_the_scene_and_the_place():
    long = "DIV|" + "가" * 500
    old, new = (Record([*SCENES[:4], "### 셋", long + end], True) for end in ("옛", "새"))
    shown = differences(old, new, 10)
    assert shown[0] == "### 셋" and shown[1].endswith("옛") and shown[2].endswith("새")
    assert differences(old, Record(SCENES[:4], True), 10)[0] == "### 셋 / 없음"


def test_reads_asked_again_and_again_count_once_but_every_save_counts():
    sent = ["GET /poll", "POST /save", "GET /list", "GET /poll", "POST /save"]
    assert merged_reads(sent, "/poll") == ["POST /save", "GET /list", "POST /save", "GET /poll"]
    assert request_lines(sent, ["/half_drawn.png"], "") == [f"보냄 {one}" for one in ("POST /save", "POST /save", "GET /list", "GET /poll")]


def test_a_form_is_recorded_with_everything_it_sent():
    """관리 화면은 폼을 통째로 보낸다. 주소만 적으면 칸 하나를 빠뜨린 새 폼도 같다고 나온다."""
    file = '------WebKitFormBoundary{0}\r\nContent-Disposition: form-data; name="csrf_token"\r\n\r\n{0}.x\r\n------WebKitFormBoundary{0}--'
    bodies = ("csrf_token=a.b-c&team=CS", "csrf_token=d.e_f&team=CS", "csrf_token=a", file.format("Ab1"), file.format("Zz9"))
    asked = (SimpleNamespace(method="POST", url="http://x/admin/users/3", post_data_buffer=body.encode()) for body in bodies)
    one, same, short, sent_file, same_file = (request_line(request, "http://x") for request in asked)
    assert one == same == "POST BASE/admin/users/3 csrf_token=&team=CS" != short and sent_file == same_file


def test_reads_of_the_layout_count_but_not_their_place():
    sent = ["GET /api/notices", "POST /save", "GET /api/notices", "GET /list"]
    assert request_lines(sent, ["/a.png"], None) == [f"보냄 {sent[n]}" for n in (1, 3, 0, 2)] + ["그림 /a.png"]


def test_numbers_split_only_by_the_order_of_sums_read_the_same():
    assert rounded("d=M250.20000000000002,1") == rounded("d=M250.20000000000005,1") == "d=M250.2,1"
    assert rounded("253.31999999999999 253.32 1.5") == "253.32 253.32 1.5"


def test_reading_waits_until_the_new_document_has_a_body():
    """화면이 새로 열리는 순간에 읽으면 몸통이 없어 견주기가 통째로 멈춘다."""
    page = SimpleNamespace(body=False)
    page.wait_for_function = lambda asked: setattr(page, "body", asked == "document.body !== null")
    page.evaluate = lambda script, screen: ["DIV||" if page.body else "몸통이 없다"]
    assert read(page, Screen(whole=("body",)), "http://127.0.0.1") == ["DIV||"]


def test_pictures_differ_only_by_what_the_eye_can_see(tmp_path):
    paths = [tmp_path / f"{n}.png" for n in range(4)]
    for path, level, size in zip(paths, (100, 102, 110, 100), ((4, 4), (4, 4), (4, 4), (4, 5))):
        Image.new("RGB", size, (100, 100, level)).save(path)
    assert differ(paths[0], paths[1]) == ("", 16)
    assert differ(paths[0], paths[2])[0].startswith("다른 점 16개")
    assert differ(paths[0], paths[3])[0].startswith("크기가 다름")


# 시험 목록


def test_a_line_that_finds_no_test_stops_the_run():
    with pytest.raises(LookupError, match="no_such"):
        listed(["tests/harness/test_area_tools.py", "tests/domains/no_such_*.py"])


def test_the_new_screen_is_known_by_its_script_or_by_the_mark_in_the_table():
    page = '<script src="/static/dist/my-tasks.js?v=1"></script>'
    assert shows_new_code(page, "my_tasks", "") and shows_new_code("dist/completion.js", "completion", "")
    assert not shows_new_code(page, "tasks", "") and not shows_new_code("dist/overlay-fab.js", "my_tasks", "")
    assert shows_new_code('<main class="ops-new">', "operations", "ops-new") and not shows_new_code(page, "my_tasks", "ops-new")


SWITCH_FORMS = """<form><input type="hidden" name="area" value="records">
<button name="mode" value="old" class="btn">옛</button><button name="mode" value="all" class="btn"
            aria-current="true">모두</button></form>
<form><input type="hidden" name="area" value="operations"><button name="mode" value="old" class="btn"
            aria-current="true">옛</button><button name="mode" value="all" class="btn">모두</button></form>"""


def test_the_switch_page_tells_which_code_each_area_uses():
    assert [chosen_mode(SWITCH_FORMS, area) for area in ("records", "operations", "company_admin")] == ["all", "old", ""]


@pytest.mark.parametrize(("area", "stuck"), [("records", False), ("operations", True)])
def test_a_page_that_looks_the_same_is_checked_on_the_switch_page(area, stuck):
    boss = SimpleNamespace(send=lambda visit: (302, {}, "") if visit.method == "POST" else (200, {}, SWITCH_FORMS))
    switch = AreaSwitch(boss, area, "/same", None)
    if stuck:
        with pytest.raises(RuntimeError, match="바뀌지 않았습니다"):
            switch.turn("all", rest=lambda _seconds: None)
    else:
        switch.turn("all", rest=lambda _seconds: None)


def test_a_page_the_boss_cannot_open_is_checked_by_its_own_viewer():
    turned = []
    boss = SimpleNamespace(send=lambda visit: (turned.append(visit.form["mode"]), (302, {}, ""))[1] if visit.method == "POST" else (403, {}, ""))
    viewer = SimpleNamespace(send=lambda visit: (200, {}, "dist/partner-portal.js" if turned[-1] == "all" else ""))
    switch = AreaSwitch(boss, "partner_portal", "/partner", "", viewer=viewer)
    for mode in ("old", "all", "old"):
        switch.turn(mode, rest=lambda _seconds: None)
    assert turned == ["old", "all", "old"]


def test_the_partner_screens_are_seen_with_the_first_partner_account_that_opens():
    asked = []

    def send(visit):
        asked.append((visit.method, visit.path))
        page = 'action="/admin/partners/users/81/phone" action="/admin/partners/users/83/phone"' if visit.path == "/admin/partners" else ""
        return (200 if visit.path != "/partner" or ("POST", "/switch-user/83") in asked else 302), {}, page

    profile_of("partner_portal").stage_enter(SimpleNamespace(send=send))
    assert asked[-2:] == [("POST", "/switch-user/83"), ("GET", "/partner")]
    with pytest.raises(LookupError, match="협력사 계정"):
        profile_of("partner_portal").stage_enter(SimpleNamespace(send=lambda _visit: (200, {}, "")))


def test_only_the_new_side_turns_the_switch_on(monkeypatch):
    monkeypatch.setenv("FOMS_NEW_AREAS", "left_on_by_someone")
    sides = environments(["settlement", "completion"])
    assert "FOMS_NEW_AREAS" not in sides["옛 코드"]
    assert (sides["새 코드"]["FOMS_NEW_AREAS"], sides["새 코드"]["FOMS_NEW_AREAS_PARTIAL"]) == ("settlement,completion", "1")


# 손님 정보 가리기


def test_what_is_typed_never_shows_in_a_name():
    assert "시험손님" not in fill("[data-search]", "시험손님").name
    assert [go(f"/admin/logs{query}").name for query in ("", "?user=시험손님&page=2", "?시험손님")] == [
        "열기 /admin/logs", "열기 /admin/logs?user=…&page=…", "열기 /admin/logs?…"]
    assert [step.name for step in (click("[x]", 2), key("Escape"), narrow(-240))] == ["누름 [x] [2]", "글쇠 Escape", "창 폭 -240"]


# 일부러 틀리게 바꾼 사본

CODE = '''"""설명"""
import logging
logger = logging.getLogger("x")


def total(rows: list, keep: bool = True) -> int:
    logger.info("셈 %s", len(rows))
    if keep and len(rows) > 2:
        return 0
    if keep and len(rows) > 2:
        return 1
    return sum(row for row in rows if row)
'''


def test_each_wrong_copy_changes_one_place_and_still_reads():
    wrongs = wrongs_in("x.py", CODE)
    copies = {wrong.applied(CODE) for wrong in wrongs}
    assert len(copies) == len(wrongs) and CODE not in copies
    for copy in copies:
        compile(copy, "x.py", "exec")
    names = " / ".join(wrong.name for wrong in wrongs)
    assert "x.py:8 > 를 >= 로" in names and "x.py:10 > 를 >= 로" in names and "x.py:12 거르는 조건을 뺌" in names
    assert "x.py:1 " not in names and "x.py:3 " not in names and "x.py:7 " not in names


def test_the_second_of_two_same_lines_is_changed():
    second = next(wrong for wrong in wrongs_in("x.py", CODE) if wrong.name.startswith("x.py:10 > "))
    assert second.applied(CODE).splitlines()[7:10:2] == ["    if keep and len(rows) > 2:", "    if keep and len(rows) >= 2:"]
    with pytest.raises(LookupError):
        Wrong("없는 자리", "x.py", "if keep", "", nth=2).applied(CODE)


@pytest.mark.parametrize(
    ("cases", "said"),
    [
        ('<testcase name="a"/>', "놓침"),
        ('<testcase name="a"><failure message="x"/></testcase>', "잡음"),
        ('<testcase name="tests.domains.test_x"><error message="collection failure"/></testcase>', "안 열림"),
        ('<testcase name="tests/frontend/x.test.ts"><failure message="Unexpected token"/></testcase>', "안 열림"),
    ],
)
def test_a_wrong_copy_is_caught_only_by_a_test_that_ran(tmp_path, cases, said):
    report = tmp_path / "report.xml"
    report.write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>", encoding="utf-8")
    assert wrong_verdict(read_report(report))[0] == said
    assert wrong_verdict(read_report(tmp_path / "none.xml"))[0] == "안 열림"
