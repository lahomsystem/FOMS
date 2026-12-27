// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-chrome. */

let api = null;
let els = {};
let ZOOMS = [50, 70, 100, 150];
const TALK = { button: 1, mode: 1, banner: 1, unpin: 1, unpick: 1, style: 1, size: 1 };
const FAIL = { removed: 1, added: 1, batch: 1, late: 1, trimmed: 1, moved: 1, text: 1, pin: 1 };
const TPL = { band: '사진·상세를 위에', column: '사진·상세를 왼쪽에' }; // v2-right.js 틀 고르기와 같은 이름

function $(id) { return document.getElementById(id); }

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) { n.className = cls; }
  if (text != null) { n.textContent = text; }
  return n;
}

function btn(label, cls, onClick) {
  const b = el('button', 'dws-v2-banner-btn' + (cls ? ' ' + cls : ''), label);
  b.type = 'button';
  b.addEventListener('click', onClick);
  return b;
}

function closeMore() {
  if (els.moreMenu) { els.moreMenu.hidden = true; }
  if (els.more) { els.more.setAttribute('aria-expanded', 'false'); }
}

function wireMore() {
  if (!els.more || !els.moreMenu) { return; }
  els.more.addEventListener('click', function (e) {
    e.stopPropagation();
    const open = els.moreMenu.hidden;
    els.moreMenu.hidden = !open;
    els.more.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  document.addEventListener('click', function (e) {
    const item = e.target.closest('[data-v2-for]');   // PNG 단추 · ⋯ 메뉴 항목 = 원래 단추를 눌러 준다(처리 · 잠금 그대로)
    if (item) {
      closeMore();
      const target = $(item.getAttribute('data-v2-for'));
      if (target && !target.disabled) { target.click(); }
      return;
    }
    if (!e.target.closest('.dws-v2-more')) { closeMore(); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closeMore(); } });
}

function wireDrop() {
  const d = els.drop;
  if (!d) { return; }
  d.addEventListener('click', function () { api.core.pickFiles(); });
  d.addEventListener('dragover', function (e) { e.preventDefault(); e.stopPropagation(); d.classList.add('dws-v2-drop-on'); });
  d.addEventListener('dragleave', function () { d.classList.remove('dws-v2-drop-on'); });
  d.addEventListener('drop', function (e) {
    e.preventDefault();
    e.stopPropagation();
    d.classList.remove('dws-v2-drop-on');
    const files = e.dataTransfer && e.dataTransfer.files;
    if (files && files.length) { api.core.addFiles(files); }
  });
}

function wireZoom() {
  const z = els.zoom;
  if (!z) { return; }
  z.addEventListener('change', function () {
    if (z.value === 'fit') { api.core.fitZoom(); } else if (z.value !== 'cur') { api.core.setZoom(parseInt(z.value, 10) / 100); }
    api.refresh();
  });
}

export function init(a) {
  api = a;
  els.banner = $('dws-v2-banner');
  els.drop = $('dws-v2-drop');
  els.zoom = $('dws-v2-zoom');
  els.more = $('dws-v2-more');
  els.moreMenu = $('dws-v2-more-menu');
  els.sub = $('dws-customer');
  const chip = $('dws-save-status'), holder = $('dws-v2-tabstatus');
  if (chip && holder) { holder.appendChild(chip); }   // K2: 탭 줄 오른쪽 '자동 저장됨 10:42'
  Array.prototype.forEach.call(document.querySelectorAll('[data-v2-mode]'), function (b) {
    b.addEventListener('click', function () { api.setMode(b.getAttribute('data-v2-mode'), true); });   // [자동 배치] = 지금 그림으로 다시 놓기
  });
  wireMore();
  wireDrop();
  wireZoom();
  const wrap = $('dws-stage-wrap');
  if (wrap && window.ResizeObserver) { new window.ResizeObserver(function () { fitWidths(); renderZoom(); }).observe(wrap); }   // Ctrl+휠 확대도 따라간다
}

/** 끌어 놓기 칸 · 범례 폭 = 종이 폭(확대 비율 따라). 알림 띠는 탭 줄에 있다. */
function fitWidths() {
  const wrap = $('dws-stage-wrap'), w = wrap ? wrap.offsetWidth : 0;
  if (!w) { return; }
  [els.drop, document.querySelector('.dws-v2-legend')].forEach(function (n) { if (n) { n.style.width = w + 'px'; } });
}

function imageCount(sheet) { return (sheet.objects || []).filter(function (o) { return o.type === 'image'; }).length; }

/** 배치 결과 알림 글('' = 말하지 않음). d = FomsV2Plan.diff 결과(null = 놓을 자리 없음), removed = 지운 그림 수, freed = 겹쳐 푼 고정 그림 수. */
export function arrangeText(reason, d, plan, removed, freed) {
  const fixed = Object.keys((plan && plan.g && plan.g.fixed) || {}).length, stay = (plan && plan.stay) || 0;
  const pin = (freed ? ' · 서로 겹친 고정 그림 ' + freed + '장은 풀어 다시 놓았어요' : '') +
    (fixed ? ' · 고정된 그림 ' + fixed + '장은 그 자리에 두었어요([고정 풀고 모두 다시])' : '') +
    (stay ? ' · 그림 밖 메모 ' + stay + '개는 비켜 놓았어요' : '');
  if (!d) {
    if (!TALK[reason] && !FAIL[reason]) { return ''; }
    return '칸에 놓을 자리가 없어요 — ' + (fixed ? '고정된 그림 ' + fixed + '장이 자리를 차지해요 · [고정 풀고 모두 다시]'
      : (stay ? '그림 밖 메모 ' + stay + '개가 자리를 차지해요 · 옮기거나 지워 주세요' : '그림을 줄이거나 시트를 2장으로 나눠 주세요'));
  }
  if (reason === 'removed') { return d.n ? (removed ? '그림 ' + removed + '장을 빼고 ' : '') + '남은 그림을 다시 놓았어요 · 되돌리기 Ctrl+Z' : ''; }
  if (reason === 'moved') { return d.n ? '옮긴 그림을 비켜 나머지 ' + d.n + '장을 다시 놓았어요 · 되돌리기 Ctrl+Z' : ''; }
  if (reason === 'pin') { return '옮긴 글자를 고정했어요 — 다시 배치해도 그 자리예요' + (d.n ? ' · 그림 ' + d.n + '장은 비켜 놓았어요' : '') + ' · 풀기 [고정 풀고 모두 다시]'; }
  if (!TALK[reason]) { return ''; }
  if (reason === 'unpick') { return '추천 틀(' + TPL[plan.out.best] + ')로 ' + (d.any ? '다시 놓았어요 · 되돌리기 Ctrl+Z' : '이미 놓여 있어요') + pin; }
  if (!d.any) { return '이미 칸에 맞게 놓여 있어요' + pin + (plan.pick ? ' · 고른 틀: ' + TPL[plan.pick] : ''); }
  return (d.n ? '그림 ' + d.n + '장을 칸에 맞춰 ' + (reason === 'banner' ? '정리했어요' : '다시 놓았어요') : '칸에 맞춰 정리했어요') + ' · 되돌리기 Ctrl+Z' + pin;
}

function renderBanner(view) {
  const b = els.banner, sheet = view.sheet, plan = view.plan;
  if (!b) { return; }
  b.textContent = '';
  b.className = 'dws-v2-banner dws-ui';
  if (!sheet || !plan) { b.hidden = true; return; }
  b.hidden = false;
  const core = api.core, editable = core.canSave();
  function line(strong, rest, tone) {
    b.classList.add('dws-v2-banner-' + tone);
    b.appendChild(el('strong', 'dws-v2-banner-strong', strong));
    if (rest) { b.appendChild(el('span', 'dws-v2-banner-text', rest)); }
    b.title = strong + (rest ? ' — ' + rest : '');   // 탭 줄이 좁으면 설명이 '…'로 줄어든다 — 마우스를 올리면 다 보인다
  }
  const n = imageCount(sheet), g = plan.g, arr = view.arranged && view.arranged.sheetId === sheet.id ? view.arranged : null;
  if (!n) { line('그림을 끌어 놓으세요', '아래 칸에 스케치업 그림을 끌어 놓거나 붙여넣으면 종류를 알아보고 칸에 넣어요', 'gray'); return; }
  if (!plan.laid) {
    line('예전 화면에서 놓은 그대로예요', '칸으로 정리하면 칸마다 이름이 붙고 그림이 커져요', 'blue');
    if (editable) { b.appendChild(btn('칸으로 정리하기', 'dws-v2-banner-main', function () { api.arrange('banner', { undo: true, photo: true }); })); }
    return;
  }
  const res = plan.out[plan.template] || plan.out[plan.out.best];
  const low = view.minPct != null && view.minPct < window.FomsV2Layout.CROWD_PCT;
  const tiny = res && res.minText != null && res.minText < window.FomsV2Layout.MIN_TEXT;
  const after = low ? window.FomsV2Plan.afterPct(plan, view.pct) : null;
  if (after != null && after >= window.FomsV2Layout.CROWD_PCT && !tiny) {   // 낡은 배치 — 나누지 않아도 다시 놓으면 커진다
    line('가장 작은 그림이 ' + Math.round(view.minPct * 100) + '%예요', '다시 자동 배치하면 ' + Math.round(after * 100) + '%로 커져요 — 시트를 나누지 않아도 돼요', 'blue');
    if (editable) { b.appendChild(btn('다시 자동 배치', 'dws-v2-banner-main', function () { api.arrange('button', { undo: true, photo: true }); })); }
  } else if (low || tiny) {
    line(low ? '가장 작은 그림이 ' + Math.round(view.minPct * 100) + '%예요' : '치수 글자가 ' + Math.floor(res.minText) + 'px 로 작아요',
      '시트 2장으로 나누면 그림이 커져요', 'orange');
    if (editable) { b.appendChild(btn('시트 2장으로 나누기', 'dws-v2-banner-main', function () { api.split(); })); }
  } else {
    const pics = g.main.length + g.iso.length + g.detail.length + g.plan.length + g.unsorted.length;
    line('그림 ' + pics + '장' + (g.photo.length ? ' + 실측 사진 ' + g.photo.length + '장' : ''),
      '컴퓨터가 종류를 알아보고 칸에 넣었어요 · 확인 필요 ' + g.unsorted.length + '장', 'green');
  }
  if (arr && editable) { b.appendChild(btn('되돌리기', '', function () { core.undo(); })); }
}

function renderZoom() {
  const z = els.zoom;
  if (!z) { return; }
  const pct = Math.round(api.core.zoom() * 100), cur = z.querySelector('option[value="cur"]');
  if (cur) { cur.textContent = '화면 ' + pct + '%'; }
  z.value = ZOOMS.indexOf(pct) >= 0 ? String(pct) : 'cur';
}

export function render(view) {
  renderBanner(view);
  renderZoom();
  fitWidths();
  Array.prototype.forEach.call(document.querySelectorAll('[data-v2-mode]'), function (b) {
    const on = b.getAttribute('data-v2-mode') === view.mode;
    b.classList.toggle('dws-v2-mode-on', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  if (els.sub && view.sheet) {
    const f = view.sheet.form || {}, bits = [String(f.product_name || '').trim(), f.construction_date ? '시공 ' + String(f.construction_date).trim() : '']
      .filter(Boolean);
    els.sub.textContent = '(' + api.core.customer() + ')' + (bits.length ? ' ' + bits.join(' · ') : '');
  }
}

/** 사진 한 장 점수 — 색 섞임(Hasler–Süsstrunk) + 밝기 퍼짐 + 가로 사진 · 지금 제품 사진 덤. 못 읽으면 -1. */
function scorePhoto(p, productIndex) {
  return new Promise(function (resolve) {
    let img = new Image(), done = false;
    const timer = window.setTimeout(function () { if (!done) { done = true; resolve(-1); } }, 6000);
    function finish(v) { if (!done) { done = true; window.clearTimeout(timer); resolve(v); } }
    img.onload = function () {
      try {
        const c = document.createElement('canvas'), W = 48, H = 48, n = W * H;
        c.width = W; c.height = H;
        const x = c.getContext('2d');
        x.drawImage(img, 0, 0, W, H);
        let d = x.getImageData(0, 0, W, H).data, srg = 0, syb = 0, qrg = 0, qyb = 0, sl = 0, ql = 0;
        for (let i = 0; i < d.length; i += 4) {
          const rg = d[i] - d[i + 1], yb = 0.5 * (d[i] + d[i + 1]) - d[i + 2], l = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
          srg += rg; syb += yb; qrg += rg * rg; qyb += yb * yb; sl += l; ql += l * l;
        }
        const mrg = srg / n, myb = syb / n, ml = sl / n;
        const cf = Math.sqrt(Math.max(0, qrg / n - mrg * mrg) + Math.max(0, qyb / n - myb * myb)) + 0.3 * Math.sqrt(mrg * mrg + myb * myb);
        const spread = Math.sqrt(Math.max(0, ql / n - ml * ml));
        finish(cf / 100 + spread / 64 + (img.naturalWidth > img.naturalHeight ? 0.3 : 0) +
          (productIndex != null && p.item_index === productIndex ? 0.5 : 0));
      } catch (e) { finish(-1); }
    };
    img.onerror = function () { finish(-1); };
    img.src = p.thumb_url || '';
  });
}

export function pickPhoto(photos) {
  const list = (photos || []).filter(function (p) { return p && p.key && p.thumb_url; }).slice(0, 12);
  const sh = api && api.core.sheet(), idx = sh && typeof sh.product_index === 'number' ? sh.product_index : null;
  if (!list.length) { return Promise.resolve(null); }
  return Promise.all(list.map(function (p) { return scorePhoto(p, idx); })).then(function (scores) {
    let best = -1, at = -1;
    scores.forEach(function (s, i) { if (s > best) { best = s; at = i; } });
    return at >= 0 && best >= 0 ? list[at] : null;
  });
}
