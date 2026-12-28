"""엔트리 체인(실측·주문 대시보드·출고)은 번들을 한꺼번에 넣고 순서대로 실행한다 (원장 P2-4 ①).

왜: 예전에는 파일 하나의 onload 를 기다린 뒤 다음 파일을 넣어 왕복이 파일 수만큼 줄을 섰다
(스테이징 콜드 실측 12개 약 1.3초, 대시보드 9개 약 1.0초). 동적 script 를 async=false 로 넣으면
다운로드는 병렬이고 실행은 넣은 순서대로다(HTML 표준의 "넣은 순서대로 실행" 목록).

문자열 존재가 아니라 동작을 본다: 가짜 DOM 에서 엔트리를 node 로 돌려
  - 첫 onload 전에 목록 전부가 들어갔는지(병렬), 전부 async=false 인지, 넣은 순서가 목록 순서인지
  - 뒤에서부터 끝나도 마지막 파일이 끝나기 전에는 완료 표식이 서지 않는지
  - 탭 스왑·조각 재실행 때 다시 넣지 않는지(기존 singleton 동작)
  - 받는 중 스왑해도 겹쳐 넣지 않는지, 하나가 실패한 뒤 재시도는 실패한 파일만 다시 넣는지
  - 실패한 뒤 배포가 끼어 파일마다 ?v= 가 바뀌어도, 이미 실행된 파일을 새 주소로 또 넣지 않는지
  - 현황판은 목록이 비어 있으면 아무것도 넣지 않고 완료 표식도 세우지 않는지, 나중에 목록이 생기면 그때 싣는지
  - 실측 · 출고는 목록 조각이 없으면 예비 목록으로 같은 파일을 같은 차례로 싣는지, 그 뒤 목록이 있는 조각으로
    바뀌어도 이미 실은 파일을 또 넣지 않는지. 배포 전에 받아 둔 조각에는 목록이 없어 이 길이 아니면 단추가 듣지 않는다
음성 대조군: 같은 검사기로 옛 순차 루프·async=true·재사용 가드 제거본·주소 전체로 기억하는 본·빈 목록을 완료로 치는 본을
돌려 각각 잡히는지 본다. 예비 목록에서 한 줄을 빼거나 두 줄의 차례를 바꾼 본도 잡혀야 한다.

싣는 파일 목록은 templates/partials/shared/js_chains/<엔트리 이름>.html 에 있다. 가짜 DOM 에는 그 조각을
실제로 그린 결과(id 와 data-urls)를 넣는다. 그래서 엔트리가 찾는 id 와 조각의 id 가 어긋나도 여기서 걸린다.

출고 파샬에는 <script src> 를 엔트리 하나만 둔다. 도메인 시트(tablet-domain-sheets.js)까지 두면 2개가 되어
perf_scan fragment-multi-script 가 막으므로, 도메인 시트는 출고 목록에 넣어 싣는다.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from jinja2 import Environment

from tests.support.asset_urls import (
    JS_CHAIN_DIR,
    asset_calls,
    asset_url_call,
    entry_chain,
    hashed_asset_ref,
    strip_jinja_comments,
)

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node 없음")

SWAP = "foms:erp-shell-fragment-swapped"

# name: (경로, 완료 표식, 진행 중 Promise, 조각 안에서 재실행되는가)
ENTRIES = {
    "measurement": (
        "static/js/measurement/measurement-entry.js",
        "__fomsMeasurementBundleLoaded",
        "__fomsMeasurementBundlePromise",
        True,
    ),
    "dashboard": (
        "static/js/orders/erp-dashboard-entry.js",
        "__fomsErpDashboardBundleLoaded",
        "__fomsErpDashboardBundlePromise",
        False,
    ),
    "shipment": (
        "static/js/shipment/shipment-entry.js",
        "__fomsShipmentBundleLoaded",
        "__fomsShipmentBundlePromise",
        True,
    ),
}

#: 조각 안에서 다시 실행되는 엔트리는 예비 목록을 지닌다(배포 전에 받아 둔 조각에는 목록이 없다).
SPARED = sorted(name for name, entry in ENTRIES.items() if entry[3])
UNSPARED = sorted(set(ENTRIES) - set(SPARED))

# 가짜 DOM: head.appendChild 로 들어온 script 를 기록하고, onload/onerror 는 드라이버가 직접 부른다.
HARNESS = r"""
process.on('unhandledRejection', function () {});
const out = { log: [] };
const inserted = [];
const listeners = {};
// 화면에 있는 목록 조각: null = 조각이 없음, {id, urls} = 있음. 드라이버가 도중에 바꿔 끼운다.
let holder = HOLDER;
const errors = [];
const head = {
  appendChild(el) { el.parentNode = head; inserted.push(el); return el; },
  removeChild(el) { el.parentNode = null; return el; },
};
global.window = global;
global.document = {
  readyState: 'interactive',
  head: head,
  createElement() { return { tagName: 'SCRIPT', async: true, src: '', onload: null, onerror: null, parentNode: null }; },
  querySelector() { return {}; },
  getElementById(id) {
    if (!String(id).startsWith('foms-chain-')) { return {}; }
    if (!holder || holder.id !== id) { return null; }
    return { getAttribute(name) { return name === 'data-urls' ? holder.urls : null; } };
  },
  addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
};
global.console = { error(...args) { errors.push(args.map(String).join(' ')); }, log() {}, warn() {} };
const tick = () => new Promise((r) => setTimeout(r, 0));
const runEntry = () => { (0, eval)(SRC); };
const swap = () => { (listeners[SWAP] || []).slice().forEach((fn) => fn()); };
"""

DRIVERS = {
    # 정상 경로: 병렬 삽입 → 뒤에서부터 완료 → 스왑·재실행
    "happy": r"""
