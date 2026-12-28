/** 예전 화면(v1)과 그림을 저절로 놓는 화면(v2)을 갈아탄다. 고른 것은 이 브라우저에 1년 동안 남는다. */

/** 마법사 창구(`core/core.ts`) 가운데 갈아탈 때 쓰는 것. */
export interface SwitchCore {
  canSave(): boolean;
  hydrated(): boolean;
  isDirty(): boolean;
  save(options: { auto: boolean }): Promise<boolean>;
}

const COOKIE = 'dws_ui';
const MAX_AGE = 60 * 60 * 24 * 365;
const PATH = '/erp/drawing-workbench';

function current(): 'v1' | 'v2' {
  const root = document.getElementById('dws-root');
  return (root && root.getAttribute('data-ui')) === 'v2' ? 'v2' : 'v1';
}

function remember(ui: string): void {
  document.cookie = COOKIE + '=' + ui + '; Max-Age=' + MAX_AGE + '; Path=' + PATH + '; SameSite=Lax';
}

/** 고치던 것을 자동 저장하고 같은 주문을 다시 연다. 저장하지 못했으면 묻는다. */
function go(core: SwitchCore, ui: string | null): void {
  if ((ui !== 'v1' && ui !== 'v2') || ui === current()) { return; }
  let wait = Promise.resolve(true);
  if (core.canSave() && core.hydrated() && core.isDirty()) {
    wait = core.save({ auto: true }).then(function (ok) { return ok !== false; }, function () { return false; });
  }
  void wait.then(function (ok) {
    if (!ok && core.isDirty() &&
      !window.confirm('고친 내용을 아직 저장하지 못했어요. 그래도 화면을 바꿀까요?\n(저장 안 된 내용은 이 브라우저에 남아서 다시 열면 복원할 수 있어요)')) {
      return;
    }
    remember(ui);
    window.location.replace(window.location.pathname);
  });
}

export function initUiSwitch(core: SwitchCore): void {
  document.querySelectorAll('[data-dws-ui-switch]').forEach(function (btn) {
    btn.addEventListener('click', function () { go(core, btn.getAttribute('data-dws-ui-switch')); });
  });
}
