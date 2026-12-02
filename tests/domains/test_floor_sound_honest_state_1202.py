"""생산 화면 소리 단추가 실제 소리 상태를 보인다(2026-12-02 사장님 "소리켜기가 새로고침 하면 자꾸 꺼진 상태로 돌아가").

진짜 크롬 실측(로컬 준비물 서버, 소리 단추를 누른 뒤):
- 브라우저 새로고침 단추 · 새 탭 · 크롬을 다시 엶 → 새 소리 장치가 멈춘 채 생긴다(브라우저가 누르기 전 소리를 막음 —
  설계서 2026-11-28 생산 현장 알람 §3-5 둘째 줄). '소리 켜기'가 맞다.
- 누른 뒤 같은 사이트 안에서 옮겨 간 새 문서(링크 누름 · [끝] 뒤 화면이 스스로 새로 읽기) → 새 소리 장치가 **바로 돈다**
  (브라우저가 소리를 허락). 그런데 단추는 '소리 켜기'였다 — 장치를 알람이 오거나 누를 때만 만들었기 때문.
- 허락된 브라우저(홈 화면 앱 흉내)에서 누르기 전 알람이 오면 소리는 나는데 단추는 '소리 켜기' 그대로였고,
  그 단추를 누르면 소리가 **꺼졌다**('소리 꺼짐') — 장치가 스스로 돌기 시작한 것을 단추가 몰랐다.

고침(``static/js/foms/urgent-sound.js``): 소리 장치를 한 곳에서 만들고 상태가 바뀔 때마다(statechange) 단추에 알린다 ·
소리 단추가 있는 화면(생산 화면)은 열 때(새 문서 · 셸 조각 교체 · 뒤로 가기로 돌아옴) 장치를 미리 만들어 본다.
허락이 없으면 멈춘 채 생기고 첫 누름(아무 데나)이 그 장치를 깨운다 — 소리는 그 전엔 안 난다(정책 그대로).
"""

from __future__ import annotations

from tests.domains.test_floor_alarm_js import SOUND, SOUND_DRIVER
from tests.support.drawing_customer_js_harness import run_js

#: 크롬처럼 — 허락되면 'running' 으로 생기고 statechange 가 뒤따라 온다(실측: 처음 값 running · 사건 ["running"]).
#: 막히면 'suspended' 로 생기고, 누름 안의 resume() 뒤 statechange 가 온다.
CHROME = r"""
stats.resumes = 0;
const fireState = (c) => Promise.resolve().then(() => { if (typeof c.onstatechange === 'function') c.onstatechange({}); });
window.AudioContext = class extends Audio {
  constructor() { super(); if (window.__allowed) { this.state = 'running'; fireState(this); } }
  resume() { stats.resumes++; const was = this.state; this.state = 'running'; if (was !== 'running') fireState(this); return Promise.resolve(); }
};
function shown() { return states.length ? states[states.length - 1] : null; }
function toggleBtn() { const b = makeEl({}); b._closest['[data-foms-urgent-sound-toggle]'] = b; return b; }
"""


def _run(body: str, *, allowed: bool, production: bool = True) -> dict:
    pre = "window.__allowed = %s;\n" % ("true" if allowed else "false")
    screen = "globalSel['[data-foms-urgent-sound-toggle]'] = toggleBtn();\n" if production else ""
    return run_js([SOUND], SOUND_DRIVER + CHROME + pre + screen + body)


def test_허락된_화면에서_알람이_먼저_울리면_단추가_소리_켬을_알고_누르면_끔() -> None:
    # 생산 화면이 아닌 문서에서 장치가 알람으로 처음 생기는 길(장치를 미리 만들지 않는 곳) — 상태 알림만 본다.
    r = _run(r"""
loadSources();
const S = window.FOMSUrgentSound;
S.play('PRODUCTION_FLOOR_NOTICE_DEFECT'); await flush();
const heard = stats.voices.length, first = shown();
fire('click', makeEl({})); await flush();
const afterTap = shown();
fire('click', toggleBtn()); await flush();
out({heard, first, afterTap, pressed: S.state(), last: shown()});
""", allowed=True, production=False)
    assert r["heard"] == 1  # 소리는 났다
    assert r["first"] == "on" and r["afterTap"] == "on"  # 고치기 전: 알림 없음(null) — 단추는 '소리 켜기' 그대로
    assert r["pressed"] == "off" and r["last"] == "off"  # '소리 켬'으로 보이던 단추를 누르면 끔 — 보이는 대로


def test_생산_화면을_열면_허락된_브라우저는_누르기_전부터_소리_켬_소리는_안_냄() -> None:
    r = _run(r"""
loadSources(); await flush();
const S = window.FOMSUrgentSound;
out({contexts: stats.contexts, state: S.state(), shown: shown(), voices: stats.voices.length, resumes: stats.resumes});
""", allowed=True)
    assert r["contexts"] == 1 and r["state"] == "on" and r["shown"] == "on"  # 고치기 전: 장치 0 · 'locked'
    assert r["voices"] == 0 and r["resumes"] == 0  # 미리 만들기는 소리를 내지 않는다


def test_막는_브라우저는_소리_켜기_그대로_첫_누름이_만들어_둔_장치를_깨운다() -> None:
    r = _run(r"""
loadSources(); await flush();
const S = window.FOMSUrgentSound;
const before = {contexts: stats.contexts, state: S.state(), voices: stats.voices.length, resumes: stats.resumes};
fire('click', makeEl({})); await flush();
out({before, contexts: stats.contexts, state: S.state(), shown: shown(), voices: stats.voices.length});
""", allowed=False)
    assert r["before"] == {"contexts": 1, "state": "locked", "voices": 0, "resumes": 0}  # 정책: 누르기 전엔 소리 없음
    assert r["contexts"] == 1 and r["state"] == "on" and r["shown"] == "on"  # 아무 데나 한 번 누르면 켜짐
    assert r["voices"] == 0  # 단추가 아닌 곳을 누르면 시험 소리는 없다


def test_생산_화면이_아니면_열_때_장치를_만들지_않는다() -> None:
    r = _run("loadSources(); await flush(); out({contexts: stats.contexts, state: window.FOMSUrgentSound.state()});",
             allowed=True, production=False)
    assert r["contexts"] == 0 and r["state"] == "locked"  # 다른 화면은 지금 그대로(음성 대조군)


def test_셸로_생산_화면에_들어오거나_뒤로_가기로_돌아와도_다시_만들어_본다() -> None:
    r = _run(r"""
loadSources(); await flush();
const S = window.FOMSUrgentSound;
const start = stats.contexts;
globalSel['[data-foms-urgent-sound-toggle]'] = toggleBtn();
document.dispatchEvent({type: 'foms:erp-shell-fragment-swapped'}); await flush();
const swapped = {contexts: stats.contexts, state: S.state()};
document.dispatchEvent({type: 'foms:erp-shell-fragment-swapped'}); await flush();
const again = stats.contexts;
windowEvents.pagehide(); await flush();
const hidden = S.state();
windowEvents.pageshow({persisted: true}); await flush();
out({start, swapped, again, hidden, contexts: stats.contexts, state: S.state(), shown: shown()});
""", allowed=True, production=False)
    assert r["start"] == 0
    assert r["swapped"] == {"contexts": 1, "state": "on"}  # 고치기 전: 장치 0
    assert r["again"] == 1  # 이미 있으면 새로 만들지 않는다
    assert r["hidden"] == "locked"  # 떠날 때 장치를 닫는다(그대로)
    assert r["contexts"] == 2 and r["state"] == "on" and r["shown"] == "on"
