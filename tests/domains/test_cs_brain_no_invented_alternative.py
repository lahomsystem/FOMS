"""상담 AI 지시문 15번 — 안 된다고 안내할 때 지식에 없는 대안을 지어내지 않는다."""
from foms.services.cs_agent import brain_instructions as bi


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
    assert "여러 가지를 한꺼번에 물으면 하나씩 따로 답하고" in line
    assert "'모두 된다' 처럼 묶어 말하지 않는다" in line


def test_photo_rule_no_file_failed_claim_and_unsure_for_bare_contact():
    """시험 19 의 3377 — 이름 · 전화와 사진만 온 AS 건에 '파일이 열리지 않았다' 며 견적을 물었다."""
    from foms.services.cs_agent.brain_photos import PHOTO_RULE

    assert "'파일이 열리지 않았다' 고 쓰지 않는다" in PHOTO_RULE
    assert "견적인지 AS 인지 넘겨짚지 말고 unsure 로 넘긴다" in PHOTO_RULE
