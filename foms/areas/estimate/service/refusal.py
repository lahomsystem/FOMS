"""견적을 고치거나 보여 주지 않고 돌려보내는 까닭."""
from __future__ import annotations


class EstimateRefusedError(Exception):
    """화면에 그대로 보일 글을 담는다. 주소는 200 과 `success: false` 로 답한다."""


class HiddenFromFreelancerError(EstimateRefusedError):
    """프리랜서에게 남의 것이거나 없는 것. 어느 쪽인지 모르게 똑같이 404 로 답한다."""
