/* 생산 화면 펜으로 찍기 — 사장님 2026-11-29 "펜으로 찍었을 때 선택이 잘 안되고 늦어"(공장 태블릿 · 능동 펜). 펜(pointerType 'pen')만 바꾼다 —
 * 손가락 · 마우스는 지금 그대로(브라우저 click 하나로 받는다).
 * 까닭(안드로이드 크롬 — 닿은 펜은 터치 길로 가고 click 은 GestureTap 이 만든다, Chromium ui/events/gesture_detection):
 *   ① 닿은 채 펜 slop(12dp — gesture_configuration_android.cc) 넘게 움직이면(펜 끝 떨림 · 미끄러짐 · 떠 있다 닿는 사이 움직임) click 이 안 난다 —
 *      끌기를 허용하는 칸(쓰기 머리 줄은 overflow-x: auto)이면 pointercancel 로 끝나 pointerup 도 없다(touchend 만 온다).
 *   ② 500ms 넘게 대고 있으면 길게 누름(contextmenu · 글 고르기)이라 click 이 없다.
 *   ③ 펜 끝은 가늘어 단추 사이 틈(머리 줄 1 ~ 6px · 머리 줄 위아래 4px)에 떨어지면 아무것도 안 눌린다.
 * 그래서: 펜 pointerdown 자리의 단추(틈이면 SNAP px 안 가장 가까운 단추)를 잡아 두고, 뗀 자리(pointerup — 끌기로 끝났으면 touchend)가 그 단추 안
 * (가장자리 NEAR px 여유)이고 MOVE px · HOLD ms 안이면 그때 바로 그 단추를 누른다(el.click()). 뒤따라 오는 브라우저 click 은 한 번 막는다(두 번 실행 없음).
 * 손대지 않는 곳: 쓰는 그림 칸(무대 [data-pp-v-zoom] — 펜 선은 foms-production-pen-ink.js 몫) · pointerdown 을 이미 가져간 곳(defaultPrevented) · 글 칸 ·
 * 잠긴 단추 · 펜 옆 단추(button > 0). 누르는 동안 단추에 .is-pen-down(꼴은 pen-record.css — 쓰기 머리 줄만).
 * ?pendebug=1 일 때만 센다 — window.FomsPenTapStat.line()(진단 띠가 읽는다, 평소 값 0 · 요청 0). 문서에 한 번만 묶는다(셸 조각 교체에도). */
