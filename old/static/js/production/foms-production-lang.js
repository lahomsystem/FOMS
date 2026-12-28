// 영어 보기 글 바꾸기(설계서 2026-12-03 §4-4) — 생산 화면 스크립트가 같이 쓴다(첫 화면 · 작업 시트가 다 싣는 이 파일 — 펜 파일 · home.js 보다
// 먼저). 영어 계정만 화면에 data-foms-prod-words(JSON 표 하나)가 있고, 없으면(한글) 받은 글 그대로. 자리 {n} 은 두 말 다 채우고 표 값이
// [하나, 여럿]이면 n 으로 고른다. 부를 때 표를 읽는다(셸 조각 교체 뒤 새 화면도 — 속 표는 load() 가 같은 글이면 다시 안 푼다). 쓰는 쪽: window.FomsProdLang.t('한글', {n: 3}) · 파일 안 별명 T.
window.FomsProdLang = window.FomsProdLang || {};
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
  if (!L.t) {
    L.t = function (s, v) { // 표는 load() 가 읽어 둔 것을 쓴다(부를 때마다 JSON 을 다시 풀지 않는다)
      var w = load().words, out = w && Object.prototype.hasOwnProperty.call(w, s) ? w[s] : s;
      out = Array.isArray(out) ? out[v && v.n === 1 ? 0 : 1] : out;
      return String(out).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; });
    };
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