(async () => {
  runEntry();
  out.before_any_load = inserted.length;
  out.async_flags = inserted.map((s) => s.async);
  out.srcs = inserted.map((s) => s.src);
  const n = inserted.length;
  for (let i = n - 1; i >= 1; i--) { inserted[i].onload(); }
  await tick();
  out.flag_before_first_done = !!window[FLAG];
  inserted[0].onload();
  await tick();
  out.flag_after_all = !!window[FLAG];
  out.promise_after_all = window[PROMISE] === null || window[PROMISE] === undefined;
  swap(); await tick();
  out.after_swap = inserted.length;
  runEntry(); await tick();
  out.after_replay = inserted.length;
  out.swap_listeners = (listeners[SWAP] || []).length;
  process.stdout.write(JSON.stringify(out));
})();
""",
    # 받는 중 스왑 → 겹쳐 넣지 않는다. 하나 실패 → 재시도는 실패한 파일만.
    "fail_retry": r"""
(async () => {
  runEntry();
  const n = inserted.length;
  swap(); await tick();
  out.inflight_swap = inserted.length - n;
  const failed = inserted[1] || inserted[0];
  for (let i = 0; i < n; i++) { if (inserted[i] !== failed) inserted[i].onload(); }
  failed.onerror();
  await tick();
  out.flag_after_fail = !!window[FLAG];
  out.failed_detached = failed.parentNode === null;
  swap(); await tick();
  const again = inserted.slice(n);
  out.retry_srcs = again.map((s) => s.src);
  out.failed_src = failed.src;
  again.forEach((s) => s.onload());
  await tick();
  out.flag_after_retry = !!window[FLAG];
  process.stdout.write(JSON.stringify(out));
})();
""",
    # 하나 실패 → 배포로 목록의 ?v= 가 모두 바뀜 → 스왑. 실패한 파일만 새 주소로 넣는다.
    "fail_then_deploy": r"""
(async () => {
  runEntry();
  const n = inserted.length;
  const failed = inserted[1] || inserted[0];
  inserted.forEach((s) => { if (s !== failed) s.onload(); });
  failed.onerror();
  await tick();
  holder = { id: HOLDER.id, urls: HOLDER.urls.replace(/\?v=[^\s]*/g, '?v=afterdeploy') };
  swap(); await tick();
  const again = inserted.slice(n);
  out.retry_srcs = again.map((s) => s.src);
  out.want = [failed.src.replace(/\?v=.*$/, '?v=afterdeploy')];
  again.forEach((s) => s.onload());
  await tick();
  out.flag_after_retry = !!window[FLAG];
  process.stdout.write(JSON.stringify(out));
})();
""",
    # 목록이 빈 채로 시작 → 빈 채로 스왑 → 목록이 생긴 뒤 스왑.
    "empty_then_filled": r"""
