"""시공 화면에서 일부러 고쳐 적은 태그. 옛 화면을 이대로 바꾸면 새 화면과 글자까지 같아야 한다.

인라인 모양은 ``frontend/construction_home/css/pc-filters.css`` 의 클래스로, 인라인 움직임은 스크립트의 듣기로 옮겼다.
"""
from __future__ import annotations

import re

_SUBMIT = 'onchange="this.form.submit()"'
_CHECK = f'style="width: 1.1em; height: 1.1em; cursor: pointer;" {_SUBMIT}'

#: 옛 글자 → 새 글자.
_REWRITTEN = (
    ('erp-dashboard-filters w-100 bg-white" style="border-top: 1px solid #e9ecef; border-bottom-left-radius: 8px; '
     'border-bottom-right-radius: 8px; padding: 0.75rem 1.25rem;"', 'erp-dashboard-filters foms-cons-filters w-100 bg-white"'),
    ('flex-nowrap" style="color: #6c757d; font-weight: 600; font-size: 0.95rem;"', 'flex-nowrap foms-cons-filters__name"'),
    ('input-group-sm" style="width: auto; flex: 1; min-width: 200px; max-width: 320px;"', 'input-group-sm foms-cons-filters__search"'),
    *((f'form-select form-select-sm" name="{name}" style="width: auto; min-width: 110px;" {_SUBMIT}',
       f'form-select form-select-sm foms-cons-filters__select" name="{name}" data-cons-filter-submit') for name in ("stage", "team")),
    *((f'form-check-input m-0" type="checkbox" value="1" id="{name}"', f'form-check-input m-0 foms-cons-filters__check" type="checkbox" value="1" id="{name}"')
      for name in ("f-urgent", "f-has-alert")),
    (_CHECK, "data-cons-filter-submit"),
    *((f'fw-semibold" for="{name}" style="font-size: 0.9rem; cursor: pointer; padding-top: 2px;"', f'fw-semibold foms-cons-filters__check-name" for="{name}"')
      for name in ("f-urgent", "f-has-alert")),
    ('class="border rounded p-3" style="border-style: dashed !important; background-color: #f8f9fa;"', 'class="foms-cons-photo-box rounded p-3"'),
    ('class="progress" style="height: 18px;"', 'class="progress foms-cons-progress"'),
    ('role="progressbar" style="width: 0%"', 'role="progressbar"'),
    *((f' onclick="{name}()"', "") for name in ("submitConstructionComplete", "submitConstructionReupload", "submitAsAccept")),
    ('style="display:none" aria-hidden="true"', 'hidden aria-hidden="true"'),
    ('data-foms-notif-badge hidden style="display: none;"', "data-foms-notif-badge hidden"),
    ('class="erp-lahom-logo ms-1"', 'class="foms-cons-brand-logo ms-1"'),
)
#: 여는 단추가 없어 아무도 볼 수 없던 알림 칸. 새 화면에는 없다.
_CLOSED_PANEL = re.compile(r'<!-- 알림 패널 -->\s*<div id="notification-panel".*?알림이 없습니다\.</div>\s*</div>\s*</div>', re.S)


def as_new(old_html: str) -> str:
    """옛 화면의 글자를 새 화면이 적는 대로 바꾼다."""
    for before, after in _REWRITTEN:
        old_html = old_html.replace(before, after)
    return _CLOSED_PANEL.sub("", old_html)
