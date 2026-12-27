"""출고 AS 내용과 자재 표시 테스트 (DB 불필요)."""

from types import SimpleNamespace

from tests.support.ship_board_paths import enrich_shipment_rows
from foms.services.shipment_dashboard_display import shipment_as_content_text


def test_enrich_as_row_converts_material_log_html_to_plain_text():
    """AS 행은 as_log material 최신 항목 HTML을 개행 보존 plain text로 변환한다."""
    row = SimpleNamespace(
        id=1,
        status="AS",
        structured_data={
            "shipment": {
                "as_log": [
                    {
                        "type": "material",
                        "ts": "2026-07-20T10:00:00",
                        "text": "<div>자재 A</div><div>자재 B</div>",
                    }
                ]
            }
        },
    )

    enrich_shipment_rows([row])

    assert row.as_material_text == "자재 A\n자재 B"


def test_enrich_non_as_row_has_empty_material_text():
    """비AS 행은 as_material_text가 빈 문자열이다."""
    row = SimpleNamespace(id=2, status="RECEIVED", structured_data={})

    enrich_shipment_rows([row])

    assert row.as_material_text == ""


def test_shipment_as_content_falls_back_to_current_reception():
    sd = {
        "as_lifecycle": {"current_cycle_id": "current", "cycles": [{"cycle_id": "current"}]},
        "shipment": {
            "as_content": "이전 접수 내용",
            "as_log": [
                {"type": "memo", "cycle_id": "previous", "text": "지난 AS 메모"},
                {"type": "memo", "text": "건 구분 전 메모"},
                {"type": "reception", "cycle_id": "current", "text": "수정한 접수 내용"},
            ],
        },
    }

    assert shipment_as_content_text(sd) == "수정한 접수 내용"


def test_shipment_as_content_includes_memo_from_before_legacy_bridge():
    sd = {
        "as_lifecycle": {
            "current_cycle_id": "current",
            "cycles": [{"cycle_id": "current", "origin": "LEGACY_BRIDGE"}],
        },
        "shipment": {
            "as_content": "최초 접수 내용",
            "as_log": [{"type": "memo", "text": "전환 전 교체 메모"}],
        },
    }

    assert shipment_as_content_text(sd) == "전환 전 교체 메모"