(async () => {
  holder = EMPTY_HOLDER;
  runEntry(); await tick();
  out.empty_inserted = inserted.length;
  out.empty_flag = !!window[FLAG];
  out.empty_errors = errors.length;
  swap(); await tick();
  out.still_empty_inserted = inserted.length;
  out.still_empty_flag = !!window[FLAG];
  holder = HOLDER;
  swap(); await tick();
  out.srcs = inserted.map((s) => s.src);
  out.flag_before_load = !!window[FLAG];
  inserted.forEach((s) => s.onload());
  await tick();
  out.flag_after_all = !!window[FLAG];
  process.stdout.write(JSON.stringify(out));
})();
""",
    # 목록 조각이 없는 화면에서 시작 → 하나만 실패 → 목록이 있는 화면으로 바뀜 → 또 바뀜.
    "spare": r"""
(async () => {
  holder = EMPTY_HOLDER;
  runEntry(); await tick();
  out.srcs = inserted.map((s) => s.src);
  out.async_flags = inserted.map((s) => s.async);
  const n = inserted.length;
  const failed = inserted[n - 1];
  inserted.forEach((s) => { if (s !== failed) s.onload(); });
  if (failed) { failed.onerror(); }
  await tick();
  out.flag_after_fail = !!window[FLAG];
  holder = HOLDER;
  swap(); await tick();
  out.retry_srcs = inserted.slice(n).map((s) => s.src);
  inserted.slice(n).forEach((s) => s.onload());
  await tick();
  out.flag_after_all = !!window[FLAG];
  const all = inserted.length;
  swap(); await tick();
  out.after_done = inserted.length - all;
  process.stdout.write(JSON.stringify(out));
})();
""",
}


def _chain_name(name: str) -> str:
    """엔트리 JS 파일 이름(확장자 뺌) = 목록 조각 이름."""
    return Path(ENTRIES[name][0]).stem


def _chain_urls(name: str) -> list[str]:
    """엔트리가 실제로 넣어야 하는 주소를 목록 순서대로 돌려준다."""
    return ["/static/" + hashed_asset_ref(rel) for rel in entry_chain(_chain_name(name))]


def _holder(name: str) -> dict[str, str]:
    """목록 조각을 그려서 화면에 놓일 요소의 id 와 data-urls 를 꺼낸다."""
    env = Environment()
    env.globals["asset_url"] = lambda rel: "/static/" + hashed_asset_ref(rel)
    env.globals["area_is_new"] = os.environ.get("FOMS_NEW_AREAS", "").split(",").__contains__  # 견줄 목록과 같은 스위치로 그린다.
    html = env.from_string((JS_CHAIN_DIR / f"{_chain_name(name)}.html").read_text(encoding="utf-8")).render()
    tag = re.fullmatch(r'\s*<span hidden id="([^"]+)" data-urls="([^"]*)"></span>\s*', html)
    assert tag, f"{name}: 목록 조각의 모양이 바뀌었다 — 이 시험을 맞춰라\n{html[:200]}"
    return {"id": tag.group(1), "urls": tag.group(2)}


def _run(name: str, source: str, scenario: str, empty_holder: dict[str, str] | None = None) -> dict:
    _path, flag, promise, _replayed = ENTRIES[name]
    script = (
        f"const SRC = {json.dumps(source)};\nconst FLAG = {json.dumps(flag)};\n"
        f"const PROMISE = {json.dumps(promise)};\nconst SWAP = {json.dumps(SWAP)};\n"
        f"const HOLDER = {json.dumps(_holder(name))};\nconst EMPTY_HOLDER = {json.dumps(empty_holder)};\n"
        + HARNESS
        + DRIVERS[scenario]
    )
    proc = subprocess.run(
        [NODE, "-"], input=script, capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT)
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def _problems(name: str, source: str) -> list[str]:
    """정상 경로 · 실패 재시도 · 실패 뒤 배포, 세 장면에서 어긋난 점을 모두 모은다(빈 목록 = 계약 충족)."""
    replayed = ENTRIES[name][3]
    chain = _chain_urls(name)
    probs: list[str] = []

    h = _run(name, source, "happy")
    if h["before_any_load"] != len(chain):
        probs.append(f"parallel: 첫 onload 전 삽입 {h['before_any_load']}/{len(chain)}")
    if any(flag_ is not False for flag_ in h["async_flags"]):
        probs.append(f"async=false 아님: {h['async_flags']}")
    if h["srcs"] != chain[: len(h["srcs"])]:
        probs.append("order: 넣은 순서가 목록 순서와 다르다")
    if h["flag_before_first_done"]:
        probs.append("done-early: 첫 파일이 끝나기 전에 완료 표식이 섰다")
    if not h["flag_after_all"] or not h["promise_after_all"]:
        probs.append("done-missing: 전부 끝났는데 완료 표식/Promise 정리가 안 됐다")
    if h["after_swap"] != h["before_any_load"] or h["after_replay"] != h["before_any_load"]:
        probs.append(f"reload: 스왑·재실행 뒤 다시 넣었다({h['after_swap']}, {h['after_replay']})")
    if replayed and h["swap_listeners"] != 1:
        probs.append(f"listener: 재실행 뒤 스왑 리스너 {h['swap_listeners']}개(G4)")

    f = _run(name, source, "fail_retry")
    if f["inflight_swap"] != 0:
        probs.append(f"inflight: 받는 중 스왑에 {f['inflight_swap']}개를 겹쳐 넣었다")
    if f["flag_after_fail"]:
        probs.append("fail-flag: 실패했는데 완료 표식이 섰다")
    if f["retry_srcs"] != [f["failed_src"]]:
        probs.append(f"retry: 실패한 파일만 다시 넣어야 하는데 {len(f['retry_srcs'])}개를 넣었다")
    if not f["flag_after_retry"]:
        probs.append("retry-done: 재시도 뒤 완료 표식이 없다")

    d = _run(name, source, "fail_then_deploy")
    if d["retry_srcs"] != d["want"] or not d["flag_after_retry"]:
        probs.append(f"deploy: 실패한 파일만 새 주소로 넣어야 하는데 {len(d['retry_srcs'])}개를 넣었다")
    return probs


def _empty_list_problems(name: str, source: str, missing: bool) -> list[str]:
    """목록이 빈 화면에서 시작했을 때 어긋난 점을 모은다(``missing`` = 조각이 아예 없음, 아니면 data-urls 가 빈 글)."""
    empty = None if missing else {"id": _holder(name)["id"], "urls": "\n"}
    r = _run(name, source, "empty_then_filled", empty)
    probs: list[str] = []
    if r["empty_inserted"] or r["still_empty_inserted"]:
        probs.append(f"empty-insert: 목록이 비었는데 {r['still_empty_inserted']}개를 넣었다")
    if r["empty_flag"] or r["still_empty_flag"]:
        probs.append("empty-flag: 목록이 비었는데 완료 표식이 섰다")
    if not r["empty_errors"]:
        probs.append("empty-silent: 목록이 비었는데 콘솔에 아무 말도 남기지 않았다")
    if r["srcs"] != _chain_urls(name):
        probs.append(f"empty-recover: 목록이 생긴 뒤 {len(r['srcs'])}개만 넣었거나 순서가 다르다")
    if r["flag_before_load"] or not r["flag_after_all"]:
        probs.append("empty-done: 목록이 생긴 뒤 완료 표식이 제때 서지 않았다")
    return probs


def _spare_problems(name: str, source: str, missing: bool) -> list[str]:
    """목록이 없는 조각에서 시작했을 때 예비 목록이 제 몫을 하는지 본다(``missing`` 은 위와 같다)."""
    empty = None if missing else {"id": _holder(name)["id"], "urls": "\n"}
    r = _run(name, source, "spare", empty)
    probs: list[str] = []
    want = ["/static/" + rel for rel in entry_chain(_chain_name(name))]
    if r["srcs"] != want:
        probs.append(f"spare-list: 예비 목록이 목록 조각과 다르다 {sorted(set(r['srcs']) ^ set(want)) or '차례가 다르다'}")
    if any(flag_ is not False for flag_ in r["async_flags"]):
        probs.append("spare-async: 예비 목록이 차례대로 실행되지 않는다")
    if r["flag_after_fail"] or not r["flag_after_all"]:
        probs.append("spare-done: 완료 표식이 제때 서지 않았다")
    if r["retry_srcs"] != _chain_urls(name)[-1:] or r["after_done"]:
        probs.append(f"spare-reload: 실패한 하나만 새 주소로 넣어야 하는데 {len(r['retry_srcs'])}개를 넣었다")
    return probs


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _mutate(source: str, old: str, new: str) -> str:
    assert source.count(old) == 1, f"음성 대조군 변형 지점이 없다: {old[:60]!r}"
    return source.replace(old, new)


@pytest.mark.parametrize("name", sorted(ENTRIES))
def test_entry_chain_loads_in_parallel_and_executes_in_order(name: str) -> None:
    source = _read(ENTRIES[name][0])
    assert _problems(name, source) == []


@pytest.mark.parametrize("name", sorted(ENTRIES))
def test_negative_control_sequential_loop_is_caught(name: str) -> None:
    """옛 순차 루프(파일마다 await)로 되돌리면 병렬 검사에 걸린다."""
    source = _mutate(
        _read(ENTRIES[name][0]),
        "Promise.all(urls.map(loadScript)).then(function () {",
        "(async function () { for (var i = 0; i < urls.length; i++) { await loadScript(urls[i]); } })()"
        ".then(function () {",
    )
    probs = _problems(name, source)
    assert any(p.startswith("parallel:") for p in probs), probs


@pytest.mark.parametrize("name", sorted(ENTRIES))
def test_negative_control_async_true_is_caught(name: str) -> None:
    """async=true 로 넣으면 받는 대로 실행돼 순서가 깨진다 — 검사에 걸린다."""
    source = _mutate(_read(ENTRIES[name][0]), "s.async = false;", "s.async = true;")
    probs = _problems(name, source)
    assert any(p.startswith("async=false") for p in probs), probs


@pytest.mark.parametrize("name", sorted(ENTRIES))
def test_negative_control_reinsert_on_retry_is_caught(name: str) -> None:
    """파일별 재사용 가드를 빼면 재시도 때 이미 실행된 파일까지 다시 넣는다 — 검사에 걸린다."""
    source = _mutate(
        _read(ENTRIES[name][0]),
        "    if (loads[path]) {\n      return loads[path];\n    }\n",
        "",
    )
    probs = _problems(name, source)
    assert any(p.startswith("retry:") for p in probs), probs


@pytest.mark.parametrize("name", sorted(ENTRIES))
def test_negative_control_remember_by_versioned_url_is_caught(name: str) -> None:
    """받은 파일을 ?v= 까지 붙은 주소로 기억하면, 배포 뒤 모두 다시 실행된다 — 검사에 걸린다."""
    source = _mutate(_read(ENTRIES[name][0]), "var path = src.split('?')[0];", "var path = src;")
    probs = _problems(name, source)
    assert probs and all(p.startswith("deploy:") for p in probs), probs


@pytest.mark.parametrize("missing", [True, False], ids=["no-fragment", "blank-list"])
@pytest.mark.parametrize("name", UNSPARED)
def test_empty_list_is_not_done_and_loads_after_swap(name: str, missing: bool) -> None:
    """목록이 비면 다 실은 것으로 치지 않는다. 목록이 있는 화면으로 바뀌면 그때 모두 싣는다."""
    assert _empty_list_problems(name, _read(ENTRIES[name][0]), missing) == []


@pytest.mark.parametrize("name", UNSPARED)
def test_negative_control_empty_list_marked_done_is_caught(name: str) -> None:
    """완료 표식을 먼저 세우거나 빈 목록 확인을 빼면, 목록이 생겨도 영영 싣지 않는다 — 검사에 걸린다."""
    source, guard = _read(ENTRIES[name][0]), "    if (!urls.length) {\n"
    for broken in (
        _mutate(source, guard, f"{guard}      window.{ENTRIES[name][1]} = true;\n"),
        _mutate(source, guard, "    if (false) {\n"),
    ):
        for missing in (True, False):
            probs = _empty_list_problems(name, broken, missing)
            assert any(p.startswith("empty-flag:") for p in probs), probs
            assert any(p.startswith("empty-recover:") for p in probs), probs


@pytest.mark.parametrize("missing", [True, False], ids=["no-fragment", "blank-list"])
@pytest.mark.parametrize("name", SPARED)
def test_fragment_without_list_loads_the_spare_list(name: str, missing: bool) -> None:
    """배포 전에 받아 둔 조각이 배포 뒤에 열려도 모든 파일을 같은 차례로 싣는다."""
    assert _spare_problems(name, _read(ENTRIES[name][0]), missing) == []


@pytest.mark.parametrize("name", SPARED)
def test_negative_control_wrong_spare_list_is_caught(name: str) -> None:
    """예비 목록에서 한 줄을 빼거나, 두 줄의 차례를 바꾸거나, 예비 목록을 아예 안 쓰면 검사에 걸린다."""
    source = _read(ENTRIES[name][0])
    first, second = (f"    '{rel}',\n" for rel in entry_chain(_chain_name(name))[:2])
    for broken in (
        _mutate(source, first, ""),
        _mutate(source, first + second, second + first),
        _mutate(source, "return SPARE.map(function (path) { return '/static/' + path; });", "return [];"),
    ):
        probs = _spare_problems(name, broken, missing=True)
        assert any(p.startswith("spare-list:") for p in probs), probs


@pytest.mark.parametrize("name", SPARED)
def test_negative_control_spare_files_loaded_twice_is_caught(name: str) -> None:
    """실은 파일을 ?v= 까지 붙은 주소로 기억하면, 목록이 있는 조각으로 바뀔 때 모두 또 실행된다."""
    source = _mutate(_read(ENTRIES[name][0]), "var path = src.split('?')[0];", "var path = src;")
    probs = _spare_problems(name, source, missing=True)
    assert any(p.startswith("spare-reload:") for p in probs), probs


SHIP_PARTIAL = "templates/shipment/partials/dashboard_scripts.html"
SHIP_CHAIN = "templates/partials/shared/js_chains/shipment-entry.html"
HOME_BODY = "templates/production/partials/home_body.html"
DOMAIN_SHEETS = "js/foms/tablet-domain-sheets.js"


def _shipment_wiring_problems(partial: str, chain: str, home: str) -> list[str]:
    """출고 파샬은 목록 조각과 엔트리 1개(defer)만 두고, 도메인 시트는 출고 목록과 생산 첫 화면이 같은 주소로 싣는다."""
    probs: list[str] = []
    tags = re.findall(r"<script\b[^>]*\bsrc\s*=[^>]*>", partial)
    if len(tags) != 1 or "js/shipment/shipment-entry.js" not in tags[0] or "defer" not in tags[0]:
        probs.append(f"partial: 엔트리 defer 1개만이어야 한다({len(tags)}개)")
    if "{% include 'partials/shared/js_chains/shipment-entry.html' %}" not in strip_jinja_comments(partial):
        probs.append("include: 출고 파샬이 목록 조각을 include 하지 않는다")
    if asset_url_call(DOMAIN_SHEETS) not in strip_jinja_comments(home):
        probs.append("home: 생산 첫 화면이 도메인 시트를 asset_url 로 부르지 않는다")
    if DOMAIN_SHEETS not in asset_calls(chain):
        probs.append("chain: 출고 목록에 도메인 시트가 없다")
    return probs


def test_shipment_partial_single_entry_and_domain_sheets_share_one_url() -> None:
    """파샬에 <script src> 가 2개면 셸 스왑마다 전부 다시 실행되고 perf_scan fragment-multi-script 가 막는다.
    도메인 시트를 두 곳이 다른 주소로 부르면 같은 파일을 두 벌 받는다."""
    assert _shipment_wiring_problems(_read(SHIP_PARTIAL), _read(SHIP_CHAIN), _read(HOME_BODY)) == []


def test_negative_control_shipment_wiring_is_caught() -> None:
    """도메인 시트 태그를 파샬로 되돌리거나, 목록 조각을 빼거나, 한쪽만 다른 주소로 부르면 검사에 걸린다."""
    partial, chain, home = _read(SHIP_PARTIAL), _read(SHIP_CHAIN), _read(HOME_BODY)
    two_tags = partial + "\n<script src=\"{{ asset_url('js/foms/tablet-domain-sheets.js') }}\" defer></script>"
    assert any(p.startswith("partial:") for p in _shipment_wiring_problems(two_tags, chain, home))
    no_list = _mutate(partial, "{% include 'partials/shared/js_chains/shipment-entry.html' %}", "")
    assert any(p.startswith("include:") for p in _shipment_wiring_problems(no_list, chain, home))
    call, by_hand = asset_url_call(DOMAIN_SHEETS), f"/static/{DOMAIN_SHEETS}?v=1"
    assert any(p.startswith("home:") for p in _shipment_wiring_problems(partial, chain, _mutate(home, call, by_hand)))
    assert any(p.startswith("chain:") for p in _shipment_wiring_problems(partial, _mutate(chain, call, by_hand), home))