// 영어 보기 글 바꾸기(설계서 2026-12-03 §4-4) — 생산 화면 스크립트가 같이 쓴다(첫 화면 · 작업 시트가 다 싣는 이 파일 맨 위, 첫 화면은 home.js 보다
// 먼저). 영어 계정만 화면에 data-foms-prod-words(JSON 표 하나)가 있고, 없으면(한글) 받은 글 그대로. 자리 {n} 은 두 말 다 채우고 표 값이
// [하나, 여럿]이면 n 으로 고른다. 부를 때 표를 읽는다(셸 조각 교체 뒤 새 화면도). 쓰는 쪽: window.FomsProdLang.t('한글', {n: 3}) · 파일 안 별명 T.
window.FomsProdLang = window.FomsProdLang || { t: function (s, v) {
  var box = document.querySelector('[data-foms-prod-words]'), raw = box ? box.getAttribute('data-foms-prod-words') : '', w = null, out;
  try { w = raw ? JSON.parse(raw) : null; } catch (e) { w = null; } // safeJsonParse 와 같은 꼴(깨진 표 = 한글 그대로)
  out = w && Object.prototype.hasOwnProperty.call(w, s) ? w[s] : s; out = Array.isArray(out) ? out[v && v.n === 1 ? 0 : 1] : out;
  return String(out).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; });
} };
// 글 조각 통째 바꾸기(도면 판 · 작업 중 · 내 공정 · 창 — 서버 lang.tr_text 와 같은 규칙): 스크립트가 그린 글 조각 · 읽기 글 칸을 표로 바꾼다.
// 영어 화면에서만 그 몸통([data-foms-prod-words])을 지켜보다 새 글이 들어오면 바꾼다(한글 화면은 표가 없어 하는 일 없음 · 셸 교체 때 다시 붙음).
(function (L) {
  if (L.tree) { return; }
  var P = '(?:재단|엣지|조립|검수|Cutting|Edging|Assembly|Inspection|Cut|Edge|Asm|Insp)', PI = P + '(?:\\([^()]*\\))?(?: \\d+장)?'; // 영어 카드에서 읽은 이름도(답 262)
  var SLOT = { part: '재단|엣지|조립|검수', n: '\\d+', x: '\\d+', md: '\\d{1,2}/\\d{1,2}', wd: '[월화수목금토일]', f: '[12]', parts: PI + '(?: · ' + PI + ')*',
    day: '(?:\\S+ )?\\d{1,2}/\\d{1,2} \\([^()]+\\)', since: '\\S+부터', nums: '\\d+(?: · \\d+)*', hm: '\\d{1,2}:\\d{2}' };
  var ATTR = ['aria-label', 'title', 'placeholder', 'data-tip', 'data-pp-why']; // data-tip = PC 마우스 글
  var HUMAN = ['name', 'who', 'names', 'item', 'reason', 'at', 'no'], PLACE = ['다른 사람', '그 사람', '기록 없음']; // 서버 lang.HUMAN_SLOTS · PLACEHOLDER_NAMES
  var KO = /[가-힣]/, NB = / /g, cache = { raw: null, words: null, pats: [], memo: {} }, box = null, mo = null;
  function host() { return typeof document.querySelector === 'function' ? document.querySelector('[data-foms-prod-words]') : null; }
  function bare(k) { return k.replace(/\{\w+\}/g, ''); }
  function free(k) { return (k.match(/\{\w+\}/g) || []).filter(function (m) { return !SLOT[m.slice(1, -1)]; }).length; }
  function load() {
    var b = host(), raw = b ? b.getAttribute('data-foms-prod-words') : '';
    if (raw === cache.raw) { return cache; }
    var w = null; try { w = raw ? JSON.parse(raw) : null; } catch (e) { w = null; }
    var pats = Object.keys(w || {}).filter(function (k) { // 서버 lang._anchored · _rank 와 같은 규칙
      return /\{\w+\}/.test(k) && (KO.test(bare(k)) || /\{(part|n|x|md|wd|f|parts|day|since|nums|hm)\}/.test(k));
    }).sort(function (a, b) { return (bare(b).length - bare(a).length) || (free(a) - free(b)); }).map(function (k) {
      var names = [], seen = {};
      var src = k.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\\?\{(\w+)\\?\}/g, function (m, n) {
        if (seen[n]) { return '\\' + seen[n]; } names.push(n); seen[n] = names.length; return '(' + (SLOT[n] || '(?:(?![.?!]\\s).)+?') + ')'; // 아무 글 자리는 문장 끝을 넘지 않는다(서버 lang._FREE)
      });
      var needle = k.split(/\{\w+\}/).sort(function (a, b) { return b.length - a.length; })[0];
      return { re: new RegExp('^' + src + '$'), key: k, names: names, needle: needle };
    });
    cache = { raw: raw, words: w, pats: pats, memo: {} }; return cache;
  }
  function slot(n, v) { // 서버 lang._slot_value 와 같다
    if (n === 'n' && /^\d+$/.test(v)) { return Number(v); }
    if (n === 'day') { return find(v, false) || v; }
    if (n === 'parts') {
      return v.split(' · ').map(function (it) {
        var m = /^(재단|엣지|조립|검수)(?:\(([^()]*)\))?(?: (\d+)장)?$/.exec(it);
        return !m ? it : L.t(m[1]) + (m[2] ? ' (' + (find(m[2], false) || m[2]) + ')' : '') + (m[3] ? ' ' + m[3] : '');
      }).join(' · ');
    }
    v = v.replace(/ 외[  ](\d+)명?$/, ' +$1');
    if (HUMAN.indexOf(n) >= 0) { return PLACE.indexOf(v) >= 0 ? L.t(v) : v; } // 사람 글 자리 — 이름이 '취소'여도 그대로
    v = v.replace(/\[([^\[\]]+)\]/g, function (m, b) { return '[' + (find(b, false) || b) + ']'; });
    return find(v, true) || v;
  }
  function find(core, split) { // 서버 lang._find 와 같다: 꼭 같은 열쇠 → 자리 꼴 → 문장마다 · ' · ' 조각마다(표에 없는 조각은 그대로)
    var c = cache, i, k, m, v, parts, glue, done;
    if (Object.prototype.hasOwnProperty.call(c.words, core)) { return L.t(core); }
    for (i = 0; i < c.pats.length; i++) {
      if (core.indexOf(c.pats[i].needle) < 0 || !(m = c.pats[i].re.exec(core))) { continue; }
      for (v = {}, k = 0; k < c.pats[i].names.length; k++) { v[c.pats[i].names[k]] = slot(c.pats[i].names[k], m[k + 1]); }
      return L.t(c.pats[i].key, v);
    }
    if (!split) { return null; }
    for (i = 0; i < 2; i++) {
      parts = i ? core.split(' · ') : core.replace(/([.?!])\s+/g, '$1\n').split('\n'); glue = i ? ' · ' : ' ';
      if (parts.length < 2) { continue; }
      done = parts.map(function (p) { return find(p, !i); });
      if (done.some(function (d) { return d !== null; })) { return done.map(function (d, j) { return d !== null ? d : parts[j]; }).join(glue); }
    }
    return null;
  }
  L.text = function (s) {
    var c = load(), core = String(s || '').trim().replace(NB, ' ');
    if (!c.words || !KO.test(core)) { return s; }
    if (!Object.prototype.hasOwnProperty.call(c.memo, core)) { c.memo[core] = find(core, true); }
    return c.memo[core] === null ? s : String(s).replace(String(s).trim(), c.memo[core]);
  };
  // 사람이 적은 글 칸(translate="no" — 틀 no_tr · 스크립트 L.raw)은 안을 건너뛴다. L.on() = 영어 화면(표가 있음), L.raw(el) = 영어일 때만 표지
  L.on = function () { return !!load().words; };
  L.raw = function (el) { if (el && el.setAttribute && L.on()) { el.setAttribute('translate', 'no'); } return el; };
  L.name = function (s) { return L.on() ? String(s).replace(/ 외[  ](\d+)명?$/, ' +$1') : s; }; // 표지 칸에 넣는 이름 줄 꼬리(서버 lang.raw_text)
  function kept(n) { for (n = n && n.nodeType === 3 ? n.parentNode : n; n && n.nodeType === 1; n = n.parentNode) { if (n.getAttribute('translate') === 'no') { return true; } } return false; }
  L.tree = function (el) {
    if (!el || !load().words) { return; }
    if (el.nodeType === 3) { var d = L.text(el.data); if (d !== el.data) { el.data = d; } return; }
    if (el.nodeType !== 1 || el.getAttribute('translate') === 'no') { return; }
    ATTR.forEach(function (a) { var v = el.getAttribute(a); if (v && KO.test(v)) { var d = L.text(v); if (d !== v) { el.setAttribute(a, d); } } });
    for (var c = el.firstChild; c; c = c.nextSibling) { L.tree(c); }
  };
  function watch() {
    var b = host();
    if (b === box) { return; }
    box = b; if (mo) { mo.disconnect(); mo = null; }
    if (!b || !window.MutationObserver) { return; }
    b = (b.querySelector && b.querySelector('section.foms-prod-home')) || b; // 생산 몸통만(레일 · 메뉴 · 찾기 같은 공용 셸은 범위 밖 — 사람 이름도 있다)
    L.tree(b);
    mo = new MutationObserver(function (list) {
      list.forEach(function (r) { if (kept(r.target)) { return; } if (r.type === 'childList') { [].forEach.call(r.addedNodes, L.tree); } else { L.tree(r.target); } });
    });
    mo.observe(b, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ATTR });
  }
  if (document.readyState === 'loading' && document.addEventListener) { document.addEventListener('DOMContentLoaded', watch); } else { watch(); }
  document.addEventListener('foms:erp-shell-fragment-swapped', watch);
})(window.FomsProdLang);

