/** 도면 작업판 목록 — workbench-board-actions. */

const D = window.FomsB4Data;
const R = window.FomsB4Render;

const ROOT_SEL = '.b4-root[data-board-rows]';

function say(root, text) {
  const el = root.querySelector('[data-b4-dmsg]') || root.querySelector('[data-b4-toast]');
  if (el) el.textContent = text;
}

function findRow(ctx, id) {
  let hit = null;
  ctx.all.forEach(function (r) { if (r.id === id) hit = r; });
  return hit;
}

function onClick(root, ctx, e) {
  const t = e.target.closest('button, a');
  if (!t || !root.contains(t)) return;
  const S = ctx.S;
  const ds = t.dataset;
  if (t.hasAttribute('data-b4-mine')) { S.mine = !S.mine; R.render(root, ctx); return; }
  if (ds.st2) { S.hide[ds.st2] = !S.hide[ds.st2]; R.render(root, ctx); return; }
  if (ds.k) { S.key = ds.k; R.render(root, ctx); return; }
  if (ds.day) { S.day = ds.day; R.render(root, ctx); return; }
  if (t.hasAttribute('data-b4-prodonly')) {
    // 생산 중만 보기 — 다른 단계 칸을 끄고 생산 넘어감 칸만 남긴다(단계 단추로 다시 켤 수 있다).
    Object.keys(D.ST).forEach(function (st) { S.hide[st] = st !== 'PRODUCTION'; });
    R.render(root, ctx);
    return;
  }
  if (t.hasAttribute('data-b3mine')) { S.b3mine = !S.b3mine; R.render(root, ctx); return; }
  if (ds.o4) {
    S.sel = Number(ds.o4);
    R.render(root, ctx);
    const card = root.querySelector('[data-o4="' + Number(ds.o4) + '"]');
    if (card) card.focus();
    return;
  }
  if (ds.assign) {
    const id = Number(ds.assign);
    if (typeof window.openSingleAssignModal === 'function') {
      say(root, D.MSG.ASSIGN);
      window.openSingleAssignModal(id);
    } else {
      const row = findRow(ctx, id);
      if (row) window.location.href = R.safeUrl(row.url);
    }
    return;
  }
  if (ds.a) {
    const r = findRow(ctx, Number(ds.a));
    if (r && ctx.meta.role !== 'SALES') say(root, D.MSG[r.st] || '');
    // 링크 기본 동작(상세 화면 열기)은 그대로 둔다.
  }
}

function onKey(root, ctx, e) {
  const input = e.target;
  if (!input || !input.hasAttribute || !input.hasAttribute('data-b4-q')) return;
  if (e.key !== 'Enter' || e.isComposing) return;
  e.preventDefault();
  // 판 안 찾기는 글을 칠 때마다 이미 걸러진다(onInput). Enter 는 자판만 내린다.
  input.blur();
}

function onInput(root, ctx, e) {
  const input = e.target;
  if (!input || !input.hasAttribute || !input.hasAttribute('data-b4-q')) return;
  ctx.S.q = input.value;
  R.render(root, ctx);
}

// 판 높이 — 위 머리 줄 · 날짜 줄 · 아래 알림 줄 높이를 재서 판이 창 바닥에 딱 닿게 한다(CSS --b4-main-top).
function fit(root) {
  const main = root.querySelector('.b4-main');
  if (!main) return;
  const box = main.getBoundingClientRect();
  // 판 아래 알림 줄(b4-toast) 높이까지 빼야 판 전체가 한 화면에 들어온다.
  const below = root.getBoundingClientRect().bottom - box.bottom;
  root.style.setProperty('--b4-main-top', Math.round(box.top + (window.scrollY || 0) + below) + 'px');
}

function fitAll() {
  document.querySelectorAll(ROOT_SEL).forEach(fit);
}

function bind(root) {
  if (!root || root.getAttribute('data-b4-bound') === '1') return;
  root.setAttribute('data-b4-bound', '1');
  const meta = D.safeJsonParse(root.getAttribute('data-board-meta'), null) || {};
  const rows = D.safeJsonParse(root.getAttribute('data-board-rows'), []);
  const ctx = { meta: meta, all: D.prepare(rows, meta), S: D.loadState() };
  const input = root.querySelector('[data-b4-q]');
  if (input) input.value = ctx.S.q || '';
  root.addEventListener('click', function (e) { onClick(root, ctx, e); });
  root.addEventListener('keydown', function (e) { onKey(root, ctx, e); });
  root.addEventListener('input', function (e) { onInput(root, ctx, e); });
  try {
    R.render(root, ctx);
    fit(root);
  } catch (err) {
    say(root, '판을 그리지 못했어요. 화면을 새로 고쳐 주세요.');
    if (window.console) window.console.error('[drawing-board-b4]', err);
  }
}

function init() {
  document.querySelectorAll(ROOT_SEL).forEach(bind);
}
