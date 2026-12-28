"""승인 대기 카드 글 쉬운 말(2026-12-08 사장님 선택 ① · ②) — ds-inbox-plain.js 를 node 로 직접 돌린다."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

PLAIN = Path(__file__).resolve().parents[2] / "static" / "js" / "brain" / "ds" / "ds-inbox-plain.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def _run(expr: str):
    code = ("global.window={FOMS_BRAIN_DOM:null};const p=require(" + json.dumps(str(PLAIN)) + ");"
            "process.stdout.write(JSON.stringify(" + expr + "));")
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def test_scrub_removes_codes_and_keys():
    assert _run("p.scrub('이름표 · 결정 번호 채움')") == "이름표와 결정 번호를 채웁니다"
    assert _run("p.scrub('새 용어 항목')") == "새로 정리한 용어입니다"
    assert "D8" not in _run("p.scrub('결정 번호를 확인했습니다: D8')")
    got = _run("p.scrub('기준 단계가 다르다 (D84 ③) 와 (새 4)')")
    assert "D84" not in got and "새 4" not in got and "다릅니다" in got
    assert _run("p.scrub('price-discretion 값')") == "가격 재량 값"
    assert _run("p.scrub('some-unknown-key 값')") == "값"


def test_scrub_turns_maker_words_into_plain_words():
    got = _run("p.scrub('예약 기준 답이 정본 값(예약금 · 계좌)을 글로 박았다.')")
    assert got == "예약 기준 답이 기준 값(예약금 · 계좌)을 글에 그대로 적어 두었습니다."
    got = _run("p.scrub('무몰딩 천고 한도를 네 항목이 글로 되풀이한다 — 새 규격 항목 하나를 정본으로 두고 가리킨다.')")
    assert "한 곳에만 적고 나머지는 그곳을 가리키게 합니다" in got and "정본" not in got
    assert "(새 5)" not in _run("p.scrub('승인 항목(새 5).')")


def test_gate_text_is_action_sentence():
    got = _run("p.gateText({label:'숫자 출처', text:'실패'})")
    assert "어디서 왔는지" in got and "실패" not in got


def test_confirm_shows_changing_value():
    josa = "(w,k)=>k==='i'?'이':'으로'"
    got = _run("p.confirmText('설치 가능 요일','월~토',false," + josa + ")")
    assert got == "'설치 가능 요일'이 '월~토'으로 바뀝니다. 확인했습니다"
    assert "바뀜을 확인" in _run("p.confirmText('글',  'x', true," + josa + ")")


def test_title_prefers_hangul_for_english_key():
    assert _run("p.titleOf({title:'price-discretion'})") == "가격 재량"
    assert _run("p.titleOf({title:'설치 가능 요일'})") == "설치 가능 요일"


def _josa(word: str, kind: str) -> str:
    lp = Path(__file__).resolve().parents[2] / "static" / "js" / "brain" / "ds" / "ds-inbox-linkpick.js"
    code = ("global.window={FOMS_BRAIN_DOM:{el:()=>null},FOMS_BRAIN_REVIEW:{},FOMS_DS_INBOX_KIT:{}};require(" + json.dumps(str(lp)) + ");"
            "process.stdout.write(window.FOMS_DS_INBOX_LINKPICK.josa(" + json.dumps(word) + "," + json.dumps(kind) + "));")
    return subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def test_josa_skips_non_letter_tail_and_handles_digits():
    assert _josa("월~토", "ro") == "로"
    assert _josa("월~토'", "ro") == "로"
    assert _josa("설치 가능 요일)", "i") == "이"
    assert _josa("김치 (", "eul") == "를"
    assert _josa("3", "ro") == "으로"      # 삼
    assert _josa("6'", "ro") == "으로"     # 육
    assert _josa("8", "ro") == "로"        # 팔(ㄹ)
    assert _josa("5", "i") == "가"
