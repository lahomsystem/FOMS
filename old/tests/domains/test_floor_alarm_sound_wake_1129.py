"""생산 현장 알람 — 누르기 전에도 소리 장치를 만들어 본다(2026-11-29 스테이징 켜기 전 점검).

결함: 소리 장치(AudioContext)를 사람이 화면을 누를 때만 만들어서, 브라우저가 소리를 허락하는 때(홈 화면 앱 · 같은 사이트에서 이미
누름 — 설계서 2026-11-28 생산 현장 알람 §3-3 의 5 · §3-5 셋째 줄 "될 수 있음")에도 새로 읽은 화면의 첫 알람은 늘 조용했다.
로컬 실측(자동 재생 허용 크롬, 새로 읽고 안 누름): 고치기 전 발진기 0개 · 고친 뒤 1개.
고침 = 생산 알람 ``start`` · ``play`` 가 장치가 없으면 만들어 본다. 허락이 없으면 멈춘 채 생기고 다음 누름이 그 장치를 깨운다.
사이렌(긴급 호출 등 생산 알람이 아닌 것)은 지금 그대로 — 누르기 전에는 장치를 만들지 않는다.
"""

from __future__ import annotations

import pytest

from tests.domains.test_floor_alarm_js import SIREN_TYPES, SOUND, SOUND_DRIVER
from tests.support.drawing_customer_js_harness import run_js

#: 브라우저가 소리를 허락하는 때 — 장치가 'running' 으로 생긴다(크롬 자동 재생 정책).
ALLOWED = "window.AudioContext = class extends Audio { constructor() { super(); this.state = 'running'; } };\n"


#: 허락하지 않는 때 — 누르는 순간에만 깨울 수 있다(누름 없는 resume 은 거절, 2026-12-10 다시 켤 때 깨우기가 생겨 실제처럼 바꿈).
BLOCKED = (
    "let gesture = false;\n"
    "Audio.prototype.resume = function () { if (!gesture) return Promise.reject(new Error('누름이 필요')); "
    "this.state = 'running'; return Promise.resolve(); };\n"
    "unlock = async function () { gesture = true; fire('click', makeEl({})); gesture = false; await flush(); };\n"
)


def _sound(body: str, *, allowed: bool) -> dict:
    return run_js([SOUND], SOUND_DRIVER + (ALLOWED if allowed else BLOCKED) + body)


def test_허락하는_브라우저면_안_누른_화면에서도_멈춤_알람이_운다() -> None:
    r = _sound("loadSources(); window.FOMSUrgentSound.start('PRODUCTION_FLOOR_STOP_HOLD');"
               "const sv = stats.voices[stats.voices.length - 1];"
               "out({contexts: stats.contexts, v: {wave: !!sv.wave, curve: sv.frequency.curve}, state: window.FOMSUrgentSound.state()});",
               allowed=True)
    assert r["contexts"] == 1 and r["state"] == "on"
    assert r["v"]["wave"] is True and r["v"]["curve"]["duration"] == 20  # 12-09 부터 멈춤 = 사이렌


def test_허락하는_브라우저면_안_누른_화면에서도_띠_소리가_난다() -> None:
    r = _sound("loadSources(); window.FOMSUrgentSound.play('PRODUCTION_FLOOR_NOTICE_HOLD_RELEASED');"
               "out({contexts: stats.contexts, v: last()});", allowed=True)
    assert r["contexts"] == 1 and r["v"]["type"] == "triangle" and r["v"]["freqs"] == [660]


def test_허락_없으면_멈춘_장치만_생기고_다음_누름이_그_장치로_울린다() -> None:
    r = _sound(r"""
loadSources();
const S = window.FOMSUrgentSound;
S.start('PRODUCTION_FLOOR_NEW_GIVEN');
const before = {contexts: stats.contexts, voices: stats.voices.length, state: S.state()};
await unlock();
out({before, contexts: stats.contexts, v: last()});
""", allowed=False)
    assert (r["before"]["contexts"], r["before"]["voices"], r["before"]["state"]) == (1, 0, "locked")
    assert r["contexts"] == 1  # 누름이 새 장치를 만들지 않고 만들어 둔 장치를 깨운다
    assert r["v"]["freqs"] == [880, 1320]


@pytest.mark.parametrize("ntype", SIREN_TYPES)
def test_사이렌은_누르기_전에_장치를_만들지_않는다(ntype) -> None:
    r = _sound("loadSources(); window.FOMSUrgentSound.start(%r); window.FOMSUrgentSound.play(%r);"
               "out({contexts: stats.contexts, voices: stats.voices.length});" % (ntype, ntype), allowed=True)
    assert (r["contexts"], r["voices"]) == (0, 0)


def test_한_번_누른_화면은_다시_켤_때_누름_없이_사이렌을_다시_울린다() -> None:
    # 2026-12-10: 화면을 껐다 켜면 소리 장치가 멈춰 있다. 이 화면을 누른 적이 있으면 브라우저가 누름 없이 깨워 주므로
    # 멈춤 알람이 다시 오면(화면 켬 · 앱 엶 때 다시 맞춤) 바로 깨워서 운다. 못 깨우면 소리 없이 안내만(test_floor_alarm_js 의 소리 단추 시험).
    r = run_js([SOUND], SOUND_DRIVER + r"""
loadSources();
const S = window.FOMSUrgentSound;
let made = null;
Audio.prototype.resume = function () { made = this; return Promise.resolve().then(() => { this.state = 'running'; }); };
S.start('PRODUCTION_FLOOR_STOP_DATE');
const before = stats.voices.length;
const wasLocked = S.state() === 'locked';
await flush();
const v = stats.voices[stats.voices.length - 1];
made.state = 'suspended';                            // 화면을 껐다 켬
S.start('PRODUCTION_FLOOR_STOP_HOLD'); S.stop();     // 깨우는 사이 알람이 꺼짐
const stale = stats.voices.length;
await flush();
out({wasLocked, before, after: stale, wave: !!(v && v.wave), state: S.state(), late: stats.voices.length - stale});
""")
    assert r["wasLocked"] is True and r["before"] == 0  # 깨우기 전에는 소리 없음
    assert r["after"] == 1 and r["wave"] is True and r["state"] == "on"  # 깨우고 나서 사이렌
    assert r["late"] == 0  # 깨우는 사이 알람이 꺼졌으면 늦게 울지 않는다
