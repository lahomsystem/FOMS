"""ops 승인 화면: uuid 모양이 아닌 approval_id 는 DB 에 닿기 전에 404."""
from __future__ import annotations

import uuid

import pytest
from werkzeug.exceptions import NotFound

from tests.support.operations_paths import _normalize_approval_id


def test_valid_uuid_is_returned_canonical():
    value = uuid.uuid4()
    assert _normalize_approval_id(str(value)) == str(value)
    assert _normalize_approval_id(str(value).upper()) == str(value)


@pytest.mark.parametrize("bad", ["abc", "", "1234", "not-a-uuid", "../etc/passwd"])
def test_non_uuid_is_404(bad):
    with pytest.raises(NotFound):
        _normalize_approval_id(bad)