(function () {
  'use strict';
  if (window.FomsPenTapStat) { return; }

  var SNAP = 8; // 틈에 떨어진 펜 끝 → 이 거리 안 가장 가까운 단추
  var NEAR = 8; // 뗀 자리가 단추 밖이어도 이만큼은 같은 단추
  var MOVE = 24; // 닿은 동안 이보다 많이 움직이면 끌기(찍기 아님)
  var HOLD = 1200; // 이보다 오래 대고 있으면 찍기 아님
  var FIRM = 0.04; // 눌렀다고 보는 필압(11-29 공장 태블릿 사진: 찍는 순간 0.07, 펜을 드는 동안 0.01 이 17번 — 떠서 멀어지는 움직임까지 '끌기'로 세어 찍기가 버려졌다)
  var GUARD = 800; // 내가 누른 뒤 이 안에 오는 브라우저 click 하나는 막는다
  var ACT = 'button, a[href], [role="button"], [role="tab"], summary, label, input[type="checkbox"], input[type="radio"]';
  var SKIP = '[data-pp-v-zoom], [contenteditable="true"], [data-foms-pen-tap-off]';
  var DEBUG = /[?&]pendebug=1(&|$)/.test(String((window.location && window.location.search) || ''));
  var cand = null; // 지금 대고 있는 펜 {id, el, x, y, t, maxd, snapped, cancelled}
  var guard = null; // 브라우저 click 을 막을 찍기 {el, snapped, until}
  var firing = false;
  var n = { tries: 0, hits: 0, native: 0, early: 0, move: 0, out: 0, long: 0, gap: 0, stage: 0, ms: [] };

  function now() { return window.performance && performance.now ? performance.now() : Date.now(); }
  function actOf(node) {
    var el = node && node.nodeType === 1 && typeof node.closest === 'function' ? node.closest(ACT) : null;
    if (!el || el.closest(SKIP) || el.disabled) { return null; }
    return el;
  }
  function gapTo(el, x, y) { // 점과 단추 상자 사이 거리(안이면 0)
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) { return Infinity; }
    var dx = x < r.left ? r.left - x : x > r.right ? x - r.right : 0;
    var dy = y < r.top ? r.top - y : y > r.bottom ? y - r.bottom : 0;
    return Math.sqrt(dx * dx + dy * dy);
  }
  function nearest(x, y, reach) { // 틈 — 둘레 여덟 점에서 찾은 단추 중 가장 가까운 것(reach 안)
    if (typeof document.elementFromPoint !== 'function') { return null; }
    var best = null;
    var bestD = reach + 0.01;
    [reach / 2, reach].forEach(function (d) {
      [[d, 0], [-d, 0], [0, d], [0, -d], [d, d], [-d, d], [d, -d], [-d, -d]].forEach(function (o) {
        var el = actOf(document.elementFromPoint(x + o[0], y + o[1]));
        var g = el ? gapTo(el, x, y) : Infinity;
        if (el && g < bestD) { best = el; bestD = g; }
      });
    });
    return best;
  }
  function press(el, on) { if (el && el.classList) { el.classList.toggle('is-pen-down', on); } }
  function drop() { if (cand) { press(cand.el, false); } cand = null; }
  function count(key) { if (DEBUG) { n[key] += 1; } }
  function track(t0) { // 찍기 → 다음 그림(누른 뒤 화면이 바뀐 첫 틀)
    if (!DEBUG || typeof window.requestAnimationFrame !== 'function') { return; }
    window.requestAnimationFrame(function () { n.ms.push(Math.round(now() - t0)); if (n.ms.length > 200) { n.ms.shift(); } });
  }

  function onDown(e) {
    if (e.pointerType === 'mouse') { guard = null; } // 마우스 누름 — 앞 펜 찍기의 click 막기는 끝(손바닥 touch 는 펜과 같이 올 수 있어 그대로)
    if (e.pointerType !== 'pen') { return; }
    guard = null;
    drop();
    if (e.button > 0 || !e.isPrimary) { return; }
    if (e.defaultPrevented) { if (DEBUG && nearest(e.clientX, e.clientY, SNAP)) { count('stage'); } return; } // 쓰는 그림 칸이 가져간 누름 — 단추 가까이면 '그림 칸이 먹음'
    var hit = e.target && e.target.nodeType === 1 && typeof e.target.closest === 'function' ? e.target.closest(ACT) : null;
    var el = actOf(e.target);
    var snapped = false;
    if (hit && !el) { return; } // 잠긴 단추 · 무대 위 — 옆 단추로 옮기지 않는다
    if (!el) {
      if (e.target && e.target.closest && e.target.closest(SKIP + ', input, textarea, select')) { return; }
      el = nearest(e.clientX, e.clientY, SNAP);
      snapped = !!el;
      if (!el) { if (DEBUG && nearest(e.clientX, e.clientY, SNAP * 2)) { count('tries'); count('gap'); } return; }
    }
    count('tries');
    cand = { id: e.pointerId, el: el, x: e.clientX, y: e.clientY, t: now(), maxd: 0, snapped: snapped, cancelled: false, felt: e.pressure > 0,
      firm: e.pressure >= FIRM, lx: e.clientX, ly: e.clientY };
    press(el, true);
  }
  function retarget(e) { // 뜬 채(약한 필압) 온 누름 뒤 진짜로 눌린 자리 — 거기 단추로 다시 잡는다(없으면 처음 단추 그대로)
    var el = actOf(typeof document.elementFromPoint === 'function' ? document.elementFromPoint(e.clientX, e.clientY) : null);
    var snapped = false;
    if (!el) { el = nearest(e.clientX, e.clientY, SNAP); snapped = !!el; }
    if (el && el !== cand.el) { press(cand.el, false); cand.el = el; cand.snapped = snapped; press(el, true); }
    cand.x = e.clientX; cand.y = e.clientY; cand.maxd = 0;
  }
  function onMove(e) {
    if (!cand || e.pointerId !== cand.id) { return; }
    var p = typeof e.pressure === 'number' ? e.pressure : null;
    if (p !== null && p >= FIRM && !cand.firm && !cand.cancelled) { cand.firm = true; retarget(e); } // 늦게 눌림 — 그 자리부터 다시 센다
    if (p !== null && p > 0 && p < FIRM && cand.firm && !cand.cancelled) { count('early'); finish(cand.lx, cand.ly); return; } // 눌렀다 약해짐 = 뗌(떠서 멀어지는 움직임은 안 센다)
    var d = Math.sqrt(Math.pow(e.clientX - cand.x, 2) + Math.pow(e.clientY - cand.y, 2));
    if (d > cand.maxd) { cand.maxd = d; }
    if (p === null || p >= FIRM || !cand.firm) { cand.lx = e.clientX; cand.ly = e.clientY; }
    // 펜을 들었는데 기기가 up 을 늦게 주는 꼴 — 필압이 있던 누름에서 필압 0 이 오면 그때를 뗀 때로 본다(pen-input 의 닿음 판정
    // foms-production-pen-touch.js 와 같은 식: 필압을 한 번이라도 본 뒤에만, 필압을 늘 0 으로 주는 기기는 up 만 본다)
    if (typeof e.pressure === 'number') {
      if (e.pressure > 0) { cand.felt = true; } else if (cand.felt && !cand.cancelled) { count('early'); finish(e.clientX, e.clientY); }
    }
  }
  function finish(x, y) {
    var c = cand;
    drop();
    var moved = Math.max(c.maxd, Math.sqrt(Math.pow(x - c.x, 2) + Math.pow(y - c.y, 2)));
    if (now() - c.t > HOLD) { count('long'); return; }
    if (moved > MOVE) { count('move'); return; }
    if (!c.el.isConnected || c.el.disabled || gapTo(c.el, x, y) > NEAR + (c.snapped ? SNAP : 0)) { count('out'); return; }
    var t0 = now();
    guard = { el: c.el, snapped: c.snapped, until: t0 + GUARD };
    firing = true;
    try { c.el.click(); } finally { firing = false; }
    count('hits');
    track(t0);
  }
  function onUp(e) {
    if (!cand || e.pointerId !== cand.id) { return; }
    finish(e.clientX, e.clientY);
  }
  function onCancel(e) { // 브라우저가 끌기로 가져갔다 — 뗀 자리는 touchend 로 본다(펜도 터치 사건을 낸다)
    if (cand && e.pointerId === cand.id) { cand.cancelled = true; press(cand.el, false); }
  }
  function onTouchEnd(e) {
    if (!cand || !cand.cancelled) { return; }
    var t = e.changedTouches && e.changedTouches[0];
    if (!t) { drop(); return; }
    finish(t.clientX, t.clientY);
  }
  function onClick(e) { // 내가 이미 누른 찍기의 브라우저 click — 같은 단추(틈에서 옮긴 찍기면 단추 아닌 곳)에 온 것 한 번만 막는다
    if (firing || !guard) { return; }
    var g = guard;
    if (now() > g.until) { guard = null; return; }
    var t = e.target;
    if (!(t === g.el || (g.el.contains && g.el.contains(t)) || (g.snapped && !actOf(t)))) { return; }
    guard = null;
    count('native');
    e.preventDefault();
    e.stopImmediatePropagation();
  }
  function onMenu(e) { if (cand && !cand.cancelled) { e.preventDefault(); } } // 단추를 펜으로 길게 댐 — 메뉴 · 글 고르기 대신 찍기로

  if (typeof document.addEventListener === 'function') {
    document.addEventListener('pointerdown', onDown); // 거품 단계 — 무대(pen-ink)가 가져갔는지(defaultPrevented) 본 뒤
    document.addEventListener('pointermove', onMove, { passive: true });
    document.addEventListener('pointerup', onUp);
    document.addEventListener('pointercancel', onCancel);
    document.addEventListener('touchend', onTouchEnd, { passive: true });
    document.addEventListener('contextmenu', onMenu);
    document.addEventListener('keydown', function () { guard = null; });
  }
  if (typeof window.addEventListener === 'function') { window.addEventListener('click', onClick, true); } // 잡기 단계 맨 앞(다른 click 듣는 곳보다 먼저)

  window.FomsPenTapStat = {
    line: function () {
      if (!DEBUG) { return ''; }
      var ms = n.ms;
      var avg = ms.length ? Math.round(ms.reduce(function (a, b) { return a + b; }, 0) / ms.length) : 0;
      var max = ms.length ? Math.max.apply(null, ms) : 0;
      var miss = n.move + n.out + n.long + n.gap + n.stage;
      return '펜 찍기 ' + n.tries + ' · 됨 ' + n.hits + '(브라우저 click 도 옴 ' + n.native + ' · 필압 약해져 뗌 ' + n.early + ') · 안 됨 ' + miss + '(움직임 ' + n.move + ' · 밖에서 뗌 ' + n.out +
        ' · 오래 댐 ' + n.long + ' · 틈 ' + n.gap + ' · 그림 칸이 먹음 ' + n.stage + ') · 반응 평균 ' + avg + 'ms 최대 ' + max + 'ms';
    },
    counts: function () { return DEBUG ? JSON.parse(JSON.stringify(n)) : null; }
  };
})();
