/* 영업 '내 할 일' 목업 — 한 벌을 네 화면이 같이 쓴다: now(지금) · m1(전면 개편) · m2(단추 + 창) · pc(서랍) */
(function () {
  'use strict';
  var K = window.__K, IMG = window.__IMG, PC = K === 'pc', NOW = K === 'now';
  var BASE = new Date(2026, 11, 24), WD = '일월화수목금토';
  var KIND = { measure: '실측', construction: '시공', as: 'AS' };

  function $(s, r) { return (r || document).querySelector(s); }
  function all(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function dt(iso) { var p = iso.split('-'); return new Date(+p[0], p[1] - 1, +p[2]); }
  function md(iso) { var d = dt(iso); return (d.getMonth() + 1) + '/' + d.getDate() + '(' + WD[d.getDay()] + ')'; }
  function dday(iso) { var n = Math.round((dt(iso) - BASE) / 864e5); return n === 0 ? '오늘' : n > 0 ? 'D-' + n : (-n) + '일 지남'; }
  function tel(id) { return '010-0000-' + String(id).slice(-4); }

  /* ── 가상 자료 ───────────────────────────────────────────── */
  function fresh() {
    return {
      as: [
        { id: 9101, nm: '이예시', ver: '1차', d: '오늘', t: '14:20', what: '오른쪽 문짝 높이 15 줄임', visit: '2026-12-28', img: 'as1' },
        { id: 9087, nm: '박견본', ver: '2차', d: '어제', t: '17:05', what: '서랍 앞판 다시 제작', visit: '', img: 'as2' }
      ],
      cf: [
        { id: 9102, nm: '김가상', ver: '2차', sent: '12/18 14:10 알림톡', open: '링크 열림 2번', days: 6, due: '2026-12-29', img: 'd1' },
        { id: 9110, nm: '최보기', ver: '1차', sent: '', came: '12/21 16:30', days: 3, due: '2027-01-06', img: 'd2' },
        { id: 9115, nm: '정시험', ver: '1차', sent: '12/21 11:20 알림톡', open: '링크 열림 1번', days: 3, due: '', img: 'd3' },
        { id: 9121, nm: '강모의', ver: '1차', sent: '12/23 10:05 회사 문자', open: '링크 아직 안 열림', days: 1, due: '', img: 'd4' }
      ],
      pay: [
        { id: 9073, nm: '조연습', won: 48, due: '2026-12-26', item: '신발장' },
        { id: 9069, nm: '윤표본', won: 120, due: '2026-12-28', item: '주방 싱크대' }
      ],
      dw: [{ id: 9093, nm: '장임시', days: 4 }, { id: 9098, nm: '임가정', days: 3 }],
      sc: [
        { d: '2026-12-24', k: 'construction', id: 9051, nm: '서견본', item: '붙박이장', addr: '시험로 3' },
        { d: '2026-12-24', k: 'construction', id: 9055, nm: '안연습', item: '신발장', addr: '시험로 21', chip: ['risk', '출고 전'] },
        { d: '2026-12-24', k: 'measure', id: 9130, nm: '한가상', item: '붙박이장', addr: '시험로 8' },
        { d: '2026-12-24', k: 'as', id: 8990, nm: '오예시', item: '경첩 교체', addr: '시험로 15' },
        { d: '2026-12-26', k: 'construction', id: 9073, nm: '조연습', item: '신발장', addr: '시험로 7' },
        { d: '2026-12-28', k: 'construction', id: 9069, nm: '윤표본', item: '주방 싱크대', addr: '시험로 30' },
        { d: '2026-12-28', k: 'as', id: 9101, nm: '이예시', item: '문짝 수정', addr: '시험로 11' },
        { d: '2026-12-29', k: 'construction', id: 9102, nm: '김가상', item: '붙박이장', addr: '시험로 1' },
        { d: '2026-12-30', k: 'measure', id: 9133, nm: '신보기', item: '드레스룸', addr: '시험로 42' },
        { d: '2027-01-06', k: 'construction', id: 9110, nm: '최보기', item: '주방 싱크대', addr: '시험로 9' },
        { d: '', k: 'measure', id: 9128, nm: '권시험', item: '붙박이장', addr: '시험로 27' },
        { d: '', k: 'construction', id: 9115, nm: '정시험', item: '신발장', addr: '시험로 18' },
        { d: '', k: 'construction', id: 9121, nm: '강모의', item: '붙박이장', addr: '시험로 33' },
        { d: '', k: 'as', id: 9087, nm: '박견본', item: '서랍 앞판 제작', addr: '시험로 5' }
      ],
      tab: 'todo', open: '', dwOpen: false, drawer: PC, sheet: false
    };
  }
  var S = fresh();

  function late(c) { return c.days >= 2; }
  function cfs() { return S.cf.slice().sort(function (a, b) { return b.days - a.days; }); }
  function total() { return S.as.length + S.cf.length + S.pay.length; }
  function lates() { return S.cf.filter(late).length; }
  function find(key) { var p = key.split(':'); return S[p[0]].filter(function (x) { return String(x.id) === p[1]; })[0]; }
  function drop(key) { var p = key.split(':'); S[p[0]] = S[p[0]].filter(function (x) { return String(x.id) !== p[1]; }); if (S.open === key) S.open = ''; }
  function undated() { return S.sc.filter(function (x) { return !x.d; }).length; } function saveDate(id, v) { var x = S.sc.filter(function (s) { return String(s.id) === id; })[0]; closeModal(); x.d = v; S.cf.forEach(function (c) { if (String(c.id) === id && x.k === 'construction') c.due = v; }); draw(); toast(x.nm + ' ' + KIND[x.k] + '일을 ' + md(x.d) + '로 저장했습니다.'); }

  /* 일정 줄 딱지 — 할 일이 남았을 때만. 처리하면 저절로 없어진다 */
  function chipOf(x) {
    if (x.chip) return x.chip;
    var pay = S.pay.filter(function (p) { return p.id === x.id; })[0];
    if (x.k === 'construction' && pay) return ['warn', '잔금 ' + pay.won + '만'];
    if (x.k === 'construction' && S.cf.some(function (c) { return c.id === x.id; })) return ['warn', '고객컨펌 전'];
    if (x.k === 'as' && S.as.some(function (a) { return a.id === x.id; })) return ['warn', 'AS 도면 확인 전'];
    return null;
  }
  function chip(x) { var c = chipOf(x); return c ? '<span class="foms-tower__chip foms-tower__chip--' + c[0] + '">' + c[1] + '</span>' : ''; }
  function mark(k) { return '<i class="foms-tower__mark foms-tower__mark--' + k + '" aria-hidden="true"></i>'; }
  function when(iso) { return md(iso) + ' · ' + dday(iso); }

  /* ── 휴대폰: 할 일 줄 ───────────────────────────────────── */
  function row(o) {
    var open = S.open === o.key;
    return '<div class="foms-tower__field nt-row' + (o.late ? ' foms-tower__field--risk is-late' : '') + (open ? ' is-open' : '') + '" data-key="' + o.key + '">' +
      '<button type="button" class="foms-tower__field-main" data-act="toggle" aria-expanded="' + open + '">' +
      '<span class="foms-tower__field-time">' + o.left + '</span>' +
      '<span class="foms-tower__field-body">' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-name">' + o.nm + ' <span class="nt-no">#' + o.id + '</span></span>' +
      '<span class="foms-tower__field-amt">' + o.right + '</span></span>' +
      '<span class="foms-tower__field-addr">' + o.sub + '</span></span></button>' +
      '<a class="foms-tower__field-call" href="#" data-act="call" aria-label="' + o.nm + ' 고객에게 전화"><i class="fas fa-phone" aria-hidden="true"></i></a>' +
      (open ? '<div class="nt-open">' + o.body + '</div>' : '') + '</div>';
  }
  function pic(img, label) {
    return '<button type="button" class="nt-pic" data-act="zoom" data-img="' + img + '" aria-label="' + label + ' 크게 보기"><img src="' + IMG[img] + '" alt="' + label + '"><span class="nt-pic-hint"><i class="fas fa-search-plus" aria-hidden="true"></i> 크게 보기</span></button>';
  }
  function btn(act, tone, icon, text) {
    return '<button type="button" class="foms-drawing-action-bar__btn' + (tone ? ' foms-drawing-action-bar__btn--' + tone : '') + '" data-act="' + act + '"><i class="fas ' + icon + '" aria-hidden="true"></i><span>' + text + '</span></button>';
  }
  var ORDER = '<a class="nt-order" href="#" data-act="order">주문 열기 →</a>';

  function asRow(a) {
    return row({
      key: 'as:' + a.id, id: a.id, nm: a.nm, left: a.d + '<small>' + a.t + '</small>',
      right: '방문 ' + (a.visit ? md(a.visit) : '미정'), sub: a.what,
      body: pic(a.img, a.nm + ' AS 도면 ' + a.ver) +
        '<p class="nt-fact"><b>AS 도면 ' + a.ver + '</b> · ' + (a.visit ? '방문 ' + when(a.visit) : '방문일 미정') + '</p>' +
        '<div class="nt-acts">' + btn('as-rev', 'warn', 'fa-pen', '수정 요청') + btn('as-ok', 'success', 'fa-check', '확인') + '</div>' + ORDER
    });
  }
  function cfSub(c) { return c.sent ? c.sent + ' · ' + c.open : '도면 온 지 ' + c.days + '일 · 고객에게 아직 안 보냄'; }
  function cfLeft(c) { return c.sent ? (c.days ? c.days + '일' : '방금') : '안 보냄'; }
  function cfBtns(c) {
    return c.sent
      ? [['send', '', 'fa-paper-plane', '다시 보내기'], ['rev', 'warn', 'fa-pen', '수정 요청'], ['ok', 'success', 'fa-check', '고객컨펌 완료']]
      : [['rev', '', 'fa-undo', '수정 요청'], ['send', 'primary', 'fa-paper-plane', '고객에게 보내기'], ['ok', '', 'fa-check', '고객컨펌 완료']];
  }
  function cfRow(c) {
    return row({
      key: 'cf:' + c.id, id: c.id, nm: c.nm, late: late(c), left: cfLeft(c),
      right: '시공 ' + (c.due ? md(c.due) : '미정'), sub: cfSub(c),
      body: pic(c.img, c.nm + ' ' + c.ver + ' 도면') +
        '<p class="nt-fact"><b>' + c.ver + ' 도면</b> · ' + (c.due ? '시공 ' + when(c.due) : '시공일 미정') + '</p>' +
        '<div class="nt-acts">' + cfBtns(c).map(function (b) { return btn.apply(null, b); }).join('') + '</div>' + ORDER
    });
  }
  function payRow(p) {
    return row({
      key: 'pay:' + p.id, id: p.id, nm: p.nm, left: dday(p.due), right: '잔금 ' + p.won + '만',
      sub: '시공 ' + md(p.due) + ' · ' + p.item,
      body: '<p class="nt-fact">고객 연락 · 입금 확인이 필요합니다. 입금이 확인되면 목록에서 빠집니다.</p>' +
        '<div class="nt-acts">' + btn('call', 'primary', 'fa-phone', '전화') + btn('order', '', 'fa-file-alt', '주문 열기') + '</div>'
    });
  }
  function sec(title, right, alert, rows) {
    return '<section class="foms-tower__fsec"><div class="foms-tower__fsec-head"><h3 class="foms-tower__fsec-title">' + title + '</h3>' +
      (right ? '<span class="foms-tower__fsec-amt">' + right + '</span>' : '') + '</div>' +
      (alert ? '<p class="foms-tower__fsec-alert">' + alert + '</p>' : '') + '<div class="foms-tower__field-list">' + rows + '</div></section>';
  }
  function dwLine() {
    if (!S.dw.length) return '';
    var two = S.dw.filter(function (x) { return x.days >= 2; }).length;
    return '<div class="nt-dw"><button type="button" class="nt-dw-btn" data-act="dw" aria-expanded="' + S.dwOpen + '"><span>도면팀 작업 중 <b>' + S.dw.length + '건</b>' + (two ? ' · 이틀 넘음 ' + two + '건' : '') + '</span><i class="fas fa-chevron-' + (S.dwOpen ? 'up' : 'down') + '" aria-hidden="true"></i></button>' +
      (S.dwOpen ? '<ul>' + S.dw.map(function (x) { return '<li><b>' + x.nm + '</b> <span class="nt-no">#' + x.id + '</span><span class="nt-dw-day">' + (x.days ? x.days + '일' : '방금 요청') + '</span></li>'; }).join('') + '</ul>' : '') + '</div>';
  }
  function todoHTML() {
    var h = '';
    if (S.as.length) h += sec('AS 도면 확인 ' + S.as.length + '건', '도면 온 시각', '', S.as.map(asRow).join(''));
    if (S.cf.length) h += sec('고객 컨펌 ' + S.cf.length + '건', '보낸 지 오래된 순', lates() ? '<b>늦음 ' + lates() + '건</b> — 이틀 넘게 컨펌이 안 끝났습니다' : '', cfs().map(cfRow).join(''));
    if (S.pay.length) h += sec('잔금 미수 · 시공 임박 ' + S.pay.length + '건', '', '', S.pay.map(payRow).join(''));
    if (!total()) h += '<div class="foms-tower__empty foms-tower__empty--ok">✓ 할 일을 모두 마쳤습니다.</div>';
    return h + dwLine();
  }

  /* ── 휴대폰: 내 일정 ────────────────────────────────────── */
  function days() {
    var ds = [];
    S.sc.forEach(function (x) { if (x.d && ds.indexOf(x.d) < 0) ds.push(x.d); });
    return ds.sort();
  }
  var RANK = { construction: 0, measure: 1, as: 2 };
  function onDay(d) { return S.sc.filter(function (x) { return x.d === d; }).sort(function (a, b) { return RANK[a.k] - RANK[b.k]; }); }
  function scRow(x) {
    return '<div class="foms-tower__field nt-sc" data-sc="' + x.id + '"><a class="foms-tower__field-main" href="#" data-act="order">' +
      '<span class="foms-tower__field-time">' + mark(x.k) + KIND[x.k] + '</span><span class="foms-tower__field-body">' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-name">' + x.nm + ' <span class="nt-no">#' + x.id + '</span></span>' + chip(x) + '</span>' +
      '<span class="foms-tower__field-addr">' + x.item + ' · 서울시 가상구 ' + x.addr + '</span></span></a>' +
      '<a class="foms-tower__field-call" href="#" data-act="call" aria-label="' + x.nm + ' 고객에게 전화"><i class="fas fa-phone" aria-hidden="true"></i></a></div>';
  }
  function dateBox(x) {
    if (x.k === 'as') return '<span class="nt-none">방문일 미정</span>';
    return '<label class="nt-date"><span>' + KIND[x.k] + '일</span><input type="date" class="form-control form-control-sm erp-dashboard-date-input" data-date="' + x.id + '" min="2026-12-24" aria-label="' + x.nm + ' ' + KIND[x.k] + '일"></label>';
  }
  function unRow(x) {
    return '<div class="foms-tower__field nt-sc nt-un" data-sc="' + x.id + '"><a class="foms-tower__field-main" href="#" data-act="order">' +
      '<span class="foms-tower__field-time">' + mark(x.k) + KIND[x.k] + '</span><span class="foms-tower__field-body">' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-name">' + x.nm + ' <span class="nt-no">#' + x.id + '</span></span></span>' +
      '<span class="foms-tower__field-addr">' + x.item + '</span></span></a>' + dateBox(x) + '</div>';
  }
  function schedHTML() {
    var h = days().map(function (d) {
      return sec((d === '2026-12-24' ? '오늘 ' : '') + md(d), d === '2026-12-24' ? '' : dday(d), '', onDay(d).map(scRow).join(''));
    }).join('');
    var un = S.sc.filter(function (x) { return !x.d; });
    if (un.length) h += sec('날짜 미정 ' + un.length + '건', '', '', un.map(unRow).join(''));
    return h;
  }
  function tabs() {
    return '<div class="foms-tower__daytabs nt-tabs" role="tablist">' +
      '<button type="button" role="tab" class="foms-tower__daytab' + (S.tab === 'todo' ? ' is-active' : '') + '" data-act="tab" data-tab="todo" aria-selected="' + (S.tab === 'todo') + '">할 일 <span class="foms-tower__daytab-n">' + total() + '</span></button>' +
      '<button type="button" role="tab" class="foms-tower__daytab' + (S.tab === 'sched' ? ' is-active' : '') + '" data-act="tab" data-tab="sched" aria-selected="' + (S.tab === 'sched') + '">내 일정</button></div>';
  }
  function listHTML() { return S.tab === 'todo' ? todoHTML() : schedHTML(); }

  /* ── 지금 있는 부분(빨간 네모) ──────────────────────────── */
  function stages() {
    return [['received', '주문접수', 0], ['measure', '실측', 13], ['drawing', '도면', 2, 'overdue', 2], ['confirm', '고객컨펌', 4, 'overdue', 3], ['production', '생산', 25], ['construction', '시공', 4, 'imminent', 2], ['cs', 'CS', 0], ['completed', '완료', 107], ['as', 'AS처리', 3]];
  }
  function quick() {
    return '<div class="foms-tower__quick"><a class="foms-tower__quick-card" href="#" data-act="else"><span class="foms-tower__quick-num">51</span><span class="foms-tower__quick-label">내 담당 진행중</span></a>' +
      '<a class="foms-tower__quick-card" href="#" data-act="else"><span class="foms-tower__quick-num">0</span><span class="foms-tower__quick-label">신규 접수 대기</span></a></div>';
  }
  function pipeline(open, inner) {
    return '<details class="foms-tower__pipeline"' + (open ? ' open' : '') + '><summary>📊 단계별 주문 (158건) <span class="foms-tower__pipeline-toggle" aria-hidden="true"></span></summary>' + (inner || '') +
      '<div class="foms-tower__stage-grid">' + stages().map(function (s) {
        return '<a class="foms-tower__stage" href="#" data-act="else"><span class="foms-tower__stage-badges">' + (s[3] ? '<span class="foms-tower__mini foms-tower__mini--' + s[3] + '">' + s[4] + '</span>' : '') + '</span>' +
          '<span class="foms-tower__stage-dot foms-tower__stage-dot--' + s[0] + '"></span><span class="foms-tower__stage-count">' + s[2] + '</span><span class="foms-tower__stage-label">' + s[1] + '</span></a>';
      }).join('') + '</div></details>';
  }
  var QUEUE = '<a class="foms-tower__all-queue" href="#" data-act="else">전체 작업 목록 열기 →</a>';
  function nowHTML() {
    function risk(tone, icon, t, why, n) {
      return '<a class="foms-tower__risk" href="#" data-act="else"><span class="foms-tower__risk-icon foms-tower__risk-icon--' + tone + '">' + icon + '</span><span class="foms-tower__risk-body"><span class="foms-tower__risk-title">' + t + '</span><span class="foms-tower__risk-why">' + why + '</span></span><span class="foms-tower__risk-count">' + n + '<span>건</span></span></a>';
    }
    return '<section><div class="foms-tower__head"><h2 class="foms-tower__head-title"><span class="foms-tower__dot-risk"></span> 위험 주문</h2><span class="foms-tower__head-action foms-tower__head-action--muted">7건</span></div>' +
      '<div class="foms-tower__risk-list">' + risk('red', '💰', '잔금 미수 · 시공 임박', '조연습 48만 / 윤표본 120만', 2) + risk('amber', '⏳', '도면 컨펌 48h+ 정체', '김가상 / 장임시', 5) + '</div></section>' +
      '<section><div class="foms-tower__head"><h2 class="foms-tower__head-title">✅ 처리 대기</h2></div>' + quick() + '</section>' + pipeline(true).replace('</details>', QUEUE + '</details>');
  }

  /* ── PC 서랍 ────────────────────────────────────────────── */
  function pit(o) {
    return '<div class="dwrd-it" data-key="' + (o.key || '') + '"' + (o.sc ? ' data-sc="' + o.sc + '"' : '') + '><div class="dwrd-it-row"><div class="dwrd-it-main"><div class="dwrd-it-top"><span class="dwrd-it-title">' + o.title + '</span>' + (o.st ? '<span class="dwrd-it-st">' + o.st + '</span>' : '') + '</div>' +
      '<div class="dwrd-it-ord">' + o.ord + '</div>' + (o.txt ? '<div class="dwrd-it-txt">' + o.txt + '</div>' : '') + '</div>' +
      (o.img ? '<a class="dwrd-pen nt-pen" href="#" data-act="zoom" data-img="' + o.img + '" aria-label="' + o.nm + ' 도면 크게 보기"><div class="dwrd-pen-thumb"><img src="' + IMG[o.img] + '" alt=""></div></a>' : '') + '</div>' +
      (o.acts ? '<div class="dwrd-it-acts">' + o.acts + '</div>' : '') + '</div>';
  }
  function pb(act, tone, text) { return '<button type="button" class="dwrd-ab dwrd-ab--' + tone + '" data-act="' + act + '">' + text + '</button>'; }
  function who(x) { return '<b>' + x.nm + '</b> <span class="nt-no">#' + x.id + '</span>'; }
  function st(tone, t) { return '<span class="dwrd-st dwrd-st--' + tone + '">' + t + '</span>'; }
  var PORDER = pb('order', 'open', '주문 열기');
  function pcTodo() {
    var h = '';
    if (S.as.length) h += '<div class="dwrd-as-box"><div class="dwrd-as-head">AS 도면 확인 ' + S.as.length + '</div>' + S.as.map(function (a) {
      return pit({ key: 'as:' + a.id, nm: a.nm, title: who(a), st: st('new', a.d + ' ' + a.t), ord: a.ver + ' · <span class="dwrd-visit">' + (a.visit ? '방문 ' + when(a.visit) : '방문일 미정') + '</span>', txt: a.what, img: a.img, acts: PORDER + pb('as-rev', 'warn', '수정 요청') + pb('as-ok', 'ok', '확인') });
    }).join('') + '</div>';
    function cf(c) {
      return pit({
        key: 'cf:' + c.id, nm: c.nm, title: who(c), st: st(late(c) ? 'late' : 'new', c.sent ? (c.days ? '보낸 지 ' + c.days + '일' : '방금 보냄') : '도면 온 지 ' + c.days + '일'),
        ord: c.ver + ' · <span class="dwrd-due">' + (c.due ? '시공 ' + when(c.due) : '시공일 미정') + '</span>', txt: c.sent ? c.sent + ' · ' + c.open : '고객에게 아직 안 보냄', img: c.img,
        acts: PORDER + (c.sent ? pb('send', 'open', '다시 보내기') + pb('rev', 'warn', '수정 요청') + pb('ok', 'ok', '고객컨펌 완료') : pb('rev', 'warn', '수정 요청') + pb('send', 'open', '고객에게 보내기') + pb('ok', 'ok', '고객컨펌 완료'))
      });
    }
    var L = cfs().filter(late), W = cfs().filter(function (c) { return !late(c); });
    if (L.length) h += '<div class="dwrd-sec dwrd-sec--late">고객 컨펌 늦음 ' + L.length + ' · 이틀 넘음</div>' + L.map(cf).join('');
    if (W.length) h += '<div class="dwrd-sec">고객 컨펌 기다리는 중 ' + W.length + '</div>' + W.map(cf).join('');
    if (S.pay.length) h += '<div class="dwrd-sec">잔금 미수 · 시공 임박 ' + S.pay.length + '</div>' + S.pay.map(function (p) {
      return pit({ key: 'pay:' + p.id, nm: p.nm, title: who(p), st: st('open', '잔금 ' + p.won + '만'), ord: '<span class="dwrd-due">시공 ' + when(p.due) + '</span> · ' + p.item + ' · ' + tel(p.id), acts: PORDER });
    }).join('');
    if (!total()) h += '<div class="dwrd-empty">할 일을 모두 마쳤습니다.</div>';
    return h + dwLine();
  }
  function pcSched() {
    function one(x) {
      return pit({ sc: x.id, title: mark(x.k) + ' ' + KIND[x.k] + ' ' + who(x), st: x.d ? chip(x) : dateBox(x), ord: x.item + (x.d ? ' · 서울시 가상구 ' + x.addr : '') });
    }
    var h = days().map(function (d) { return '<div class="dwrd-sec nt-day">' + (d === '2026-12-24' ? '오늘 ' + md(d) : when(d)) + '</div>' + onDay(d).map(one).join(''); }).join('');
    var un = S.sc.filter(function (x) { return !x.d; });
    if (un.length) h += '<div class="dwrd-sec nt-day">날짜 미정 ' + un.length + '</div>' + un.map(one).join('');
    return h;
  }
  function chipBtn(tab, t, n) { return '<button type="button" class="dwrd-chip" data-act="tab" data-tab="' + tab + '" aria-pressed="' + (S.tab === tab) + '">' + t + (n == null ? '' : '<i>' + n + '</i>') + '</button>'; }
  function pcHTML() {
    return '<button type="button" class="dwrd-tab' + (S.drawer ? ' is-open' : '') + '" data-act="drawer" aria-expanded="' + S.drawer + '"><span class="dwrd-tab-ic" aria-hidden="true">✅</span><span class="dwrd-tab-vt">내 할 일</span><span class="dwrd-tab-cnt">' + total() + '</span>' + (lates() ? '<span class="dwrd-tab-urg">늦음<br>' + lates() + '</span>' : '') + '</button>' +
      (S.drawer ? '<aside class="dwrd-drawer" aria-label="내 할 일"><div class="dwrd-head"><div class="dwrd-title"><h2>내 할 일</h2><span class="dwrd-sum">내 담당 주문만</span><button type="button" class="dwrd-x" data-act="drawer" aria-label="닫기">✕</button></div>' +
        '<div class="dwrd-chips">' + chipBtn('todo', '할 일', total()) + chipBtn('sched', '내 일정') + '</div></div><div class="dwrd-body">' + (S.tab === 'todo' ? pcTodo() : pcSched()) + '</div>' +
        '<div class="dwrd-foot"><span>처리하면 목록에서 빠집니다.</span><a href="#" data-act="else">알림 전체 보기 →</a></div></aside>' : '');
  }

  /* ── 그리기 ─────────────────────────────────────────────── */
  function draw() {
    if (PC) {
      var b0 = $('.dwrd-body'), y0 = b0 ? b0.scrollTop : 0;
      $('#nt-pc').innerHTML = pcHTML();
      if ($('.dwrd-body')) $('.dwrd-body').scrollTop = y0;
      return;
    }
    if (K === 'm1') {
      $('#nt-top').innerHTML = total() ? '<div class="foms-draft-resume nt-top"><button type="button" class="foms-draft-resume__bar" data-act="jump"><span class="foms-draft-resume__count">내 할 일 ' + total() + '건</span><span class="foms-draft-resume__hint' + (lates() ? ' is-late' : '') + '">' + (lates() ? '고객 컨펌 늦음 ' + lates() + '건 <i class="fas fa-chevron-down" aria-hidden="true"></i>' : '보기 <i class="fas fa-chevron-down" aria-hidden="true"></i>') + '</span></button></div>' : '';
      var pipe = $('.foms-tower__pipeline'), wasOpen = !!(pipe && pipe.open);
      $('#nt-root').innerHTML = '<section class="nt-box"><div class="foms-tower__head"><h2 class="foms-tower__head-title">✅ 내 할 일</h2></div>' + tabs() + '<div class="nt-list">' + listHTML() + '</div></section>' +
        pipeline(wasOpen, quick()) + QUEUE;
      return;
    }
    if (K === 'm2') {
      var fab = $('.nt-fab');
      fab.innerHTML = '✅ 내 할 일 <b' + (lates() ? ' class="is-late"' : '') + '>' + total() + '</b>';
      fab.hidden = S.sheet;
      if (pos && !S.sheet) pos = place(pos.x, pos.y);
      var host = $('#nt-sheet'), body = $('.foms-tower__sheet-body', host), y = body ? body.scrollTop : 0;
      host.innerHTML = !S.sheet ? '' : '<div class="foms-tower__sheet"><button type="button" class="foms-tower__sheet-backdrop" data-act="sheet" aria-label="닫기"></button><section class="foms-tower__sheet-panel" role="dialog" aria-modal="true" aria-label="내 할 일">' +
        '<div class="foms-tower__sheet-head"><span class="foms-tower__sheet-handle"></span><div class="foms-tower__sheet-bar"><span class="foms-tower__sheet-icon" aria-hidden="true"></span><div class="foms-tower__sheet-titlebox"><h2 class="foms-tower__sheet-title">내 할 일</h2></div><button type="button" class="foms-tower__sheet-icon" data-act="sheet" aria-label="닫기"><i class="fas fa-times" aria-hidden="true"></i></button></div>' + tabs() + '</div>' +
        '<div class="foms-tower__sheet-body nt-list">' + listHTML() + '</div></section></div>';
      body = $('.foms-tower__sheet-body', host);
      if (body) body.scrollTop = y;
    }
  }

  /* ── 창 · 알림 ──────────────────────────────────────────── */
  var toastT;
  function toast(t) {
    var el = $('#nt-toast');
    el.textContent = t; el.hidden = false;
    clearTimeout(toastT);
    toastT = setTimeout(function () { el.hidden = true; }, 3600);
  }
  var back;
  function modal(html, cls, id) {
    closeModal(); $('#nt-toast').hidden = true;
    back = document.activeElement;
    var w = document.createElement('div');
    w.id = 'nt-modal';
    w.innerHTML = '<div class="modal-backdrop fade show"></div><div class="modal fade show"' + (id ? ' id="' + id + '"' : '') + ' style="display:block" role="dialog" aria-modal="true"><div class="modal-dialog modal-dialog-centered ' + (cls || '') + '"><div class="modal-content">' + html + '</div></div></div>';
    document.body.appendChild(w);
    var f = $('.modal [data-first]', w) || $('.modal .btn-close', w) || $('.modal button', w);
    if (f) f.focus({ preventScroll: true });
    return w;
  }
  function closeModal() { var m = $('#nt-modal'); if (m) m.remove(); if (back && back.isConnected) back.focus({ preventScroll: true }); back = null; }
  function head(t) { return '<div class="modal-header"><h5 class="modal-title">' + t + '</h5><button type="button" class="btn-close" data-act="close" aria-label="닫기"></button></div>'; }
  function thumb(img) { return '<img class="img-thumbnail" height="64" src="' + IMG[img] + '" alt="">'; }
  function radio(name, id, text, on, tone) { return '<input type="radio" class="btn-check" name="' + name + '" id="' + id + '"' + (on ? ' checked' : '') + '><label class="btn btn-outline-' + tone + ' btn-sm" for="' + id + '">' + text + '</label>'; }

  function askAs(key) {
    modal('<div class="modal-body nt-ask">이 AS 도면을 확인했어요. 도면팀에 알려요.</div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-primary" data-first data-act="do-as-ok" data-for="' + key + '">확인</button></div>', 'modal-sm');
  }
  function askAsRev(key) {
    var a = find(key);
    modal(head('<i class="fas fa-undo"></i> 수정 요청') + '<div class="modal-body"><p class="nt-who">' + who(a) + ' · AS 도면 ' + a.ver + '</p><label class="form-label fw-bold" for="nt-memo">무엇을 고쳐야 하나요</label><textarea class="form-control" id="nt-memo" rows="4" data-first></textarea><div class="nt-err" id="nt-err" role="alert"></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-danger" data-act="do-as-rev" data-for="' + key + '">수정 요청 보내기</button></div>', 'modal-fullscreen-sm-down');
  }
  function askOk(key) {
    modal('<div class="modal-header"><h5 class="modal-title dw-fh-ok-title">고객컨펌 완료</h5><button type="button" class="btn-close" data-act="close" aria-label="닫기"></button></div><div class="modal-body"><p class="nt-who">' + who(find(key)) + ' · ' + find(key).ver + ' 도면</p><div class="dw-fh-ok-field"><label class="dw-fh-ok-label" for="nt-okmemo">메모</label><input type="text" class="dw-fh-ok-input" id="nt-okmemo" maxlength="200" placeholder="예: 이대로 해 주세요" data-first></div><div class="dw-fh-ok-notice">누르면 도면팀에 알림이 가요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.</div></div>' +
      '<div class="modal-footer"><button type="button" class="dw-fh-btn dw-fh-btn--quiet" data-act="close">닫기</button><button type="button" class="dw-fh-btn dw-fh-btn--confirm" data-act="do-ok" data-for="' + key + '">고객컨펌 완료</button></div>', 'modal-fullscreen-sm-down', 'dwCustomerOkModal');
  }
  function askSend(key) {
    var c = find(key);
    modal(head('<i class="fas fa-paper-plane"></i> ' + c.nm + ' 고객님께 ' + c.ver + ' 도면 보내기') + '<div class="modal-body">' +
      (c.ver !== '1차' ? '<div class="alert alert-primary py-2 small mb-2">고객이 예전 링크를 눌러도 이제 ' + c.ver + '만 보여요.</div>' : '') +
      (c.sent ? '<div class="alert alert-warning py-2 small mb-2"><span>' + c.sent + ' · ' + c.open + '</span> — 한 번 더 보낼까요? 새 링크가 가지만 예전 링크도 똑같이 최신 도면을 보여 줘요.</div>' : '') +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">받는 분</div><div class="d-flex align-items-center gap-2 flex-wrap"><span>' + c.nm + ' · 010-****-' + String(c.id) + '</span><button type="button" class="btn btn-link btn-sm p-0" data-act="else">번호 바꾸기</button></div></div>' +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">보낼 것</div><div class="d-flex gap-2 flex-wrap mb-2">' + thumb(c.img) + '</div><div class="btn-group flex-wrap dw-send-choice">' + radio('nt-kind', 'nk1', '도면만', 1, 'primary') + radio('nt-kind', 'nk2', '계약서만', 0, 'primary') + radio('nt-kind', 'nk3', '도면+계약서', 0, 'primary') + '</div></div>' +
      '<div class="mb-3"><div class="small fw-semibold text-muted mb-1">보내는 방법</div><div class="btn-group flex-wrap">' + radio('nt-ch', 'nc1', '카카오 알림톡', 1, 'secondary') + radio('nt-ch', 'nc2', '내 폰 문자', 0, 'secondary') + '</div></div>' +
      '<div class="mb-2"><div class="small fw-semibold text-muted mb-1">고객이 받는 모습</div><div class="small border rounded p-2 bg-light" id="nt-prev">링크 없는 알림톡이 가요. 고객이 [문서 받기]를 누르면 상담방에 [도면 보기] 버튼이 가요.</div></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">닫기</button><button type="button" class="btn btn-primary" id="nt-send" data-act="do-send" data-for="' + key + '">알림톡 보내기</button></div>', 'modal-dialog-scrollable modal-fullscreen-sm-down', 'dwCustomerSendModal');
  }
  function askRev(key) {
    var c = find(key);
    modal(head('<i class="fas fa-undo"></i> <span>수정 요청</span>') + '<div class="modal-body"><div class="mb-3"><label class="form-label fw-bold">대상 도면 선택 (다중 선택 가능)</label><div class="dw-revision-drawing-preview mb-2"><div class="dw-revision-drawing-preview__stage" id="nt-stage"><div class="text-muted small py-4 text-center">아래 도면을 선택하면 크게 표시됩니다.</div></div></div>' +
      '<div class="row g-2 mb-2" id="dw-revision-target-cards"><div class="col-6 col-md-4"><div class="drawing-target-card border rounded p-2 text-center" role="button" tabindex="0" aria-pressed="false" data-act="pick" data-img="' + c.img + '"><div class="drawing-target-preview mb-2"><img src="' + IMG[c.img] + '" alt=""></div><div class="fw-bold small">1번</div><div class="small text-muted text-truncate">' + c.nm + '_' + c.ver + '.jpg</div></div></div></div><div class="form-text">수정이 필요한 도면을 선택하세요. 도면이 2장 이상이면 꼭 골라요.</div></div>' +
      '<div class="mb-3"><label class="form-label fw-bold" for="nt-memo">수정 요청 메모 (필수)</label><textarea class="form-control" id="nt-memo" rows="4" placeholder="예: 거실장 높이 2400으로 변경 필요"></textarea><div class="nt-err" id="nt-err" role="alert"></div></div>' +
      '<div class="mb-3"><label class="form-label fw-bold">참고 이미지/파일 (선택)</label><div class="border border-dashed rounded p-4 text-center mb-2"><i class="fas fa-cloud-upload-alt fa-2x text-muted mb-2"></i><div class="text-muted">파일을 드래그하거나 클릭하여 선택하세요 · Ctrl+V 붙여넣기 가능</div></div></div></div>' +
      '<div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-danger" data-act="do-rev" data-for="' + key + '">수정 요청 보내기</button></div>', 'modal-xl modal-fullscreen-sm-down modal-dialog-scrollable', 'dwRevisionModal');
  }
  function zoom(img) {
    closeZoom();
    var z = document.createElement('div');
    z.className = 'foms-lightbox'; z.id = 'nt-zoom';
    z.innerHTML = '<div class="foms-lightbox__stage"><img class="foms-lightbox__img" src="' + IMG[img] + '" alt="도면" data-act="zoom-in"></div><button type="button" class="foms-lightbox__close" data-act="zoom-out" aria-label="닫기">×</button>';
    document.body.appendChild(z);
    $('.foms-lightbox__close', z).focus({ preventScroll: true });
  }
  function closeZoom() { var z = $('#nt-zoom'); if (z) z.remove(); }

  function memo(msg) {
    var m = $('#nt-memo');
    if (m.value.trim()) return true;
    $('#nt-err').textContent = msg; m.focus();
    return false;
  }
  function toDrawing(key) { var x = find(key); drop(key); S.dw.unshift({ id: x.id, nm: x.nm, days: 0 }); }

  /* ── 누르기 ─────────────────────────────────────────────── */
  /* 펼친 줄의 도면과 단추가 한 화면에 다 들어오게 맞춘다 */
  function keepTop(key) {
    var el = $('[data-key="' + key + '"]'), box = $('.foms-tower__sheet-body');
    if (!el) return;
    var r = el.getBoundingClientRect(), top, end;
    if (box) { var b = box.getBoundingClientRect(); top = b.top; end = b.bottom; }
    else { top = $('.erp-mobile-shell-header').getBoundingClientRect().bottom + $('.nt-tabs').offsetHeight; end = $('.erp-mobile-bottom-nav').getBoundingClientRect().top; }
    if (r.top >= top && (S.open !== key || r.bottom <= end - 6)) return;
    var by = r.top - top - 8;
    if (box) box.scrollTop += by; else window.scrollBy(0, by);
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest('[data-act]'), link = e.target.closest('a,button[type=submit]');
    if (link) e.preventDefault();
    if (!a) {
      if (e.target.classList && e.target.classList.contains('modal')) { closeModal(); return; }
      if (PC && S.drawer && !e.target.closest('.dwrd,#nt-modal,#nt-zoom')) { S.drawer = false; draw(); return; }
      if (link || e.target.closest('button')) toast('목업에서는 이 단추가 움직이지 않습니다.');
      return;
    }
    var act = a.getAttribute('data-act'), it = a.closest('[data-key]'), key = a.getAttribute('data-for') || (it ? it.getAttribute('data-key') : '');
    var sc = a.closest('[data-sc]'), num = sc ? sc.getAttribute('data-sc') : key.split(':')[1];
    switch (act) {
      case 'toggle': S.open = S.open === key ? '' : key; draw(); keepTop(key); break;
      case 'tab': S.tab = a.getAttribute('data-tab'); S.open = ''; draw(); var bx = $('.foms-tower__sheet-body') || $('.dwrd-body'); if (bx) bx.scrollTop = 0; break;
      case 'dw': S.dwOpen = !S.dwOpen; draw(); break;
      case 'jump': S.tab = 'todo'; draw(); toBox('smooth'); break;
      case 'drawer': S.drawer = !S.drawer; draw(); break;
      case 'sheet': S.sheet = !S.sheet; draw(); break;
      case 'zoom': zoom(a.getAttribute('data-img')); break;
      case 'zoom-in': a.parentNode.classList.toggle('is-zoom'); break;
      case 'zoom-out': closeZoom(); break;
      case 'close': closeModal(); break;
      case 'call': toast('실제 화면에서는 고객에게 전화가 걸립니다.'); break;
      case 'order': toast('실제 화면에서는 #' + num + ' 주문이 열립니다.'); break;
      case 'else': toast('지금 쓰는 화면으로 넘어가는 단추입니다. 목업에는 넣지 않았습니다.'); break;
      case 'as-ok': askAs(key); break;
      case 'as-rev': askAsRev(key); break;
      case 'ok': askOk(key); break;
      case 'send': askSend(key); break;
      case 'rev': askRev(key); break;
      case 'pick': a.classList.toggle('selected'); var on = a.classList.contains('selected'); a.setAttribute('aria-pressed', on); $('#nt-stage').innerHTML = on ? '<img class="nt-stage-img" src="' + IMG[a.getAttribute('data-img')] + '" alt="">' : '<div class="text-muted small py-4 text-center">아래 도면을 선택하면 크게 표시됩니다.</div>'; break;
      case 'do-as-ok': closeModal(); drop(key); draw(); toast('확인했어요.'); break;
      case 'do-as-rev': if (!memo('무엇을 고쳐야 하는지 적어 주세요.')) return; toDrawing(key); closeModal(); draw(); toast('수정 요청 전송 완료'); break;
      case 'do-rev': if (!memo('수정 요청 메모를 입력해주세요.')) return; toDrawing(key); closeModal(); draw(); toast('수정 요청 전송 완료'); break;
      case 'do-ok': closeModal(); drop(key); draw(); toast('고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.'); break; case 'do-date': saveDate(a.getAttribute('data-for'), a.getAttribute('data-v')); break;
      case 'do-send':
        var c = find(key), mine = $('#nc2').checked;
        c.sent = '12/24 16:00 ' + (mine ? '링크만 만듦' : '알림톡'); c.open = mine ? '보냈는지는 기록되지 않음' : '링크 아직 안 열림'; c.days = 0;
        closeModal(); S.open = ''; draw(); toast(mine ? '문자 앱을 열었어요.' : c.nm + ' 고객님께 ' + c.ver + ' 도면을 보냈어요.'); break;
    }
    tell();
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t.name === 'nt-ch' || t.name === 'nt-kind') {
      var mine = $('#nc2').checked, k = $('#nk2').checked ? '[계약서 보기] 버튼이 가요.' : $('#nk3').checked ? '[도면 보기][계약서 보기] 버튼이 함께 가요.' : '[도면 보기] 버튼이 가요.';
      $('#nt-send').textContent = mine ? '내 문자 앱 열기' : '알림톡 보내기';
      $('#nt-prev').textContent = mine ? '내 휴대폰 문자 앱이 열리고 링크가 적혀 있어요.' : '링크 없는 알림톡이 가요. 고객이 [문서 받기]를 누르면 상담방에 ' + k;
    }
    var id = t.getAttribute && t.getAttribute('data-date');
    if (id && t.value) {
      var x = S.sc.filter(function (s) { return String(s.id) === id; })[0], v = t.value;
      t.value = '';
      modal('<div class="modal-body nt-ask">' + x.nm + ' 고객 ' + KIND[x.k] + '일을 ' + md(v) + '로 저장할까요?</div><div class="modal-footer"><button type="button" class="btn btn-secondary" data-act="close">취소</button><button type="button" class="btn btn-primary" data-first data-act="do-date" data-for="' + id + '" data-v="' + v + '">저장</button></div>', 'modal-sm');
      tell();
    }
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.matches && e.target.matches('.drawing-target-card')) e.target.click();
    if (e.key !== 'Escape') return;
    if ($('#nt-zoom')) closeZoom(); else if ($('#nt-modal')) closeModal(); else if (S.sheet) { S.sheet = false; draw(); } else if (PC && S.drawer) { S.drawer = false; draw(); }
  });

  /* ── 단추 옮기기 ─────────────────────────────────────────
     꾹 누르면(0.4초) 단추가 들리고, 끌어서 놓은 자리에 그대로 있다. 그냥 누르면 창이 열린다.
     누르자마자 밀면 화면이 움직인다. 마우스는 화면을 밀 일이 없어 바로 끌어도 옮겨진다 */
  var HOLD = 400, GAP = 8, pos = null, hold = null, skip = 0, touched = 0;
  function area() {
    return { t: $('.erp-mobile-shell-header').getBoundingClientRect().bottom + GAP, b: $('.erp-mobile-bottom-nav').getBoundingClientRect().top - GAP, l: GAP, r: document.documentElement.clientWidth - GAP };
  }
  function place(x, y) {
    var f = $('.nt-fab'), a = area();
    x = Math.round(Math.max(a.l, Math.min(x, a.r - f.offsetWidth)));
    y = Math.round(Math.max(a.t, Math.min(y, a.b - f.offsetHeight)));
    f.style.left = x + 'px'; f.style.top = y + 'px'; f.style.bottom = 'auto';
    return { x: x, y: y };
  }
  /* + 단추를 덮으면 새 주문을 못 만든다 — 겹친 만큼 위로 비켜 놓는다 */
  function aside(p) {
    var f = $('.nt-fab'), q = $('.foms-shell-fab').getBoundingClientRect();
    if (p.x + f.offsetWidth + GAP <= q.left || p.x >= q.right + GAP || p.y + f.offsetHeight + GAP <= q.top || p.y >= q.bottom + GAP) return p;
    return place(p.x, q.top - f.offsetHeight - GAP);
  }
  function lift() { if (!hold) return; hold.up = true; $('.nt-fab').classList.add('is-up'); if (navigator.vibrate) navigator.vibrate(15); }
  function letGo() { if (hold) clearTimeout(hold.t); hold = null; $('.nt-fab').classList.remove('is-up'); }
  function press(x, y, mouse) {
    var r = $('.nt-fab').getBoundingClientRect();
    hold = { x: x, y: y, dx: x - r.left, dy: y - r.top, mouse: mouse, t: setTimeout(lift, HOLD) };
  }
  function drag(x, y, e) {
    if (!hold) return;
    var far = Math.abs(x - hold.x) + Math.abs(y - hold.y) > 8;
    if (!hold.up) { if (!far) return; if (!hold.mouse) { letGo(); return; } clearTimeout(hold.t); lift(); }
    if (e.cancelable) e.preventDefault();
    if (far) hold.moved = true;
    if (hold.moved) pos = place(x - hold.dx, y - hold.dy);
  }
  function drop1(e) {
    if (!hold) return;
    var moved = hold.moved;
    letGo();
    if (!moved) return;
    pos = aside(pos); skip = Date.now() + 400;
    if (e && e.cancelable) e.preventDefault();
  }
  function movable() {
    var f = $('.nt-fab');
    f.addEventListener('touchstart', function (e) { touched = Date.now(); if (e.touches.length > 1) { letGo(); return; } press(e.touches[0].clientX, e.touches[0].clientY); }, { passive: true });
    f.addEventListener('touchmove', function (e) { drag(e.touches[0].clientX, e.touches[0].clientY, e); }, { passive: false });
    f.addEventListener('touchend', function (e) { touched = Date.now(); drop1(e); });
    f.addEventListener('touchcancel', letGo);
    f.addEventListener('mousedown', function (e) { if (e.button === 0 && Date.now() - touched > 800) { skip = 0; e.preventDefault(); press(e.clientX, e.clientY, true); } });
    document.addEventListener('mousemove', function (e) { if (hold && hold.mouse) drag(e.clientX, e.clientY, e); });
    document.addEventListener('mouseup', function (e) { if (hold && hold.mouse) drop1(e); });
    f.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    f.addEventListener('click', function (e) { if (Date.now() < skip) { e.stopPropagation(); e.preventDefault(); } }, true);
    window.addEventListener('resize', function () { if (pos && !f.hidden) pos = place(pos.x, pos.y); });
  }
  /* 장면 [단추 옮기기] — 손가락 자국이 단추를 꾹 눌러 오른쪽 가운데로 옮긴다 */
  var demo = 0;
  function show() {
    var f = $('.nt-fab'), me = ++demo, dot = $('#nt-dot'), a;
    f.removeAttribute('style'); pos = null;
    var r = f.getBoundingClientRect(), a0 = { x: r.left, y: r.top }; a = area();
    var a1 = { x: a.r - f.offsetWidth, y: a.t + (a.b - a.t) * .42 };
    function at(p) { dot.style.left = p.x + f.offsetWidth / 2 + 'px'; dot.style.top = p.y + f.offsetHeight / 2 + 'px'; }
    function end() { f.classList.remove('is-up'); dot.hidden = true; }
    at(a0); dot.hidden = false; dot.className = 'nt-dot';
    setTimeout(function () { if (me !== demo) return; dot.classList.add('is-down'); }, 300);
    setTimeout(function () {
      if (me !== demo) return;
      f.classList.add('is-up');
      var t0 = 0;
      requestAnimationFrame(function step(t) {
        if (me !== demo) return;
        t0 = t0 || t;
        var k = Math.min(1, Math.max(0, (t - t0 - 350) / 1100)), z = k < .5 ? 2 * k * k : 1 - Math.pow(2 - 2 * k, 2) / 2;
        var p = { x: a0.x + (a1.x - a0.x) * z, y: a0.y + (a1.y - a0.y) * z };
        pos = place(p.x, p.y); at(pos);
        if (k < 1) requestAnimationFrame(step); else setTimeout(function () { if (me === demo) end(); }, 350);
      });
    }, 300 + HOLD);
    return end;
  }
  function stopShow() { demo++; var d = $('#nt-dot'); if (d) d.hidden = true; if (!hold && $('.nt-fab')) $('.nt-fab').classList.remove('is-up'); }

  /* ── 장면(바깥 단추) ───────────────────────────────────── */
  function toBox(how) {
    var el = NOW || K === 'm2' ? $('#nt-root') : $('.nt-box'), hd = $('.erp-mobile-shell-header');
    if (el) window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - (hd ? hd.getBoundingClientRect().height : 0) - 10, behavior: how || 'auto' });
  }
  function scene(n) {
    closeModal(); closeZoom(); S.open = ''; S.tab = n === 'sched' ? 'sched' : 'todo';
    if (PC) { S.drawer = n !== 'closed'; draw(); if ($('.dwrd-body')) $('.dwrd-body').scrollTop = 0; if (n === 'draw') zoom('as1'); tell(); return; }
    if (n === 'draw') { var first = S.as[0] ? 'as:' + S.as[0].id : S.cf[0] ? 'cf:' + S.cf[0].id : ''; S.open = first; }
    S.sheet = K === 'm2' && n !== 'top' && n !== 'move';
    stopShow();
    draw();
    if (n === 'top') window.scrollTo(0, 0); else if (K === 'm2') window.scrollTo(0, 0); else toBox();
    if (NOW && n !== 'top') toBox();
    if (n === 'move' && K === 'm2') show();
    tell();
  }
  function tell() { try { parent.postMessage({ nt: 'state', k: K, n: total() }, '*'); } catch (x) { /* 혼자 열렸을 때 */ } }
  window.addEventListener('message', function (e) {
    var d = e.data || {};
    if (d.nt === 'scene') scene(d.v);
    if (d.nt === 'reset') { S = fresh(); pos = null; if ($('.nt-fab')) $('.nt-fab').removeAttribute('style'); draw(); scene(d.v); }
  });

  if (NOW || K === 'm2') $('#nt-root').innerHTML = nowHTML();
  if (K === 'm2') movable();
  if (!NOW) draw();
  tell();
  try { parent.postMessage({ nt: 'ready', k: K }, '*'); } catch (x) { /* 혼자 열렸을 때 */ }
})();
