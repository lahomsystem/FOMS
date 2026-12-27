"""기록 글을 다듬고 고칠 줄을 찾는다."""

from foms.areas.as_visits.service.content import sanitize_as_content_html
from foms.areas.as_visits.service.log import AS_LOG_TEXT_MAX
from foms.services.orders.order_mutation_policy import team_has_capability

# AS_LOG_RAW_MAX: 원문(sanitize 전) 상한. 위 결과 상한만 있으면 그때까지 수 MB 페이로드를
# BeautifulSoup 이 전부 파싱한다 — 파싱 자체가 비용이라 진입부에서 먼저 자른다.
# 태그·엔티티 오버헤드를 넉넉히 잡아 결과 상한의 10배.
AS_LOG_RAW_MAX = 100_000


def _guard_as_log_raw_size(raw: object) -> None:
    """sanitize 파싱 **앞**에서 원문 크기를 자른다. 초과는 ValueError(호출부에서 400)."""
    if len(str(raw or "")) > AS_LOG_RAW_MAX:
        raise ValueError("내용이 너무 깁니다.")


def _clean_as_log_text(raw: object) -> str:
    """AS 기록 본문 sanitize + 길이 검증. 위반은 ValueError(호출부에서 400)."""
    _guard_as_log_raw_size(raw)
    text = sanitize_as_content_html(raw)
    if not text:
        raise ValueError("내용을 입력해주세요.")
    if len(text) > AS_LOG_TEXT_MAX:
        raise ValueError("내용이 너무 깁니다.")
    return text


def read_verdict(data: dict) -> tuple[str, str]:
    """해결 · 미해결 요청에서 (판정, 사유)를 읽는다. 사유는 비어 있어도 된다.

    Args:
        data: 요청 본문.

    Raises:
        ValueError: 사유가 너무 길거나 판정 값이 틀렸다(호출부에서 400).
    """
    verdict = str(data.get("verdict") or "").strip().lower()
    # 빈 사유를 받아야 해서 _clean_as_log_text(빈 값 400)를 그대로 못 쓴다.
    _guard_as_log_raw_size(data.get("text"))
    text = sanitize_as_content_html(data.get("text"))
    if text and len(text) > AS_LOG_TEXT_MAX:
        raise ValueError("내용이 너무 깁니다.")
    if verdict not in ("resolved", "unresolved"):
        raise ValueError("판정은 완결(resolved)/미결(unresolved)만 허용됩니다.")
    return verdict, text


def _resolve_as_log_entry(
    log: list, log_id: str, user, *, verb: str
) -> tuple[dict | None, tuple[str, int] | None]:
    """as_log 단건 조회 + 수정/삭제 공통 권한 판정 (두 라우트가 공유하는 SSOT).

    각 라우트가 따로 판정하면 한쪽만 손봤을 때 권한 매트릭스가 갈린다 — system/legacy/
    verdict 불가와 "작성자 본인 · 관리자 · CS팀 · 회계팀"은 수정·삭제가 같아야 한다. verb 만 문구로 주입한다.

    잠금 **전** 사본으로 미리 거른다(_run_sd_mutation 을 헛돌리지 않기 위해). 잠근 뒤
    항목이 사라지는 경쟁은 apply 안에서 다시 확인한다(patch·delete 공통 계약).

    Args:
        log: ``structured_data.shipment.as_log`` 리스트(호출부가 [] 로 정규화해 넘긴다).
        log_id: 대상 항목 id.
        user: 현재 사용자(None 가능).
        verb: 사용자 문구에 넣을 동작 이름('수정' / '삭제').

    Returns:
        (항목, None) 또는 (None, (사용자 문구, HTTP 상태)).
    """
    target = next((e for e in log if isinstance(e, dict) and e.get("id") == log_id), None)
    if target is None:
        return None, ("항목을 찾을 수 없습니다.", 404)
    if target.get("legacy") is True:
        return None, (f"이전 기록은 {verb}할 수 없습니다.", 400)
    if target.get("type") == "system":
        return None, (f"시스템 기록은 {verb}할 수 없습니다.", 400)
    if target.get("type") == "verdict":
        # 판정 수는 current_as_round 파생의 근거다 — 지우거나 고치면 이미 스탬프된
        # 이후 항목들의 round 와 어긋난다. 정정은 새 판정 append.
        return None, (f"판정 기록은 {verb}할 수 없습니다. 정정은 새 판정으로 남겨주세요.", 400)
    if not _can_edit_others_as_log(user) and target.get("by_id") != (user.id if user else None):
        return None, (f"본인 · 관리자 · CS팀 · 회계팀만 {verb}할 수 있습니다.", 403)
    return target, None


def _can_edit_others_as_log(user) -> bool:
    """남이 쓴 AS 기록을 고치거나 지울 수 있는가 — 관리자 · CS팀 · 회계팀.

    영업이 접수한 AS 를 CS 가 이어받아 정리하는 게 실제 흐름인데, 작성자 본인과 관리자만
    되던 때는 CS 가 접수 글 하나 못 고쳤다. 회계팀은 CS 권한 별칭(``team_has_capability``)으로
    함께 통과한다. 영업팀은 그대로 자기 글만.
    """
    if user is None:
        return False
    if (getattr(user, "role", "") or "").upper() == "ADMIN":
        return True
    return team_has_capability(getattr(user, "team", None), ("CS",))
