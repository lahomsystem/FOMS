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
      gone: [{ id: 9028, nm: '노견본', d: '2026-12-19', won: 35 }, { id: 9017, nm: '구연습', d: '2026-12-11', won: 80 }],
      sc: [
        { d: '2026-12-22', k: 'construction', id: 9044, nm: '문가정', item: '붙박이장', addr: '시험로 14', step: '시공 완료 전' },
        { d: '2026-12-18', k: 'construction', id: 9036, nm: '배모의', item: '주방 싱크대', addr: '시험로 6', step: '출고 전', won: 64 },
        { d: '2026-12-24', k: 'construction', id: 9051, nm: '서견본', item: '붙박이장', addr: '시험로 3', done: true },
        { d: '2026-12-24', k: 'construction', id: 9055, nm: '안연습', item: '신발장', addr: '시험로 21', step: '출고 전' },
        { d: '2026-12-24', k: 'measure', id: 9130, nm: '한가상', item: '붙박이장', addr: '시험로 8' },
        { d: '2026-12-24', k: 'as', id: 8990, nm: '오예시', item: '경첩 교체', addr: '시험로 15' },
        { d: '2026-12-26', k: 'construction', id: 9073, nm: '조연습', item: '신발장', addr: '시험로 7' },
        { d: '2026-12-28', k: 'construction', id: 9069, nm: '윤표본', item: '주방 싱크대', addr: '시험로 30' },
        { d: '2026-12-28', k: 'as', id: 9101, nm: '이예시', item: '문짝 수정', addr: '시험로 11' },
        { d: '2026-12-29', k: 'construction', id: 9102, nm: '김가상', item: '붙박이장', addr: '시험로 1' },
        { d: '2026-12-30', k: 'measure', id: 9133, nm: '신보기', item: '드레스룸', addr: '시험로 42' },
        { d: '2027-01-05', k: 'construction', id: 9080, nm: '표가상', item: '붙박이장', addr: '시험로 22' },
        { d: '2027-01-06', k: 'construction', id: 9110, nm: '최보기', item: '주방 싱크대', addr: '시험로 9', won: 210 },
        { d: '2027-01-08', k: 'construction', id: 9093, nm: '장임시', item: '드레스룸', addr: '시험로 12' },
        { d: '2027-01-08', k: 'construction', id: 9098, nm: '임가정', item: '신발장', addr: '시험로 40', won: 55 },
        { d: '2027-01-13', k: 'construction', id: 9133, nm: '신보기', item: '드레스룸', addr: '시험로 42', step: '실측 12/30', won: 260 },
        { d: '', k: 'construction', id: 9115, nm: '정시험', item: '신발장', addr: '시험로 18' },
        { d: '', k: 'construction', id: 9121, nm: '강모의', item: '붙박이장', addr: '시험로 33' },
        { d: '', k: 'as', id: 9087, nm: '박견본', item: '서랍 앞판 제작', addr: '시험로 5' },
        { d: '', k: 'measure', id: 9128, nm: '권시험', item: '붙박이장', addr: '시험로 27' }
      ],
      tab: 'todo', open: '', dwOpen: false, goneOpen: false, drawer: PC, sheet: false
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

  /* 시공 줄 딱지 — 시공일까지 남은 것을 빠짐없이 적는다: 어디까지 왔나 하나 + 남은 잔금 하나. 남은 것이 없으면 '확인 끝', 시공까지 마쳤으면 '시공 완료'.
     시공일이 지났거나 3영업일 안(12/25 는 쉬는 날이라 12/30 까지)이면 빨강, 그보다 멀면 노랑 */
  var TODAY = '2026-12-24', NEAR = '2026-12-30';
  function has(list, x) { return list.some(function (y) { return y.id === x.id; }); }
  function chipsOf(x) {
    if (x.k === 'as') return has(S.as, x) ? [['warn', 'AS 도면 확인 전']] : [];
    if (x.k !== 'construction') return [];
    if (x.done) return [['ok', '✓ 시공 완료']];
    var tone = x.d <= NEAR ? 'risk' : 'warn', out = [];
    var step = has(S.cf, x) ? '고객컨펌 전' : has(S.dw, x) ? '도면 작업 중' : x.step;
    var pay = S.pay.filter(function (p) { return p.id === x.id; })[0], won = pay ? pay.won : x.won;
    if (step) out.push([tone, step]);
    if (won) out.push([tone, '잔금 ' + won + '만']);
    return out.length ? out : [['ok', '✓ 확인 끝']];
  }
  function chips(x) { return chipsOf(x).map(function (c) { return '<span class="foms-tower__chip foms-tower__chip--' + c[0] + '">' + c[1] + '</span>'; }); }
  /* 탭의 빨간 숫자 — 시공일이 지났거나 코앞인데 남은 것이 있는 시공 */
  function urgent() { return S.sc.filter(function (x) { return x.d && x.k === 'construction' && chipsOf(x)[0][0] === 'risk'; }).length; }
  function overdue() { return S.sc.filter(function (x) { return x.d && x.d < TODAY; }).sort(function (a, b) { return a.d < b.d ? 1 : -1; }); }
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
  function goneLine() {
    if (!S.gone.length) return '';
    return '<div class="nt-dw"><button type="button" class="nt-dw-btn" data-act="gone" aria-expanded="' + S.goneOpen + '"><span>잔금 미수 · 시공 끝남 <b>' + S.gone.length + '건</b></span><i class="fas fa-chevron-' + (S.goneOpen ? 'up' : 'down') + '" aria-hidden="true"></i></button>' +
      (S.goneOpen ? '<ul>' + S.gone.map(function (x) { return '<li data-sc="' + x.id + '"><a class="nt-dw-link" href="#" data-act="order"><b>' + x.nm + '</b> <span class="nt-no">#' + x.id + '</span><span class="nt-dw-day">시공 ' + md(x.d) + ' · ' + x.won + '만</span></a></li>'; }).join('') + '</ul>' : '') + '</div>';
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
    S.sc.forEach(function (x) { if (x.d >= TODAY && ds.indexOf(x.d) < 0) ds.push(x.d); });
    return ds.sort();
  }
  var RANK = { construction: 0, measure: 1, as: 2 };
  function onDay(d) { return S.sc.filter(function (x) { return x.d === d; }).sort(function (a, b) { return RANK[a.k] - RANK[b.k]; }); }
  function scRow(x) {
    var over = x.d < TODAY, c = chips(x);
    return '<div class="foms-tower__field nt-sc' + (over ? ' foms-tower__field--risk is-late' : '') + '" data-sc="' + x.id + '"><a class="foms-tower__field-main" href="#" data-act="order">' +
      '<span class="foms-tower__field-time">' + mark(x.k) + KIND[x.k] + (over ? '<small>' + dday(x.d) + '</small>' : '') + '</span><span class="foms-tower__field-body">' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-name">' + x.nm + ' <span class="nt-no">#' + x.id + '</span></span>' + (c[0] || '') + '</span>' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-addr">' + (over ? md(x.d) + ' · ' + x.item : x.item + ' · 서울시 가상구 ' + x.addr) + '</span>' + (c[1] || '') + '</span></span></a>' +
      '<a class="foms-tower__field-call" href="#" data-act="call" aria-label="' + x.nm + ' 고객에게 전화"><i class="fas fa-phone" aria-hidden="true"></i></a></div>';
  }
  function dateBox(x) {
    if (x.k !== 'construction') return '<span class="nt-none">' + (x.k === 'as' ? '방문일' : '실측일') + ' 미정</span>';
    return '<label class="nt-date"><span>' + KIND[x.k] + '일</span><input type="date" class="form-control form-control-sm erp-dashboard-date-input" data-date="' + x.id + '" min="2026-12-24" aria-label="' + x.nm + ' ' + KIND[x.k] + '일"></label>';
  }
  function unRow(x) {
    return '<div class="foms-tower__field nt-sc nt-un" data-sc="' + x.id + '"><a class="foms-tower__field-main" href="#" data-act="order">' +
      '<span class="foms-tower__field-time">' + mark(x.k) + KIND[x.k] + '</span><span class="foms-tower__field-body">' +
      '<span class="foms-tower__field-line"><span class="foms-tower__field-name">' + x.nm + ' <span class="nt-no">#' + x.id + '</span></span></span>' +
      '<span class="foms-tower__field-addr">' + x.item + '</span></span></a>' + dateBox(x) + '</div>';
  }
  function schedHTML() {
    var od = overdue(), h = od.length ? sec('시공일 지남 ' + od.length + '건', '', '', od.map(scRow).join('')) : '';
    h += goneLine() + days().map(function (d) {
      return sec((d === TODAY ? '오늘 ' : '') + md(d), d === TODAY ? '' : dday(d), '', onDay(d).map(scRow).join(''));
    }).join('');
    var un = S.sc.filter(function (x) { return !x.d; });
    if (un.length) h += sec('날짜 미정 ' + un.length + '건', '', '', un.map(unRow).join(''));
    return h;
  }
  function tabs() {
    return '<div class="foms-tower__daytabs nt-tabs" role="tablist">' +
      '<button type="button" role="tab" class="foms-tower__daytab' + (S.tab === 'todo' ? ' is-active' : '') + '" data-act="tab" data-tab="todo" aria-selected="' + (S.tab === 'todo') + '">할 일 <span class="foms-tower__daytab-n">' + total() + '</span></button>' +
      '<button type="button" role="tab" class="foms-tower__daytab' + (S.tab === 'sched' ? ' is-active' : '') + '" data-act="tab" data-tab="sched" aria-selected="' + (S.tab === 'sched') + '">내 일정' + (urgent() ? ' <span class="foms-tower__daytab-n is-late">' + urgent() + '</span>' : '') + '</button></div>';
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
        key: 'cf:' + c.id, nm: c.nm, title: who(c), st: st(late(c) ? 'late' : 'new', c.sent ? (c.link ? (c.days ? '링크 만든 지 ' + c.days + '일' : '방금 만듦') : c.days ? '보낸 지 ' + c.days + '일' : '방금 보냄') : '도면 온 지 ' + c.days + '일'),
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
      var over = x.d && x.d < TODAY;
      return pit({ sc: x.id, title: mark(x.k) + ' ' + KIND[x.k] + ' <a class="nt-go" href="#" data-act="order">' + who(x) + '</a>', st: x.d ? '<span class="nt-chips">' + chips(x).join('') + '</span>' : dateBox(x),
        ord: over ? '<span class="nt-over">' + when(x.d) + '</span> · ' + x.item : x.item + (x.d ? ' · 서울시 가상구 ' + x.addr : '') });
    }
    var od = overdue(), h = od.length ? '<div class="dwrd-sec dwrd-sec--late nt-day">시공일 지남 ' + od.length + '</div>' + od.map(one).join('') : '';
    h += goneLine() + days().map(function (d) { return '<div class="dwrd-sec nt-day">' + (d === TODAY ? '오늘 ' + md(d) : when(d)) + '</div>' + onDay(d).map(one).join(''); }).join('');
    var un = S.sc.filter(function (x) { return !x.d; });
    if (un.length) h += '<div class="dwrd-sec nt-day">날짜 미정 ' + un.length + '</div>' + un.map(one).join('');
    return h;
  }
  function chipBtn(tab, t, n, late) { return '<button type="button" class="dwrd-chip' + (late ? ' dwrd-chip--urgent' : '') + '" data-act="tab" data-tab="' + tab + '" aria-pressed="' + (S.tab === tab) + '">' + t + (n ? '<i>' + n + '</i>' : '') + '</button>'; }
  function pcHTML() {
    return '<button type="button" class="dwrd-tab' + (S.drawer ? ' is-open' : '') + '" data-act="drawer" aria-expanded="' + S.drawer + '"><span class="dwrd-tab-ic" aria-hidden="true">✅</span><span class="dwrd-tab-vt">내 할 일</span><span class="dwrd-tab-cnt">' + total() + '</span>' + (lates() ? '<span class="dwrd-tab-urg">늦음<br>' + lates() + '</span>' : '') + '</button>' +
      (S.drawer ? '<aside class="dwrd-drawer" aria-label="내 할 일"><div class="dwrd-head"><div class="dwrd-title"><h2>내 할 일</h2><span class="dwrd-sum">내 담당 주문만</span><button type="button" class="dwrd-x" data-act="drawer" aria-label="닫기">✕</button></div>' +
        '<div class="dwrd-chips">' + chipBtn('todo', '할 일', total()) + chipBtn('sched', '내 일정', urgent(), true) + '</div></div><div class="dwrd-body">' + (S.tab === 'todo' ? pcTodo() : pcSched()) + '</div>' +
        '<div class="dwrd-foot"><span>처리하면 목록에서 빠집니다.</span><a href="#" data-act="else">알림 전체 보기 →</a></div></aside>' : '');
  }

