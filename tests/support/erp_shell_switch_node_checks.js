'use strict';
/*
 * erp-shell.js: 구역 스위치가 바뀌었거나 모듈 파일을 못 받은 탭이 조각을 끼우지 않고 문서를 통째로 여는가.
 * 스위치를 견주는 일은 진짜 foms-release-watch.js 가 한다. 판정은 tests/domains/test_switch_opens_whole_page.py.
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { boot, ORIGIN } = require('./erp_shell_sim_boot.js');

const WATCH_JS = fs.readFileSync(path.resolve(__dirname, '..', '..', 'static/js/runtime/foms-release-watch.js'), 'utf8');
const [OLD, ON, BACK] = ['R1', 'R1.areas-0a1b2c3d', 'R1.areas-99887766'];

/** 진짜 감시 스크립트에서 견주는 함수만 꺼내 온다. 새로 읽는 시계는 돌리지 않는다. */
function watchOf(page) {
  const win = { addEventListener() {}, setInterval() {}, clearTimeout() {}, setTimeout() { return 0; }, sessionStorage: { getItem: () => null, setItem() {} } };
  const document = { currentScript: { getAttribute: () => page }, addEventListener() {}, visibilityState: 'visible' };
  vm.runInNewContext(WATCH_JS, { window: win, document, navigator: {}, console, Date });
  return win.FOMS_RELEASE_WATCH;
}

/** 문서를 page 로 연 탭 하나. server 를 바꾸면 그다음 응답부터 그 스위치로 그린 것이 된다. */
function tab(page, server) {
  const o = { path: '/erp/dashboard', release: server };
  const b = boot(o);
  let reloads = 0;
  b.sandbox.FOMS_RELEASE_WATCH = watchOf(page);
  b.sandbox.location.reload = () => { reloads += 1; };
  return {
    b,
    turn: (release) => { o.release = release; },
    go: async (to) => { await b.shell.navigateByShell(ORIGIN + to); await b.drain(); },
    look: () => ({ swaps: b.swaps.length, pushes: b.pushes.length, at: b.sandbox.location.href.replace(ORIGIN, ''), reloads }),
  };
}

const S = {};
S.same = async () => { const t = tab(ON, ON); await t.go('/erp/shipment'); return t.look(); };
S.only_deploy_changed = async () => { const t = tab(OLD, 'R2'); await t.go('/erp/shipment'); return t.look(); };
S.turned_on = async () => { const t = tab(OLD, ON); await t.go('/erp/shipment?tab=day'); return t.look(); };
S.turned_back = async () => { const t = tab(ON, OLD); await t.go('/erp/shipment'); return t.look(); };
S.other_area_turned_on = async () => { const t = tab(ON, BACK); await t.go('/erp/shipment'); return t.look(); };
S.no_header = async () => { const t = tab(ON, ''); await t.go('/erp/shipment'); return t.look(); };

/** 미리 받아 둔 조각: 스위치를 바꾸기 전 것은 그대로 끼우고, 바꾼 뒤에 다시 받은 것은 통째로 연다. */
S.kept_before = async () => {
  const t = tab(OLD, OLD);
  await t.b.shell.prefetchShellFragment(ORIGIN + '/erp/shipment', { force: true });
  await t.b.drain();
  t.turn(ON);
  await t.go('/erp/shipment');
  return t.look();
};
S.kept_after = async () => {
  const t = tab(OLD, OLD);
  await t.b.shell.prefetchShellFragment(ORIGIN + '/erp/shipment', { force: true });
  t.turn(ON);
  await t.b.shell.prefetchShellFragment(ORIGIN + '/erp/shipment', { force: true }); // 바뀐 것이 없다는 답(304)
  await t.b.drain();
  const asked = t.b.calls.length;
  await t.go('/erp/shipment');
  return Object.assign(t.look(), { asked: t.b.calls.length - asked });
};

/** 뒤로 가기: 주소가 이미 그곳이라 새로 읽는다. */
S.back_button = async () => {
  const t = tab(OLD, ON);
  t.b.sandbox.location.href = ORIGIN + '/erp/shipment#row-3';
  t.b.listeners.window.popstate.forEach((fn) => fn({ state: null }));
  await t.b.drain();
  return t.look();
};

/** 모듈 파일을 못 받은 탭: 미리 받아 둔 조각이 있어도 쓰지 않는다. */
S.lost_module = async () => {
  const t = tab(ON, ON);
  await t.b.shell.prefetchShellFragment(ORIGIN + '/erp/shipment', { force: true });
  await t.b.drain();
  const asked = t.b.calls.length;
  t.b.sandbox.FOMS_LOST_MODULE = true;
  await t.go('/erp/shipment');
  return Object.assign(t.look(), { asked: t.b.calls.length - asked });
};

/** 문서 머리의 표시: 못 받은 것이 모듈일 때만 켜진다. */
S.who_leaves_the_mark = async () => {
  const head = fs.readFileSync(path.resolve(__dirname, '..', '..', 'templates/partials/shared/layout_head.html'), 'utf8');
  const code = head.slice(head.indexOf('<script>') + 8, head.indexOf('</script>')).replace(/{{[^}]*}}/g, 'false');
  const marked = (element) => {
    const window = {};
    let told = null;
    const document = { addEventListener: (name, hear, capture) => { if (name === 'error' && capture === true) told = hear; } };
    vm.runInNewContext(code, { window, document });
    told({ target: element });
    return window.FOMS_LOST_MODULE === true;
  };
  return {
    module: marked({ tagName: 'SCRIPT', type: 'module' }),
    script: marked({ tagName: 'SCRIPT', type: '' }),
    image: marked({ tagName: 'IMG' }),
    nothing: marked(null),
  };
};

(async () => {
  const out = {};
  for (const name of Object.keys(S)) out[name] = await S[name]();
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
