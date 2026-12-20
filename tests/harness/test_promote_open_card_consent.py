"""운영 올리기 점검 — 사장님 평소 말을 허락으로 치는 규칙 시험(설계서 [E3] 5 · 6항, 12-15 고침).

장치 · 도우미는 `test_promote_open_card.py` 의 것을 같이 쓴다. 가짜 입력만 쓴다.
"""

from __future__ import annotations

import pytest
from test_promote_open_card import EARLY, OTHER, SID, big_card_with_commit, env, gate_rows  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import promote_open_card as poc


@pytest.mark.parametrize("kind,text", [
    ("answer", "운영까지 올리기"),
    ("answer", "운영 서버에도 올리기 (권함)"),
    ("answer", "운영에도 올리기 (추천)"),
    ("answer", "이 수정만 지금 운영에 (추천)"),
    ("answer", "시험 통과하면 바로 운영에 (추천)"),
    ("answer", "끄고 운영에 올리기 (추천)"),
    ("prompt", "운영에도 바로 올려 줘"),
    ("prompt", "운영에도 0.3.2 올려 줘"),
    ("prompt", "이상없으면 운영에 올려"),
    ("prompt", "production 에 push 해"),
])
def test_owner_words_in_this_window_count_as_consent(env, kind, text):
    root, sha, card = big_card_with_commit(env)
    pick = card.prompt(text) if kind == "prompt" else card.ask("", picked=text)
    assert poc.check(root, [sha]).code == 0 and gate_rows() == []
    forces = [r for r in card.events() if r["k"] == "force"]
    assert len(forces) == 1 and forces[0]["pick"] == pick


@pytest.mark.parametrize("kind,text", [
    ("answer", "넘기고 올리기 (추천)"),          # 운영 낱말이 없다 — 물음 글은 총괄이 쓴 것이라 안 본다
    ("answer", "올리고 거리도 지금 한 번 재기"),
    ("answer", "운영 화면에서 내가 확인"),
    ("prompt", "운영에는 아직 올리지 마"),
    ("prompt", "운영 안 올려"),
    ("prompt", "운영은 나중에 올려"),
    ("prompt", "운영 말고 스테이징에만 올려"),
    ("prompt", "운영 반영 했으면 ,찌꺼기 정리 하고 세션 마무리 해"),
    ("prompt", "lahom-production.up.railway.app/erp/production/home 에서 안 받게 바꿔"),
    ("prompt", "hotfix 해 줘"),
    ("prompt", "운영 반영 상태 확인해"),             # 상태를 묻는 말(12-15 총괄 확인에서 잡힘)
    ("prompt", "운영 배포 어디까지 됐는지 알려 줘"),
])
def test_owner_words_without_consent_still_stop(env, kind, text):
    root, sha, card = big_card_with_commit(env)
    card.prompt(text) if kind == "prompt" else card.ask("", picked=text)
    assert poc.check(root, [sha]).code == 4


def test_consent_before_last_promotion_does_not_count(env):
    root, sha, card = big_card_with_commit(env)
    card.ask("", picked="운영에도 올리기 (추천)")
    env.mp.setattr(ol, "now_kst", lambda: "2026-12-11T09:05:00+09:00")
    ol.append(ol.tasks_root() / "_sessions" / SID / "state.jsonl", "promoted", "test")
    assert poc.check(root, [sha]).code == 4
    env.mp.setattr(ol, "now_kst", lambda: "2026-12-11T09:10:00+09:00")
    card.prompt("운영에 올려 줘")
    assert poc.check(root, [sha]).code == 0


def test_consent_in_another_window_does_not_count(env):
    root, sha, card = big_card_with_commit(env)
    other = ol.tasks_root() / "_sessions" / OTHER / "owner.jsonl"
    ol.append(other, "prompt", "test", prompt_id="p", text="운영에 올려 줘")
    assert poc.check(root, [sha]).code == 4


def test_hotfix_prompt_counts_as_consent_only_for_later_commits(env):
    root, sha, card = big_card_with_commit(env)  # 커밋(12:00)이 글(09:00)보다 뒤
    card.prompt("핫픽스 로그인 단추가 안 눌려요")
    assert poc.check(root, [sha]).code == 0


def test_hotfix_prompt_after_commit_is_not_consent(env):
    root, sha, card = big_card_with_commit(env, EARLY)  # 커밋(08:00)이 글(09:00)보다 앞선다
    card.prompt("핫픽스 로그인 단추가 안 눌려요")
    assert poc.check(root, [sha]).code == 4
