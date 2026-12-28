"""상담 AI 지시문 15번 — 안 된다고 안내할 때 지식에 없는 대안을 지어내지 않는다."""
from tests.support.assistant_paths import brain_instructions as bi


def test_rule_15_present_once_and_lines_joined():
    text = bi.INSTRUCTIONS
    assert text.count("\n15. 안 된다고 · 어렵다고 안내할 때 승인 지식에 없는 대안") == 1
    assert "\\\n" not in text  # 줄 잇기가 깨져 역슬래시가 남지 않았다
    assert "그것만 말하고, 없으면 원하시는 바를 말씀해 주시면 담당자가 안내드린다" in text
    # 기존 14번 바로 뒤에 붙고, 앞 규칙 번호는 그대로
    assert text.index("\n14. ") < text.index("\n15. ") < text.index("상담 글 읽는 법")


def test_rule_14_answers_each_part_separately():
    """시험 19 의 3139 — 색은 되고 슬라이딩은 안 되는데 '컬러와 도어 방식은 선택하실 수 있습니다' 로 묶어 답했다."""
    text = bi.INSTRUCTIONS
    line = text[text.index("\n14. "):text.index("\n15. ")]
    assert "안 되는 것이 하나라도 섞였으면" in line
    assert "하나씩 따로 답" not in text  # 시험 20 · 21 의 2340 — 곁들인 설명까지 물음으로 보고 넘겼다
    assert "'모두 된다' 처럼 묶어 말하지 않는다" in line


def test_photo_rule_no_file_failed_claim_and_unsure_for_bare_contact():
    """시험 19 의 3377 — 이름 · 전화와 사진만 온 AS 건에 '파일이 열리지 않았다' 며 견적을 물었다."""
    from tests.support.assistant_paths import PHOTO_RULE

    assert "'파일이 열리지 않았다' 고 쓰지 않는다" in PHOTO_RULE
    assert "견적인지 AS 인지 넘겨짚지 말고 unsure 로 넘긴다" in PHOTO_RULE


def test_rule_11_side_notes_are_not_questions():
    """시험 20 · 21 의 2340 — 데코EP 두께 지식이 있는데 곁들인 치수 설명 때문에 unsure 로 넘겼다."""
    text = bi.INSTRUCTIONS
    line = text[text.index("\n11. "):text.index("\n12. ")]
    assert "그 설명 때문에 지식으로 답할 수 있는 물음을 넘기지 않는다" in line


def test_rule_13_no_unasked_next_step_promise():
    """시험 21 의 3139 · 2431 · 2474 — 묻지 않은 '실측 때 ~' 안내를 덧붙여 약속 틀림."""
    text = bi.INSTRUCTIONS
    line = text[text.index("\n13. "):text.index("\n14. ")]
    assert "'실측 때 ~해 드린다'" in line and "다음 단계 안내는 덧붙이지 않는다" in line
