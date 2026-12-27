// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 머리 줄과 알림 — wizard-factory. */

let cfg = {};

const fac = cfg && cfg.factory;

let bySheet = fac.by_sheet || {};
const UNSAVED = '아직 저장되지 않은 시트예요. [저장]한 뒤 공장을 지정해 주세요.';
let core = null;
let bar = null;
let busy = false;
// 처음 펼침 = 이 주문에 2공장 시트가 있을 때(서버가 그린 표 — 2공장만 열쇠). 화면 상태라 어디에도 저장하지 않는다.
let unfolded = Object.keys(bySheet).some(function (k) { return Number(bySheet[k]) === 2; });

function SF() { return window.FomsSheetFactory; }

function factoryOf(sheet) { return sheet && Number(bySheet[String(sheet.id)]) === 2 ? 2 : 1; }

function decorateTabs() {
  const tabbar = core.tabbar && core.tabbar();
  if (!tabbar) return;
  const sheets = core.state().sheets || [];
  Array.prototype.forEach.call(tabbar.querySelectorAll('.dws-tab'), function (tab, i) {
    tab.classList.toggle('dws-tab-has-fac', factoryOf(sheets[i]) === 2);   // "2공장" = CSS ::before(글 노드 없음)
  });
}

function syncBar() {
  if (!bar) return;
  const sheet = core.sheet && core.sheet();
  const now = factoryOf(sheet);
  Array.prototype.forEach.call(bar.querySelectorAll('[data-fac]'), function (btn) {
    btn.setAttribute('aria-pressed', Number(btn.getAttribute('data-fac')) === now ? 'true' : 'false');
    btn.disabled = !sheet || busy;
  });
  bar.setAttribute('aria-busy', busy ? 'true' : 'false');
}

function render() { decorateTabs(); syncBar(); }

function buildBar() {
  const tabrow = document.querySelector('.dws-tabrow');
  if (!fac.can_set || !tabrow) return;
  const row = document.createElement('div');
  row.className = 'dsf-toolrow dws-ui';
  row.id = 'dsf-toolrow';
  bar = document.createElement('div');
  bar.className = 'dsf-bar';
  const name = document.createElement('span');
  name.className = 'dsf-bar__label';
  name.id = 'dsf-bar-label';
  name.textContent = '공장 지정';
  const group = document.createElement('div');
  group.className = 'dsf-sel';
  group.setAttribute('role', 'group');
  group.setAttribute('aria-labelledby', 'dsf-bar-label');
  [1, 2].forEach(function (f) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'dsf-sel__b is-' + f;
    btn.setAttribute('data-fac', String(f));
    btn.setAttribute('aria-pressed', 'false');
    btn.textContent = f + '공장';
    btn.addEventListener('click', function () { choose(f); });
    group.appendChild(btn);
  });
  const hint = document.createElement('span');
  hint.className = 'dsf-bar__hint';
  hint.textContent = '고르면 바로 저장돼요. [저장]을 안 눌러도 돼요.';
  bar.appendChild(name);
  bar.appendChild(group);
  bar.appendChild(hint);
  row.appendChild(bar);
  // 탭 줄 바로 아래 '시트 도구 줄'(설계서 §8-5 · 목업 3판) — 탭 줄 자리를 빼앗지 않게 따로 둔다(V2 알림 띠 · 시트 10장).
  tabrow.parentNode.insertBefore(row, tabrow.nextSibling);
  buildFold(row);
}

/** 탭 줄 오른쪽(이미 있는 자리 — V1 [새 화면 V2 써 보기] · V2 저장 상태 칩 앞)에 [공장 지정] 펼침 단추. 새 줄을 만들지 않는다. */
function buildFold(row) {
  const side = document.getElementById('dws-v2-tabstatus');
  if (!side) return;   // 둘 자리가 없으면 지금처럼 펼친 채
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'dsf-fold';
  btn.id = 'dsf-fold';
  btn.textContent = '공장 지정';
  btn.setAttribute('aria-controls', row.id);
  btn.addEventListener('click', function () { setOpen(row, btn, !unfolded); });
  side.insertBefore(btn, side.firstChild);
  setOpen(row, btn, unfolded);
}

function setOpen(row, btn, on) {
  unfolded = !!on;
  row.hidden = !unfolded;
  btn.setAttribute('aria-expanded', unfolded ? 'true' : 'false');
}

function refocus(to) {
  const btn = bar && bar.querySelector('[data-fac="' + to + '"]');
  if (btn && btn.focus) btn.focus();   // 기다리는 동안 단추가 잠겨 초점이 빠졌다 — 누른 단추로 돌려놓는다
}

function choose(to) {
  const sheet = core.sheet && core.sheet();
  if (!sheet || busy || !SF() || factoryOf(sheet) === to) return;
  const sid = String(sheet.id);
  SF().move({
    orderId: core.orderId, item: { sheet_id: sid, factory: to }, to: to, sub: sheet.name || '', anchor: bar,
    before: function (on) { setBusy(on); if (!on) refocus(to); },
    after: function (res) {
      bySheet = res.data.factory_by_sheet || {};
      render();
      core.toast(SF().label(to) + '으로 지정했어요.');
    },
    onBlocked: function (res) {
      render();
      // 아직 자동 저장 전인 새 시트(서버가 모르는 시트) — 저장하지 않고 안내만.
      if (res.code === 'DRAWING_NOT_CURRENT' && String(res.data.sheet_id || '') === sid) {
        SF().showBlocked({ to: to, message: UNSAVED, sub: sheet.name || '', anchor: bar });
        return true;
      }
      return false;
    }
  });
}

function setBusy(on) { busy = on; syncBar(); }

function init() {
  core = window.FomsWizardCore;
  if (!core || typeof core.on !== 'function') return;
  buildBar();
  core.on('sheet', render);
  core.on('loaded', render);
  if (core.hydrated && core.hydrated()) render();
}

export {};
