// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 머리 줄과 알림 — wizard-ui-switch. */

const COOKIE = 'dws_ui';
const MAX_AGE = 60 * 60 * 24 * 365;
const PATH = '/erp/drawing-workbench';

export function current() {
  const root = document.getElementById('dws-root');
  return (root && root.getAttribute('data-ui')) === 'v2' ? 'v2' : 'v1';
}

function remember(ui) {
  document.cookie = COOKIE + '=' + ui + '; Max-Age=' + MAX_AGE + '; Path=' + PATH + '; SameSite=Lax';
}

export function go(ui) {
  if ((ui !== 'v1' && ui !== 'v2') || ui === current()) { return; }
  let core = window.FomsWizardCore, wait = Promise.resolve(true);
  if (core && core.canSave() && core.hydrated() && core.isDirty()) {
    wait = core.save({ auto: true }).then(function (ok) { return ok !== false; }, function () { return false; });
  }
  wait.then(function (ok) {
    if (!ok && core && core.isDirty() &&
      !window.confirm('고친 내용을 아직 저장하지 못했어요. 그래도 화면을 바꿀까요?\n(저장 안 된 내용은 이 브라우저에 남아서 다시 열면 복원할 수 있어요)')) {
      return;
    }
    remember(ui);
    window.location.replace(window.location.pathname);
  });
}

function init() {
  Array.prototype.forEach.call(document.querySelectorAll('[data-dws-ui-switch]'), function (btn) {
    btn.addEventListener('click', function () { go(btn.getAttribute('data-dws-ui-switch')); });
  });
}
