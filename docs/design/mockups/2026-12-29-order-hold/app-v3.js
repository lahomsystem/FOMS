/* 주문 보류 시안 v3 — PC 와 휴대폰이 한 벌을 같이 쓴다. 자료는 v1 과 같고 모두 가상이다. */
(function () {
  'use strict';
  var PC = window.__K === 'pc', WHO = window.__WHO, PP = WHO === 'pp', FREE = '한프리', ORG = '가상가구', TODAY = '2026-12-29', WD = '일월화수목금토';
  var STAGES = ['주문접수', '실측', '도면', '고객컨펌', '생산', '시공', 'CS', '완료', 'AS처리'];
  var TEAM = { '주문접수': 'CS팀', '실측': '영업팀', '도면': '도면팀', '고객컨펌': '영업팀', '생산': '생산팀', '시공': '시공팀', 'CS': 'CS팀', 'AS처리': 'CS팀' };
  var TEAMS = ['CS팀', '영업팀', '도면팀', '생산팀', '시공팀'];
  /* 단계마다 고르는 까닭 [글, 확인 담당, 시공일도 미정으로 바꾸는 까닭인지] */
  var WHY = {
    '주문접수': [['고객이 날짜를 못 정함', 'CS팀'], ['현장 공사가 안 끝남', 'CS팀'], ['고객과 연락이 안 됨', 'CS팀']],
    '실측': [['현장 공사가 안 끝남', 'CS팀'], ['고객이 실측을 미룸', 'CS팀'], ['다시 실측해야 함', '영업팀']],
    '도면': [['색상 · 자재를 못 정함', '영업팀'], ['실측 치수 다시 확인', '영업팀'], ['제품을 바꾸는 중', '영업팀']],
    '고객컨펌': [['고객 답을 기다림', '영업팀'], ['금액을 다시 상의함', '영업팀'], ['고객이 시공을 미룸', '영업팀', 1]],
    '생산': [['자재가 안 들어옴', '생산팀'], ['도면을 다시 확인', '도면팀'], ['고객이 시공을 미룸', '영업팀', 1]],
    '시공': [['현장이 준비 안 됨', '영업팀', 1], ['제품이 빠지거나 파손됨', '생산팀'], ['고객이 시공을 미룸', '영업팀', 1]],
    'CS': [['잔금 확인을 기다림', '영업팀'], ['고객 불편을 확인 중', 'CS팀'], ['추가 시공이 남음', '시공팀']],
    'AS처리': [['부품을 기다림', '생산팀'], ['고객이 방문을 미룸', 'CS팀'], ['유상 · 무상을 상의 중', 'CS팀']]
  };
  /* 보류 중에 넘기면 가는 곳. 협력사는 자기가 넘기는 두 단계만 있다. */
  var NEXT = { '주문접수': '실측', '실측': '도면', '도면': '고객컨펌', '고객컨펌': '생산', '생산': '시공', '시공': 'CS', 'CS': '완료', 'AS처리': '완료', '실측 예정': '도면 작업 중', '도면 확인 대기': '생산 중' };
  /* 협력사가 고르는 까닭. 확인 담당은 늘 그 협력사가 먼저다. */
  var WHYP = {
    '실측 예정': [['고객이 날짜를 못 정함'], ['현장 공사가 안 끝남'], ['고객과 연락이 안 됨']],
    '도면 작업 중': [['색상 · 자재를 못 정함'], ['제품을 바꾸는 중'], ['고객이 시공을 미룸']],
    '도면 확인 대기': [['고객 답을 기다림'], ['색상 · 자재를 못 정함'], ['고객이 시공을 미룸']],
    '생산 중': [['고객이 시공을 미룸'], ['제품을 바꿔야 함'], ['현장 공사가 안 끝남']],
    '시공 예정': [['현장이 준비 안 됨'], ['고객이 시공을 미룸'], ['고객과 연락이 안 됨']],
    'AS 진행 중': [['고객이 방문을 미룸'], ['고객과 연락이 안 됨']]
  };
  function freshPP() {
    return [
      { id: 9205, nm: '구예시', st: '도면 확인 대기', turn: 1, q: '고객과 도면을 확인한 뒤 승인 또는 수정 요청', item: '드레스룸', ad: '시험로 51', c: '2027-01-12' },
      { id: 9208, nm: '유견본', st: '도면 작업 중', q: '저희 도면팀이 도면을 그리고 있습니다', item: '붙박이장', ad: '시험로 53', c: '2027-01-14', h: { why: '색상 · 자재를 못 정함', team: ORG, from: '2026-12-22', chk: '2026-12-28', memo: '' } },
      { id: 9201, nm: '남가상', st: '생산 중', q: '공장에서 만들고 있습니다', item: '붙박이장', ad: '시험로 55', c: '2027-01-05', h: { why: '자재가 안 들어옴', team: '본사', from: '2026-12-26', chk: '2026-12-31', memo: '' } },
      { id: 9203, nm: '민시험', st: '생산 중', q: '공장에서 만들고 있습니다', items: ['붙박이장', '신발장'], ad: '시험로 57', c: '2027-01-07' },
      { id: 9211, nm: '허모의', st: '시공 예정', q: '시공을 기다리고 있습니다', item: '주방 싱크대', ad: '시험로 59', c: '2026-12-31' },
      { id: 9214, nm: '장연습', st: '실측 예정', q: '실측을 기다리고 있습니다', item: '붙박이장', ad: '시험로 61', c: '', h: { why: '고객이 날짜를 못 정함', team: ORG, from: '2026-12-25', chk: '2027-01-02', memo: '' } },
      { id: 9190, nm: '노표본', st: '완료', q: '끝났습니다 · 눌러서 완공 사진 · AS 접수', item: '붙박이장', ad: '시험로 63', c: '2026-12-15' }
    ];
  }
  function fresh() {
    var a = PP ? freshPP() : freshAll();
    a.forEach(function (o) { if (o.items) o.item = o.items.join(', '); });
    return WHO === 'free' ? a.filter(function (o) { return o.by === FREE; }) : a;
  }
  function freshAll() {
    return [
      { id: 9098, nm: '강모의', st: '고객컨펌', q: '고객 컨펌', item: '드레스룸', ad: '시험로 22', m: '2026-12-08', c: '2027-01-12', by: '한영업', h: { why: '고객 답을 기다림', team: '영업팀', from: '2026-12-16', chk: '2026-12-27', memo: '' } },
      { id: 9102, nm: '최보기', st: '도면', q: '도면 작성', item: '주방 싱크대', ad: '시험로 9', m: '2026-12-21', c: '2027-01-14', by: '한프리', h: { why: '색상 · 자재를 못 정함', team: '한프리', from: '2026-12-24', chk: '2026-12-29', memo: '상판 색 두 가지 중에서 고르는 중' } },
      { id: 9110, nm: '정시험', st: '고객컨펌', al: '컨펌 6일째', q: '고객 컨펌', item: '붙박이장', ad: '시험로 1', m: '2026-12-15', c: '2027-01-08', by: '한프리' },
      { id: 9087, nm: '조연습', st: '생산', q: '생산', items: ['붙박이장', '신발장'], ad: '시험로 7', m: '2026-12-10', c: '2027-01-05', by: '한프리', h: { why: '자재가 안 들어옴', team: '생산팀', from: '2026-12-26', chk: '2026-12-31', memo: '신발장 문짝 자재', items: ['신발장'] } },
      { id: 9138, nm: '이예시', st: '실측', al: '실측일 미정', q: '실측', item: '붙박이장', ad: '시험로 11', m: '', c: '', by: '박담당' },
      { id: 9051, nm: '서견본', st: '시공', al: '시공일 지남', q: '시공', item: '붙박이장', ad: '시험로 3', m: '2026-12-01', c: '2026-12-26', by: '한영업' },
      { id: 9069, nm: '문가정', st: '시공', q: '시공', item: '주방 싱크대', ad: '시험로 14', m: '2026-12-02', c: '', by: '한프리', h: { why: '고객이 시공을 미룸', team: '한프리', from: '2026-12-22', chk: '2027-01-04', memo: '이사 날짜가 정해지면 연락 주신다고 함', was: '2026-12-28' } },
      { id: 9208, nm: '유견본', st: '도면', q: '도면 작성', item: '붙박이장', ad: '시험로 53', m: '2026-12-18', c: '2027-01-14', by: '김협력 (가상가구)', org: 1, h: { why: '색상 · 자재를 못 정함', team: ORG, from: '2026-12-22', chk: '2026-12-31', memo: '' } },
      { id: 9141, nm: '김가상', st: '주문접수', q: '주문 접수', item: '드레스룸', ad: '시험로 8', m: '', c: '', by: '박담당', h: { why: '현장 공사가 안 끝남', team: 'CS팀', from: '2026-12-18', chk: '2026-12-30', memo: '' } },
      { id: 9073, nm: '윤표본', st: '생산', q: '생산', items: ['붙박이장', '신발장', '화장대'], ad: '시험로 30', m: '2026-12-11', c: '2027-01-06', by: '한영업' },
      { id: 9130, nm: '박견본', st: '실측', q: '실측', items: ['주방 싱크대', '신발장'], ad: '시험로 42', m: '2026-12-30', c: '2027-01-20', by: '한프리' },
      { id: 9044, nm: '배모의', st: 'CS', q: 'CS 확인', item: '신발장', ad: '시험로 6', m: '2026-11-27', c: '2026-12-28', by: '한영업' },
      { id: 8990, nm: '오예시', st: 'AS처리', q: 'AS 처리', item: '붙박이장', ad: '시험로 15', m: '2026-10-20', c: '2026-11-10', by: '한영업', h: { why: '부품을 기다림', team: '생산팀', from: '2026-12-20', chk: '2027-01-02', memo: '' } }
    ];
  }
  var S, F, D, dlg, tt, back;
  var QUICK = [['내일', 1], ['3일 뒤', 3], ['1주 뒤', 7], ['2주 뒤', 14]];
  function $(s, r) { return (r || document).querySelector(s); }
  function all(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function day(i) { var p = i.split('-'); return Date.UTC(+p[0], p[1] - 1, +p[2]) / 864e5; }
  function gap(i) { return day(i) - day(TODAY); }
  function add(n) { return new Date((day(TODAY) + n) * 864e5).toISOString().slice(0, 10); }
  function md(i) { return +i.slice(5, 7) + '/' + +i.slice(8) + '(' + WD[new Date(day(i) * 864e5).getUTCDay()] + ')'; }
  /* 받침에 맞는 조사 */
  function ga(w) { var c = w.charCodeAt(w.length - 1) - 44032; return w + (c >= 0 && c % 28 ? '이' : '가'); }
  function seller(o) { return o.org ? ORG : o.by === FREE ? FREE : '영업팀'; }
  function whys(o) { return PP ? WHYP[o.st].map(function (w) { return [w[0], ORG]; }) : WHY[o.st].map(function (w) { return [w[0], w[1] === '영업팀' ? seller(o) : w[1], w[2]]; }); }
  function teams(o) { return PP ? [ORG, '본사'] : TEAMS.map(function (t) { return t === '영업팀' ? seller(o) : t; }); }
  function mine(o) { return !PP || o.h.team === ORG; }
  /* 일부 제품만 멈춘 주문은 나머지가 계속 가므로 늦음 경보도 살아 있다 */
  function part(o) { return !!(o.h && o.h.items); }
  function over(o) { return !!o.h && gap(o.h.chk) < 0; }
  function late(o) { return over(o) || !!((!o.h || part(o)) && o.al); }
  function alarm(o) { return over(o) ? '확인일 지남' : late(o) ? o.al : ''; }
  function tag(o) { return o.h ? '<span class="foms-hold-tag" data-mock-line="@L@">' + (part(o) ? '일부 보류' : '보류') + '</span>' : ''; }
  function find(id) { return S.filter(function (o) { return o.id === +id; })[0]; }
  function held(st) { return S.filter(function (o) { return o.h && (!st || o.st === st); }).length; }
  function shown() {
    var r = S.filter(function (o) { return (!F.st || o.st === F.st) && (!F.hold || o.h) && (!F.al || late(o)); });
    return F.hold ? r.slice().sort(function (a, b) { return day(a.h.chk) - day(b.h.chk); }) : r;
  }
  function holdText(o, memo) {
    var h = o.h, n = -gap(h.from), g = gap(h.chk);
    return '<div class="hd-why" data-mock-line="@L@">' + esc(h.why) + '<span>' + (n ? n + '일째' : '오늘부터') + '</span></div>' + (h.items ? '<div class="hd-sub hd-only" data-mock-line="@L@">' + h.items.join(', ') + '만 멈춤</div>' : '') + '<div class="hd-sub" data-mock-line="@L@">' +
      (g < 0 ? '<span class="hd-late">' + h.team + ' 확인일이 ' + -g + '일 지났습니다</span>' : g === 0 ? '오늘 ' + ga(h.team) + ' 다시 확인합니다' : ga(h.team) + ' ' + md(h.chk) + '에 다시 확인합니다') + '</div>' + (memo && h.memo ? '<div class="hd-sub">' + esc(h.memo) + '</div>' : '');
  }
  function act(o) {
    if (o.st === '완료' || (o.h && !mine(o))) return '';
    return o.h ? '<button type="button" class="hd-t" data-do="free" data-id="' + o.id + '" aria-label="' + o.nm + ' 주문 보류 풀기" data-mock-line="@L@">보류 풀기</button>'
      : '<button type="button" class="hd-t hd-t--q" data-do="hold" data-id="' + o.id + '" aria-label="' + o.nm + ' 주문 보류" data-mock-line="@L@">보류</button>';
  }

  /* ── PC ── */
  function dateCell(k, v) { return '<td class="fw-semibold" data-col-key="' + k + '"><input aria-label="날짜" class="form-control form-control-sm erp-dashboard-date-input" style="font-size:1rem;max-width:10rem" type="date" value="' + v + '"></td>'; }
  function txt(k, v) { return '<td data-col-key="' + k + '" style="font-size:1.1rem;color:#495057">' + v + '</td>'; }
  function row(o) {
    var a = alarm(o);
    return '<tr class="erp-main-row"><td data-col-key="alert"><div class="d-flex align-items-center gap-1"><input aria-label="주문 선택" class="form-check-input mt-0 flex-shrink-0" type="checkbox">' + (a ? '<span class="badge bg-danger fw-bold" style="font-size:.95rem;padding:.45em .6em" data-mock-line="@L@">' + a + '</span>' : '') + '</div></td>' +
      '<td data-col-key="stage"><span class="badge bg-secondary" style="font-size:1.1rem;padding:.5em .7em">' + o.st + '</span>' + tag(o) + '</td>' +
      '<td data-col-key="quest"><div class="hd-q"><div>' + '<div class="d-flex align-items-center gap-2"><span class="badge bg-warning" style="font-size:1rem;padding:.4em .7em">할 일</span><button class="btn btn-sm btn-outline-info fw-semibold" style="font-size:1.1rem;padding:.5em .8em" type="button" data-next="' + o.id + '"><i class="fas fa-chevron-down"></i> <strong>' + o.q + '</strong></button></div>' + (o.h ? holdText(o) : '') + '</div>' + act(o) + '</div></td>' +
      txt('customer', '<b style="color:#212529">' + o.nm + '</b>') + txt('phone', '010-0000-' + o.id) + txt('address', '가상구 ' + o.ad) + txt('product', o.item) + dateCell('measure_date', o.m) + dateCell('construction_date', o.c) + txt('manager', o.by) + txt('attachment', '-') +
      '<td class="text-center" data-col-key="detail"><a class="badge bg-info text-white" href="#" title="제품 상세정보" style="font-size:1rem;padding:.4em .7em"><i class="fas fa-clipboard-list"></i></a></td><td class="text-end" data-col-key="open"><button class="erp-open-btn-icon" title="열기" type="button"><i class="fas fa-chevron-down"></i></button></td></tr>';
  }
  function drawPc() {
    all('.erp-pro-pipeline__stage').forEach(function (el) {
      var st = el.getAttribute('data-stage'), mine = S.filter(function (o) { return o.st === st; }), l = mine.filter(late).length, h = held(st);
      $('.erp-pro-pipeline__count', el).innerHTML = (st === '완료' ? (WHO === 'free' ? 12 : 107) : mine.length) + (l ? ' <span class="erp-pro-badge erp-pro-badge--danger erp-pro-badge--sm" title="경보">' + l + '</span>' : '') + (h ? '<button type="button" class="hd-n" data-hold-st="' + st + '" title="' + st + ' 단계의 보류 주문만 봅니다" data-mock-line="@L@">보류 ' + h + '</button>' : '');
      el.classList.toggle('is-on', F.st === st);
    });
    $('[name=stage]').value = F.st; $('#f-hold').checked = F.hold; $('#f-has-alert').checked = F.al; $('#hd-ct').textContent = held();
    var r = shown();
    $('#erp-grid tbody').innerHTML = r.map(row).join('') || '<tr><td colspan="13" class="hd-none">조건에 맞는 주문이 없습니다.</td></tr>';
    $('.badge.bg-primary strong').textContent = r.length;
  }
  function setupPc() {
    var box = $('#f-has-alert').closest('.form-check'), n = box.cloneNode(true), i = $('input', n), l = $('label', n);
    i.id = i.name = 'f-hold'; l.setAttribute('for', 'f-hold'); l.innerHTML = '보류만 <span id="hd-ct"></span>';
    box.after(n); $('#f-mine').checked = false;
    if (![].some.call($('[name=stage]').options, function (o) { return o.value === 'CS'; })) $('[name=stage]').add(new Option('CS', 'CS'), 7);
    $('[name=stage]').onchange = function () { F.st = this.value; draw(); };
    i.onchange = function () { F.hold = this.checked; draw(); };
    $('#f-has-alert').onchange = function () { F.al = this.checked; draw(); };
    $('#erp-filters-form').onsubmit = function (e) { e.preventDefault(); };
    $('#erp-filters-form a.btn').addEventListener('click', function () { F = { st: '', hold: false, al: false }; draw(); });
    all('.erp-pro-alert__value').forEach(function (v) { v.textContent = v.previousElementSibling.textContent === '실측 D-4' ? 1 : 0; });
  }

  /* ── 휴대폰 ── */
  function card(o) {
    var a = alarm(o), nm = '<h3 class="hd-nm">' + o.nm + '<span>' + o.item + '</span></h3>';
    return '<article class="hd-card" data-mock-line="@L@"><div class="hd-card__h"><span class="hd-st">' + o.st + '</span>' + tag(o) + (a ? '<span class="hd-al">' + a + '</span>' : '') + '<span class="hd-id">#' + o.id + '</span></div><div class="hd-row">' + nm + act(o) + '</div>' +
      (o.h ? holdText(o) : '<div class="hd-sub">시공 ' + (o.c ? md(o.c) : '미정') + '</div>') + '</article>';
  }
  function drawM() {
    $('.hd-tabs').innerHTML = [['all', '전체 ' + S.length, !F.hold && !F.al], ['hold', '보류 ' + held(), F.hold], ['al', '경보 ' + S.filter(late).length, F.al]].map(function (c) { return '<button type="button" class="hd-tab" data-chip="' + c[0] + '" aria-pressed="' + c[2] + '" data-mock-line="@L@">' + c[1] + '</button>'; }).join('');
    $('.hd-list').innerHTML = shown().map(card).join('') || '<p class="hd-none">조건에 맞는 주문이 없습니다.</p>';
  }
  
  /* ── 협력사 화면: 틀은 실제 템플릿(partner/home.html)을 그대로 그린 것이다 ── */
  var BADGE = { '실측 예정': 'measure', '도면 작업 중': 'drawing', '도면 확인 대기': 'confirm', '생산 중': 'production', '시공 예정': 'construction', '완료': 'completed', 'AS 진행 중': 'cs' };
  function ppRow(o) {
    return '<tr class="pp-grid__row' + (o.turn ? ' pp-grid__row--turn' : '') + '"><td><span class="pp-stage">' + o.st + '</span>' + ' ' + tag(o) + '</td><td class="pp-grid__work"><div class="hd-q"><div>' + (o.h ? holdText(o) : (o.turn ? '<span class="badge bg-warning text-dark">내 차례</span> ' : '') + o.q) + '</div>' + act(o) + '</div></td>' +
      '<td class="text-nowrap"><a href="#" class="fw-semibold">' + o.nm + '</a> <span class="text-muted small">#' + o.id + '</span></td><td class="text-nowrap">010-0000-' + o.id + '</td><td>가상구 ' + o.ad + '</td><td class="text-nowrap">' + o.item + '</td><td class="text-nowrap">' + (o.c || '-') + '</td><td class="text-nowrap">김협력</td></tr>';
  }
  function ppCard(o) {
    var d = o.c ? '<span class="pp-date"><span class="pp-date__md">' + +o.c.slice(5, 7) + '/' + +o.c.slice(8) + '</span><span class="pp-date__dw">' + md(o.c).slice(-2, -1) + '</span></span>' : '<span class="pp-date pp-date--none"><span class="pp-date__md">시공일<br>미정</span></span>';
    return '<div class="pp-row' + (o.turn ? ' pp-row--turn' : '') + '" data-mock-line="@L@">' + d + '<span class="pp-row__main"><span class="pp-row__l1"><span class="pp-row__name">' + o.nm + '</span><span class="pp-row__no">#' + o.id + '</span><span class="foms-stage-badge foms-stage-badge--' + BADGE[o.st] + '">' + o.st + '</span>' + tag(o) + '</span><span class="hd-ppb"><span>' +
      (o.h ? holdText(o) : '<span class="pp-row__l2">' + o.item + ' · 가상구 ' + o.ad + '</span><span class="pp-row__now' + (o.turn ? ' is-turn' : '') + '">' + (o.turn ? '내 차례 · ' : '') + o.q + '</span>') + '</span>' + act(o) + '</span></span></div>';
  }
  function drawPP() {
    var r = shown();
    all('.erp-pro-pipeline__stage').forEach(function (el) {
      var st = $('.erp-pro-pipeline__label', el).textContent.trim(), h = held(st);
      $('.erp-pro-pipeline__count', el).innerHTML = S.filter(function (o) { return o.st === st; }).length + (h ? '<button type="button" class="hd-n" data-hold-st="' + st + '" data-mock-line="@L@">보류 ' + h + '</button>' : '');
      el.setAttribute('data-stage', st); el.classList.toggle('is-on', F.st === st);
    });
    $('#f-hold').checked = F.hold; $('#hd-ct').textContent = held();
    $('.pp-grid tbody').innerHTML = r.map(ppRow).join('') || '<tr><td colspan="8" class="hd-none">조건에 맞는 주문이 없습니다.</td></tr>';
    $('.pp-queue .badge.bg-primary strong').textContent = r.length;
    $('.foms-chip-strip').innerHTML = [['all', '전체 ' + S.length, !F.hold && !F.st], ['hold', '보류 ' + held(), F.hold]].map(function (c) { return '<a href="#" class="chip foms-chip' + (c[2] ? ' is-active' : '') + '" data-chip="' + c[0] + '" data-mock-line="@L@">' + c[1] + '</a>'; }).join('') +
      all('.erp-pro-pipeline__label').map(function (l) { var t = l.textContent.trim(); return '<a href="#" class="chip foms-chip' + (F.st === t && !F.hold ? ' is-active' : '') + '" data-st="' + t + '">' + t + ' ' + S.filter(function (o) { return o.st === t; }).length + '</a>'; }).join('');
    $('.pp-rows').innerHTML = r.map(ppCard).join(''); $('.foms-section-header__count').textContent = r.length;
  }
  function setupPP() {
    var m = $('.pp-filters [name=mine]').closest('label'), n = m.cloneNode(true), i = $('input', n);
    i.id = i.name = 'f-hold'; $('.form-check-label', n).innerHTML = '보류만 <span id="hd-ct"></span>'; m.before(n);
    i.onchange = function () { F.hold = this.checked; draw(); };
    $('.pp-filters form').onsubmit = function (e) { e.preventDefault(); };
    $('.pp-filters a.btn').addEventListener('click', function () { F = { st: '', hold: false, al: false }; draw(); });
    $('.pp-filters [name=stage]').onchange = function () { F.st = this.value; draw(); };
  }
  function setupFree() {
    var nav = $('.erp-pro-nav'), u = $('#userDropdown');
    if (u) u.innerHTML = '<i class="fas fa-user-circle"></i> 한프리 (영업)';
    if (nav) nav.innerHTML = [['대시보드', 'layer-group'], ['실측', 'ruler-combined'], ['도면', 'drafting-compass'], ['생산', 'industry'], ['출고', 'truck'], ['AS', 'tools'], ['시공', 'hammer'], ['완료', 'check-circle'], ['이력', 'history'], ['견적 계산기', 'calculator'], ['내 수수료', 'coins']].map(function (x, i) { return '<a class="erp-pro-nav-item' + (i ? '' : ' active is-active erp-pro-nav-item--active') + '" href="#"><i class="fas fa-' + x[1] + '"></i> <span>' + x[0] + '</span></a>'; }).join('');
  }
  function draw() { PP ? drawPP() : PC ? drawPc() : drawM(); }

  /* ── 창 ── */
  function opts(list, on) { return list.map(function (t) { return '<option value="' + t[0] + '"' + (t[0] === on ? ' selected' : '') + '>' + t[1] + '</option>'; }).join(''); }
  function line(id, lab, ctl) { return '<div class="hd-l" data-mock-line="@L@"><label for="' + id + '">' + lab + '</label>' + ctl + '</div>'; }
  function when() {
    return line('hd-chk', '다시 확인할 날', '<select id="hd-chk">' + opts(QUICK.map(function (q) { return [add(q[1]), q[0] + ' ' + md(add(q[1]))]; }).concat([['pick', '날짜 고르기']]), D.chk) + '</select>') +
      '<div class="hd-l" id="hd-pick" hidden><label for="hd-day">날짜</label><input type="date" id="hd-day" min="' + add(1) + '"></div>';
  }
  function memo(v) { return line('hd-memo', '메모', '<input type="text" id="hd-memo" maxlength="100" value="' + esc(v) + '" placeholder="없어도 됩니다">'); }
  function picks(lab, list, on) {
    return '<fieldset class="hd-l hd-ps" data-mock-line="@L@"><legend>' + lab + '</legend><div>' + list.map(function (n) { return '<label class="hd-p"><input type="checkbox" name="hd-p" value="' + n + '"' + (on.indexOf(n) < 0 ? '' : ' checked') + '>' + n + '</label>'; }).join('') + '</div></fieldset>';
  }
  function picked() { return all('[name=hd-p]:checked', dlg).map(function (x) { return x.value; }); }
  function open(kind, id, byUser) {
    if (kind !== 'more') back = byUser ? [kind, id] : null;
    var o = find(id), h = o.h, title, body, foot;
    D = { kind: kind, id: +id, why: '', chk: add(7) };
    if (kind === 'hold') {
      title = '왜 보류하나요?';
      body = '<fieldset class="hd-rs" aria-label="보류하는 까닭">' + whys(o).map(function (w) { return w[0]; }).concat(['직접 적기']).map(function (w) { return '<label class="hd-r" data-mock-line="@L@"><input type="radio" name="hd-why" value="' + w + '">' + w + '</label>'; }).join('') + '<input class="hd-etc" id="hd-etc" maxlength="60" aria-label="까닭 직접 적기" placeholder="까닭을 적어 주세요" hidden></fieldset>' + (o.items ? picks('멈출 제품', o.items, o.items) : '') +
        line('hd-team', '확인 담당', '<select id="hd-team">' + opts(teams(o).map(function (t) { return [t, t]; }), whys(o)[0][1]) + '</select>') + when() +
        (!PP && o.c && gap(o.c) >= 0 && o.st !== 'AS처리' ? line('hd-c', '시공일 ' + md(o.c), '<select id="hd-c">' + opts([['keep', '그대로 두기'], ['none', '미정으로 바꾸기']], 'keep') + '</select>') : '') + memo('') +
        '<p class="hd-note" id="hd-note" data-mock-line="@L@"></p>';
      foot = '<button type="button" class="hd-go" data-ok disabled data-mock-line="@L@">보류하기</button>';
    } else if (kind === 'more') {
      title = '언제 다시 확인할까요?'; body = (o.items ? picks('멈출 제품', o.items, h.items || o.items) : '') + when() + memo(h.memo);
      foot = '<button type="button" class="hd-go" data-ok data-mock-line="@L@">더 기다리기</button>';
    } else if (kind === 'next') {
      var to = NEXT[o.st], end = to === '완료', can = mine(o);
      title = part(o) ? '보류 중인 제품이 있습니다' : '보류 중인 주문입니다';
      body = '<div style="padding-bottom:14px">' + holdText(o, true) + '</div><p class="hd-note" data-mock-line="@L@">' + (end ? '완료하면 보류도 함께 끝납니다.' : '그래도 ‘' + to + '’ 단계로 넘길까요? 보류한 채 넘기면 다음 단계에서도 보류로 보입니다.') + '</p>';
      foot = (end ? '' : '<button type="button" class="' + (can ? 'hd-t' : 'hd-go') + '" data-pass data-mock-line="@L@">보류한 채 넘기기</button>') + (can ? '<button type="button" class="hd-go" data-ok data-mock-line="@L@">' + (end ? '보류 풀고 완료하기' : '보류 풀고 넘기기') + '</button>' : '');
    } else {
      var many = o.items && (h.items || o.items).length > 1, past = o.c && gap(o.c) < 0, near = !PP && o.c && !past && gap(o.c) <= 7 && o.st !== '시공';
      title = '보류를 풀까요?';
      body = '<div style="padding-bottom:14px">' + holdText(o, true) + '</div>' + (many ? picks('풀 제품', h.items || o.items, h.items || o.items) : '') + (['CS', 'AS처리', 'AS 진행 중'].indexOf(o.st) < 0 ? line('hd-c', (part(o) ? h.items.join(', ') + ' ' : '') + (PP ? '희망 시공일' : '시공일'), '<input type="date" id="hd-c" value="' + o.c + '">') : '') +
        '<p class="hd-note" data-mock-line="@L@">' + (h.was ? '보류하기 전 시공일은 ' + md(h.was) + '이었습니다. ' : past ? '<span class="hd-late">시공일이 이미 지났습니다.</span> ' : near ? '<span class="hd-late">시공일까지 ' + gap(o.c) + '일 남았습니다.</span> ' : '') + (part(o) ? '풀면 ' : '풀면 ' + (PP ? '멈췄던' : o.st) + ' 단계부터 이어서 하고, ') + (PP ? '본사' : TEAM[o.st]) + '에 알립니다.</p>';
      foot = '<button type="button" class="hd-t" data-more data-mock-line="@L@">더 기다리기</button><button type="button" class="hd-go" data-ok data-mock-line="@L@">보류 풀기</button>';
    }
    if (dlg) dlg.remove();
    dlg = document.createElement('div'); dlg.className = 'hd-ov';
    dlg.innerHTML = '<div class="hd-dlg" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="hd-t"><div class="hd-dlg__h"><div><h2 id="hd-t">' + title + '</h2><p>' + o.nm + ' #' + o.id + ' ' + o.item + '</p></div><button type="button" class="hd-x" data-x aria-label="닫기"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M2 2l12 12M14 2L2 14"/></svg></button></div><div class="hd-dlg__b">' + body + '</div><div class="hd-dlg__f">' + foot + '</div></div>';
    document.body.appendChild(dlg); $('.hd-dlg', dlg).focus({ preventScroll: true }); if (kind === 'hold') check();
  }
  function close() {
    if (!dlg) return; dlg.remove(); dlg = null;
    if (back) { var b = $(back[0] === 'next' ? '[data-next="' + back[1] + '"]' : '[data-do="' + back[0] + '"][data-id="' + back[1] + '"]'); if (b) b.focus({ preventScroll: true }); }
  }
  function choose(why) {
    var o = find(D.id), w = whys(o).filter(function (x) { return x[0] === why; })[0], c = $('#hd-c', dlg);
    D.why = why; $('[name=hd-why][value="' + why + '"]', dlg).checked = true;
    if (w) { $('#hd-team', dlg).value = w[1]; if (c) c.value = w[2] ? 'none' : 'keep'; }
    $('#hd-etc', dlg).hidden = !!w; if (!w) $('#hd-etc', dlg).focus();
    check();
  }
  function check() {
    var s = $('#hd-chk', dlg), p = $('#hd-pick', dlg), ok = true, o = find(D.id), n = picked().length, some = o.items && n < o.items.length;
    if (o.items && $('.hd-ps', dlg)) ok = n > 0;
    if (s) { p.hidden = s.value !== 'pick'; D.chk = p.hidden ? s.value : $('#hd-day', dlg).value; ok = ok && !!D.chk && gap(D.chk) > 0; }
    if (D.kind === 'hold') ok = ok && !!D.why && (D.why !== '직접 적기' || !!$('#hd-etc', dlg).value.trim());
    /* 제품 칸을 비우면 주문 시공일을 물려받으므로, 일부만 멈출 때는 시공일을 건드리지 않는다 */
    var c = $('#hd-c', dlg), row = c && c.closest('.hd-l'), all1 = o.h && o.h.items ? o.h.items.length : (o.items || []).length;
    if (D.kind === 'hold' && row) { row.hidden = !!some; if (some) c.value = 'keep'; }
    if (D.kind === 'free' && row && n) $('label', row).textContent = (part(o) || n < all1 ? picked().join(', ') + ' ' : '') + (PP ? '희망 시공일' : '시공일');
    if (D.kind === 'hold') $('#hd-note', dlg).textContent = some && !n ? '멈출 제품을 하나 이상 골라 주세요.' : (some ? '나머지 제품은 그대로 진행하고, 늦음 경보도 그대로 뜹니다.' : PP ? '늦음 경보를 멈추고 본사에 바로 알립니다.' : '늦음 경보가 멈춥니다. 다음 단계로 넘기려고 하면 보류 중이라고 알려 줍니다.') + (o.st === '생산' || o.st === '생산 중' ? ' 공장에도 바로 알립니다.' : '');
    $('[data-ok]', dlg).disabled = !ok;
  }
  function done(keep) {
    var o = find(D.id), p = picked(), left, to = NEXT[o.st], m = $('#hd-memo', dlg), c = $('#hd-c', dlg), msg;
    if (D.kind === 'hold') {
      o.h = { why: D.why === '직접 적기' ? $('#hd-etc', dlg).value.trim() : D.why, team: $('#hd-team', dlg).value, from: TODAY, chk: D.chk, memo: m.value.trim() };
      if (o.items && p.length < o.items.length) o.h.items = p;
      if (c && c.value === 'none') { o.h.was = o.c; o.c = ''; }
      msg = (part(o) ? p.join(', ') + '만 보류했습니다. ' : '보류했습니다. ') + md(D.chk) + '에 다시 알려 드립니다.';
    } else if (D.kind === 'more') { o.h.chk = D.chk; o.h.memo = m.value.trim(); if (o.items) { if (p.length < o.items.length) o.h.items = p; else delete o.h.items; } msg = md(D.chk) + '까지 더 기다립니다.'; }
    else if (D.kind === 'next') { if (!keep) delete o.h; delete o.al; delete o.turn; o.st = to; o.q = PP ? (to === '생산 중' ? '공장에서 만들고 있습니다' : '저희 도면팀이 도면을 그리고 있습니다') : to === '생산' || to === '시공' ? to : { '실측': '실측', '도면': '도면 작성', '고객컨펌': '고객 컨펌', 'CS': 'CS 확인', '완료': '완료' }[to]; msg = keep ? '보류한 채 ‘' + to + '’ 단계로 넘겼습니다.' : '보류를 풀고 ‘' + to + '’ 단계로 넘겼습니다.'; }
    else if (p.length && (left = (o.h.items || o.items).filter(function (n) { return p.indexOf(n) < 0; })).length) { o.h.items = left; msg = p.join(', ') + ' 보류를 풀었습니다. ' + left.join(', ') + '만 계속 멈춥니다.'; }
    else { if (c && !part(o)) o.c = c.value; msg = '보류를 풀었습니다.' + (part(o) ? (c && c.value && c.value !== o.c ? ' ' + o.h.items.join(', ') + (PP ? ' 희망 시공일은 ' : ' 시공일은 ') + md(c.value) + '입니다.' : '') : ' ' + (PP ? '멈췄던' : o.st) + ' 단계부터 이어서 합니다.'); delete o.h; delete o.al; }
    back = null; close(); draw(); toast(msg);
  }
  function toast(m) { var t = $('.hd-toast'); t.textContent = m; t.hidden = false; clearTimeout(tt); tt = setTimeout(function () { t.hidden = true; }, 3600); }

  document.addEventListener('click', function (e) {
    var b;
    if (e.target.closest('a')) e.preventDefault();
    if ((b = e.target.closest('[data-do]'))) return open(b.getAttribute('data-do'), b.getAttribute('data-id'), true);
    if ((b = e.target.closest('[data-next]'))) { if (find(b.getAttribute('data-next')).h) return open('next', b.getAttribute('data-next'), true); return toast('보류하지 않은 주문은 지금처럼 할 일이 펼쳐집니다.'); }
    if ((b = e.target.closest('[data-hold-st]'))) { F = { st: b.getAttribute('data-hold-st'), hold: true, al: false }; return draw(); }
    if ((b = e.target.closest('.erp-pro-pipeline__stage'))) { var s = b.getAttribute('data-stage'); F.st = F.st === s ? '' : s; F.hold = false; return draw(); }
    if ((b = e.target.closest('[data-st]'))) { F = { st: b.getAttribute('data-st'), hold: false, al: false }; return draw(); }
    if ((b = e.target.closest('[data-chip]'))) { var k = b.getAttribute('data-chip'); F.st = ''; F.hold = k === 'hold'; F.al = k === 'al'; draw(); return window.scrollTo(0, 0); }
    if (!dlg) return;
    if (e.target === dlg || e.target.closest('[data-x]')) return close();
    if (e.target.closest('[data-more]')) return open('more', D.id);
    if (e.target.closest('[data-pass]')) return done(true);
    if (e.target.closest('[data-ok]')) done();
  });
  document.addEventListener('input', function (e) { if (!dlg) return; if (e.target.name === 'hd-why') choose(e.target.value); else if (D.kind === 'hold' || D.kind === 'more' || $('.hd-ps', dlg)) check(); });
  document.addEventListener('keydown', function (e) {
    if (!dlg) return;
    if (e.key === 'Escape') return close();
    if (e.key !== 'Tab') return;
    var f = all('button:not(:disabled),input,select', dlg).filter(function (x) { return x.offsetParent; }), i = f.indexOf(document.activeElement);
    if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); }
  });
  function scene(v) {
    back = null; close(); S = fresh(); F = { st: '', hold: v === 'held', al: false }; $('.hd-toast').hidden = true; draw(); window.scrollTo(0, 0);
    if (v === 'part') { open('hold', PP ? 9203 : WHO === 'free' ? 9130 : 9073); all('[name=hd-p]', dlg).forEach(function (x) { x.checked = x.value === '신발장'; }); choose(PP ? '제품을 바꿔야 함' : WHO === 'free' ? '다시 실측해야 함' : '자재가 안 들어옴'); }
    if (v === 'next') open('next', PP ? 9214 : 9087);
    if (v === 'hold') { open('hold', PP ? 9211 : 9110); choose(PP ? '고객이 시공을 미룸' : '고객 답을 기다림'); }
    if (v === 'free') open('free', PP ? 9208 : 9087);
  }
  window.addEventListener('message', function (e) { if (e.data && e.data.hd) scene(e.data.hd); });

  document.body.classList.add(PC ? 'is-pc' : 'is-m');
  var t = document.createElement('div'); t.className = 'hd-toast'; t.setAttribute('role', 'status'); t.hidden = true; document.body.appendChild(t);
  if (PP) { document.body.classList.add('is-pp'); setupPP(); } else if (PC) setupPc(); else $('.foms-tower').outerHTML = '<section class="foms-shell-body" aria-label="주문 목록"><nav class="hd-tabs" aria-label="주문 거르기"></nav><div class="hd-list"></div></section>';
  if (WHO === 'free') setupFree();
  scene('list');
})();
