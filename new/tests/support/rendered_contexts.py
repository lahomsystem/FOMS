"""화면 시험에서 렌더된 템플릿의 컨텍스트를 모으는 도우미 — 도면 시험 네 곳의 복사본을 한 곳에 모았다."""

from __future__ import annotations

from contextlib import contextmanager

from flask import template_rendered


@contextmanager
def captured(app):
    recorded = []

    def record(sender, template, context, **extra):
        recorded.append(context)

    template_rendered.connect(record, app)
    try:
        yield recorded
    finally:
        template_rendered.disconnect(record, app)
