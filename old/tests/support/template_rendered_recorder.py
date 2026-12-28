"""화면 시험에서 렌더된 템플릿 이름을 모으는 도우미 — brain_ds 시험 여섯 곳의 복사본을 한 곳에 모았다."""

from __future__ import annotations

from contextlib import contextmanager

from flask import template_rendered


@contextmanager
def rendered(app):
    names: list[str] = []

    def record(sender, template, context, **extra):
        names.append(template.name)

    template_rendered.connect(record, app)
    try:
        yield names
    finally:
        template_rendered.disconnect(record, app)
