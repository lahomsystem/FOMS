"""판 번호를 꼭 받을지 정하는 설정이 옛것과 같은지 본다."""

from __future__ import annotations

import pytest
from flask import Flask

from foms.areas.order_save.routes import if_match as new
from foms.services.orders import revision as old


def test_setting_name_is_the_same() -> None:
    assert new.IF_MATCH_ENFORCED_CONFIG == old.IF_MATCH_ENFORCED_CONFIG


@pytest.mark.parametrize("config", [{}, {"REV_IF_MATCH_ENFORCED": True}, {"REV_IF_MATCH_ENFORCED": False},
                                    {"REV_IF_MATCH_ENFORCED": "0"}, {"REV_IF_MATCH_ENFORCED": None}])
def test_same_answer_in_an_app(config: dict[str, object]) -> None:
    app = Flask("if_match")
    app.config.update(config)
    with app.app_context():
        assert new.if_match_enforced() is old.if_match_enforced()


def test_off_outside_an_app() -> None:
    assert new.if_match_enforced() is old.if_match_enforced() is False
