/**
 * 협력사 명세서 한 장 — 아이콘 단추 · 가로 고치기(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §7).
 *
 * partner-statement-edit.js 가 bind() 로 묶은 뒤 줄마다 decorate() 를 한 번 부른다.
 * - icon(): 연필(단가 · 옵션) · 자(가로) 아이콘 단추. 이름은 title + aria-label.
 * - decorate(): 자 단가 줄에 자 아이콘 · "가로 −680" 배지 · 줄 아래 펼침 칸(빼기 · 이유 · 빠른 단추 · 빼지 않음).
 *   자수 · 금액은 서버가 돌려준 값만 보이고, 치는 동안에는 계산 가로(뺄셈)만 미리 보인다.
 * - lost(): 다시 계산 · 옵션 고치기 뒤 확인할 값 안내(응답 lost_edits: 풀린 값 · 옮겨 붙인 값). 글은 textContent 로만 넣는다.
 */
window.FomsStatementWidth = (function () {
  'use strict';

  var ctx = null;
  var open = {};   // 펼친 줄(ref) — 다시 그려도 열린 채로 둔다
  var drafts = {}; // 치는 중인 값(ref → {minus, reason}) — 저장 응답으로 다시 그려도 잃지 않게
  var saving = {};    // 저장 중인 줄(ref) — 한 줄은 한 번에 하나만 저장한다
  var queued = {};    // 저장 중에 생긴 다음 저장(ref → [빼기, 이유]) — 마지막 것 하나만 남긴다
  var composing = {}; // 이유 칸에 한글 조합 중인 줄 — 조합이 끝나기 전에 표를 다시 그리지 않는다
  var waiters = {};
  var ICONS = { pen: 'fa-pen', ruler: 'fa-ruler-horizontal', cog: 'fa-cog' };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = String(text);
    return node;
  }

  function won(n) { return Number(n).toLocaleString('ko-KR'); }

  function mark(node, kind, title) {
    var i = el('i', 'fas ' + ICONS[kind]);
    i.setAttribute('aria-hidden', 'true');
    node.classList.add('foms-pse__ico');
    node.title = title;
    node.setAttribute('aria-label', title);
    node.appendChild(i);
    return node;
  }

  /** 아이콘 단추 — 누르는 동안 잠가 두 번 눌림을 막는다. handler 는 async 여도 된다. */
  function icon(kind, title, handler, on) {
    var b = mark(el('button', on ? 'is-on' : ''), kind, title);
    b.type = 'button';
    b.addEventListener('click', async function () {
      b.disabled = true;
      try { await handler(); } finally { b.disabled = false; }
    });
    return b;
  }

  /** 도면 가로 — 새 칸 width, 옛 줄은 근거 글 맨 앞 "가로 3,420 ÷ 300" 에서(서버와 같은 규칙). */
  function drawingWidth(line) {
    if (line.width != null) return Number(line.width);
    var m = /^가로 ([\d,]+)/.exec(line.basis || '');
    return m ? Number(m[1].replace(/,/g, '')) : null;
  }

  function canAdjust(line) {
    return line.unit === '자' && line.source !== 'custom' && (line.width != null || /^가로 /.test(line.basis || ''));
  }

  function lost(data) {
    var list = (data && data.lost_edits) || [];
    if (list.length) ctx.status('다시 계산하면서 확인할 값이 있습니다:' + list.join(' / '));
  }

  function whenIdle(ref) {
    if (!composing[ref]) return Promise.resolve();
    return new Promise(function (done) { (waiters[ref] = waiters[ref] || []).push(done); });
  }

  function endCompose(ref) {
    delete composing[ref];
    (waiters[ref] || []).forEach(function (done) { done(); });
    delete waiters[ref];
  }

  function busy(ref, on) {
    var tag = ctx.root.querySelector('[data-pse-wref="' + ref + '"] [data-pse-wbusy]');
    if (tag) tag.hidden = !on;
  }

  /** 가로 한 줄 저장 — 고치다 만 단가 고치기는 그대로 두고(가로만 보낸다) 응답으로 명세서만 새로 받는다. */
  async function send1(line, minus, reason) {
    var res = await ctx.call('/' + ctx.id + '/save', { version: ctx.stmt().version,
      edits: [{ ref: line.ref, width_minus: minus, width_reason: reason }] });
    if (!res.ok) { ctx.status(res.error); return false; }
    var cur = drafts[line.ref];
    if (cur && Number(cur.minus || 0) === minus && cur.reason.trim() === reason) delete drafts[line.ref];
    await whenIdle(line.ref);
    var spot = document.activeElement && document.activeElement.getAttribute('data-pse-w');
    ctx.set(res.data);
    ctx.status(minus ? '가로 ' + won(minus) + ' 뺀 값으로 다시 셌습니다.' : '가로를 빼지 않는 것으로 돌렸습니다.');
    var back = spot && ctx.root.querySelector('[data-pse-wref="' + line.ref + '"] [data-pse-w="' + spot + '"]');
    if (back) back.focus();
    return true;
  }

  /** 저장 중에 또 저장이 오면 마지막 것 하나만 줄 세워, 앞 저장 응답의 새 version 으로 보낸다. */
  async function saveWidth(line, minus, reason) {
    if (saving[line.ref]) { queued[line.ref] = [minus, reason]; return false; }
    saving[line.ref] = true;
    busy(line.ref, true);
    try {
      var ok = await send1(line, minus, reason);
      while (ok && queued[line.ref]) {
        var next = queued[line.ref];
        delete queued[line.ref];
        ok = await send1(line, next[0], next[1]);
      }
      return ok;
    } finally {
      delete saving[line.ref];
      delete queued[line.ref];
      busy(line.ref, false);
    }
  }

  function field(box, label, node) {
    var wrap = box.appendChild(el('label', 'foms-pse__wf'));
    wrap.appendChild(el('span', null, label));
    wrap.appendChild(node);
    return node;
  }

  function chips(box, line, state, send) {
    var presets = (ctx.stmt().width_presets || []).filter(function (p) { return !p.product || p.product === line.name; });
    var saved = Number(line.width_minus || 0);
    var group = box.appendChild(el('span', 'foms-pse__chips'));
    presets.forEach(function (p) {
      var chip = el('button', 'foms-pse__chip' + (saved === p.minus && (line.width_reason || '') === p.name ? ' is-on' : ''),
        p.name + ' −' + won(p.minus));
      chip.type = 'button';
      chip.addEventListener('click', function () {
        state.minus.value = p.minus;
        state.reason.value = p.name;
        send();
      });
      group.appendChild(chip);
    });
  }

  function panel(line, wide) {
    var saved = { minus: line.width_minus || '', reason: line.width_reason || '' };
    var d = drafts[line.ref] || saved;
    var row = el('tr', 'foms-pse__adj');
    row.setAttribute('data-pse-wref', line.ref);
    var box = row.appendChild(el('td')).appendChild(el('div', 'foms-pse__adjbox'));
    row.firstChild.colSpan = 6;
    box.appendChild(el('span', null, '도면 가로 ' + (wide == null ? '(알 수 없음)' : won(wide))));
    var state = {};
    state.minus = field(box, '빼기', el('input', 'foms-pse__input foms-pse__wnum'));
    state.minus.type = 'number';
    state.minus.min = '0';
    state.minus.step = '10';
    state.minus.value = d.minus;
    state.minus.setAttribute('data-pse-w', 'minus');
    state.reason = field(box, '이유 (협력사에게 보임)', el('input', 'foms-pse__input foms-pse__wtxt'));
    state.reason.maxLength = 40;
    state.reason.value = d.reason;
    state.reason.setAttribute('data-pse-w', 'reason');
    var calc = box.appendChild(el('span', 'foms-pse__wcalc'));
    var wait = box.appendChild(el('span', 'text-muted small', '저장 중…'));
    wait.setAttribute('data-pse-wbusy', '');
    wait.hidden = !saving[line.ref];
    function value() { return state.minus.value.trim() === '' ? 0 : Number(state.minus.value); }
    function show() {
      var m = value();
      if (m === Number(saved.minus || 0) && state.reason.value.trim() === saved.reason) delete drafts[line.ref];
      else drafts[line.ref] = { minus: state.minus.value, reason: state.reason.value };
      if (wide == null || !(m >= 0)) { calc.textContent = ''; return; }
      var same = m === Number(saved.minus || 0);
      calc.textContent = '= 계산 가로 ' + won(wide - m) + (same ? ' → ' + line.qty + ' 자' : ' → 저장하면 자수를 셉니다');
    }
    async function send() {
      if (composing[line.ref]) await whenIdle(line.ref); // 한글 조합이 끝난 뒤 값으로
      show();
      var m = value();
      var why = state.reason.value.trim();
      if (!saving[line.ref] && m === Number(saved.minus || 0) && why === saved.reason) { delete drafts[line.ref]; return; }
      await saveWidth(line, m, why);
    }
    state.reason.addEventListener('compositionstart', function () { composing[line.ref] = true; });
    state.reason.addEventListener('compositionend', function () { endCompose(line.ref); });
    state.reason.addEventListener('blur', function () { endCompose(line.ref); });
    state.minus.addEventListener('input', show);
    state.reason.addEventListener('input', show);
    state.minus.addEventListener('change', send);
    state.reason.addEventListener('change', send);
    show();
    chips(box, line, state, send);
    box.appendChild(el('span', 'foms-pse__grow'));
    box.appendChild(icon('cog', '단추 고치기', function () {
      window.open(ctx.root.getAttribute('data-presets-url') + '?org=' + encodeURIComponent(ctx.stmt().partner_org_id || ''), '_blank', 'noopener');
    }));
    var clear = el('button', 'foms-ps__btn', '빼지 않음');
    clear.type = 'button';
    clear.addEventListener('click', function () { state.minus.value = ''; state.reason.value = ''; send(); });
    box.appendChild(clear);
    return row;
  }

  /** 줄 하나 꾸미기 — 배지(규격 칸) · 자 아이콘(수량 칸). 펼친 줄이면 아래 칸(tr)을 돌려준다. */
  function decorate(line, specTd, qtyTd) {
    var minus = Number(line.width_minus || 0);
    if (minus) {
      var badge = specTd.appendChild(el('span', 'foms-pse__badge', '가로 −' + won(minus)));
      if (line.width_reason) badge.title = line.width_reason;
    }
    if (ctx.stmt().status !== 'DRAFT' || !canAdjust(line)) return null;
    qtyTd.appendChild(icon('ruler', '가로 고치기', function () {
      if (open[line.ref]) delete open[line.ref]; else open[line.ref] = true;
      ctx.redraw();
    }, !!minus));
    return open[line.ref] ? panel(line, drawingWidth(line)) : null;
  }

  function bind(c) {
    ctx = c;
    return { icon: icon, decorate: decorate, lost: lost };
  }

  return { bind: bind };
})();
