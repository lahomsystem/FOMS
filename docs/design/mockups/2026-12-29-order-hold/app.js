/* 주문 보류 시안 — PC 와 휴대폰이 한 벌을 같이 쓴다. 이름 · 주소 · 숫자는 모두 가상이다. */
(function () {
  'use strict';
  var PC = window.__K === 'pc', TODAY = '2026-12-29', WD = '일월화수목금토';
  var STAGES = ['주문접수', '실측', '도면', '고객컨펌', '생산', '시공', 'CS', '완료', 'AS처리'];
  var TEAM = { '주문접수': 'CS팀', '실측': '영업팀', '도면': '도면팀', '고객컨펌': '영업팀', '생산': '생산팀', '시공': '시공팀', 'CS': 'CS팀', 'AS처리': 'CS팀' };
  var TEAMS = ['CS팀', '영업팀', '도면팀', '생산팀', '시공팀'];
  /* 단계마다 고르는 까닭 [글, 확인할 팀, 시공일도 미정으로 바꾸는 까닭인지] */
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
  var STOP = {
    '주문접수': '실측으로 넘어가지 않습니다.', '실측': '도면으로 넘어가지 않습니다.', '도면': '고객컨펌으로 넘어가지 않습니다.',
    '고객컨펌': '생산으로 넘어가지 않습니다.', '생산': '제작 시작과 제작 완료를 누를 수 없습니다.',
    '시공': '시공 기사 배정과 시공 완료를 할 수 없습니다.', 'CS': '완료로 넘어가지 않습니다.', 'AS처리': 'AS 기사 배정과 AS 완료를 할 수 없습니다.'
  };
  function fresh() {
    return [
      { id: 9098, nm: '강모의', st: '고객컨펌', q: '고객 컨펌', item: '드레스룸', ad: '시험로 22', m: '2026-12-08', c: '2027-01-12', by: '한영업', h: { why: '고객 답을 기다림', team: '영업팀', from: '2026-12-16', chk: '2026-12-27', memo: '' } },
      { id: 9102, nm: '최보기', st: '도면', q: '도면 작성', item: '주방 싱크대', ad: '시험로 9', m: '2026-12-21', c: '2027-01-14', by: '한영업', h: { why: '색상 · 자재를 못 정함', team: '영업팀', from: '2026-12-24', chk: '2026-12-29', memo: '상판 색 두 가지 중에서 고르는 중' } },
      { id: 9110, nm: '정시험', st: '고객컨펌', al: '컨펌 6일째', q: '고객 컨펌', item: '붙박이장', ad: '시험로 1', m: '2026-12-15', c: '2027-01-08', by: '한영업' },
      { id: 9087, nm: '조연습', st: '생산', q: '생산', item: '신발장', ad: '시험로 7', m: '2026-12-10', c: '2027-01-05', by: '박담당', h: { why: '자재가 안 들어옴', team: '생산팀', from: '2026-12-26', chk: '2026-12-31', memo: '' } },
      { id: 9138, nm: '이예시', st: '실측', al: '실측일 미정', q: '실측', item: '붙박이장', ad: '시험로 11', m: '', c: '', by: '박담당' },
      { id: 9051, nm: '서견본', st: '시공', al: '시공일 지남', q: '시공', item: '붙박이장', ad: '시험로 3', m: '2026-12-01', c: '2026-12-26', by: '한영업' },
      { id: 9069, nm: '문가정', st: '시공', q: '시공', item: '주방 싱크대', ad: '시험로 14', m: '2026-12-02', c: '', by: '한영업', h: { why: '고객이 시공을 미룸', team: '영업팀', from: '2026-12-22', chk: '2027-01-04', memo: '이사 날짜가 정해지면 연락 주신다고 함', was: '2026-12-28' } },
      { id: 9141, nm: '김가상', st: '주문접수', q: '주문 접수', item: '드레스룸', ad: '시험로 8', m: '', c: '', by: '박담당', h: { why: '현장 공사가 안 끝남', team: 'CS팀', from: '2026-12-18', chk: '2026-12-30', memo: '' } },
      { id: 9073, nm: '윤표본', st: '생산', q: '생산', item: '붙박이장', ad: '시험로 30', m: '2026-12-11', c: '2027-01-06', by: '한영업' },
      { id: 9130, nm: '박견본', st: '실측', q: '실측', item: '주방 싱크대', ad: '시험로 42', m: '2026-12-30', c: '2027-01-20', by: '박담당' },
      { id: 9044, nm: '배모의', st: 'CS', q: 'CS 확인', item: '신발장', ad: '시험로 6', m: '2026-11-27', c: '2026-12-28', by: '한영업' },
      { id: 8990, nm: '오예시', st: 'AS처리', q: 'AS 처리', item: '붙박이장', ad: '시험로 15', m: '2026-10-20', c: '2026-11-10', by: '한영업', h: { why: '부품을 기다림', team: '생산팀', from: '2026-12-20', chk: '2027-01-02', memo: '' } }
    ];
  }
  var S, F, dlg, tt, back;
  function $(s, r) { return (r || document).querySelector(s); }
  function all(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function day(i) { var p = i.split('-'); return Date.UTC(+p[0], p[1] - 1, +p[2]) / 864e5; }
  function gap(i) { return day(i) - day(TODAY); }
  function add(n) { return new Date((day(TODAY) + n) * 864e5).toISOString().slice(0, 10); }
  function md(i) { return +i.slice(5, 7) + '/' + +i.slice(8) + '(' + WD[new Date(day(i) * 864e5).getUTCDay()] + ')'; }
  function late(o) { return o.h ? gap(o.h.chk) < 0 : !!o.al; }
  function alarm(o) { return o.h ? (late(o) ? '확인일 지남' : '') : o.al || ''; }
  function find(id) { return S.filter(function (o) { return o.id === +id; })[0]; }
  function chkText(h) {
    var g = gap(h.chk);
    if (g < 0) return '<span class="hd-late">다시 확인할 날이 ' + -g + '일 지났습니다</span>';
    return g === 0 ? '<b>오늘 다시 확인합니다</b>' : '다시 확인 <b>' + md(h.chk) + '</b>';
  }
  function holdText(o) {
    var h = o.h, n = -gap(h.from);
    return '<div class="hd-why" data-mock-line="@L@">' + esc(h.why) + '</div><div class="hd-sub" data-mock-line="@L@">' + h.team + ' · ' + (n ? n + '일째' : '오늘부터') + ' · ' + chkText(h) + '</div>' + (h.memo ? '<div class="hd-sub">' + esc(h.memo) + '</div>' : '');
  }
  function acts(o) {
    return '<div class="hd-acts">' + (o.h
      ? '<button type="button" class="hd-b hd-b--go" data-do="free" data-id="' + o.id + '" data-mock-line="@L@">보류 풀기</button><button type="button" class="hd-b" data-do="more" data-id="' + o.id + '" data-mock-line="@L@">더 기다리기</button>'
      : '<button type="button" class="hd-b hd-b--hold" data-do="hold" data-id="' + o.id + '" data-mock-line="@L@">보류</button>') + '</div>';
  }
  function shown() {
    var r = S.filter(function (o) { return (!F.st || o.st === F.st) && (!F.hold || o.h) && (!F.al || late(o)); });
    return F.hold ? r.slice().sort(function (a, b) { return day(a.h.chk) - day(b.h.chk); }) : r;
  }
  function held(st) { return S.filter(function (o) { return o.h && (!st || o.st === st); }).length; }

  /* ── PC ── */
  function dateCell(k, v) { return '<td class="fw-semibold" data-col-key="' + k + '"><input aria-label="날짜" class="form-control form-control-sm erp-dashboard-date-input" style="font-size:1rem;max-width:10rem" type="date" value="' + v + '"></td>'; }
  function txt(k, v, c) { return '<td class="' + (c || '') + '" data-col-key="' + k + '" style="font-size:1.1rem;color:#495057">' + v + '</td>'; }
  function row(o) {
    var a = alarm(o);
    return '<tr class="erp-main-row"><td data-col-key="alert"><div class="d-flex align-items-center gap-1"><input aria-label="주문 선택" class="form-check-input mt-0 flex-shrink-0" type="checkbox">' + (a ? '<span class="badge bg-danger fw-bold" style="font-size:.95rem;padding:.45em .6em" data-mock-line="@L@">' + a + '</span>' : '') + '</div></td>' +
      '<td data-col-key="stage"><span class="badge bg-secondary" style="font-size:1.1rem;padding:.5em .7em">' + o.st + '</span>' + (o.h ? '<span class="foms-hold-tag" data-mock-line="@L@">보류</span>' : '') + '</td>' +
      '<td class="erp-wrap" data-col-key="quest">' + (o.h ? holdText(o) + acts(o) : '<div class="d-flex align-items-center gap-2 flex-wrap"><span class="badge bg-warning" style="font-size:1rem;padding:.4em .7em">할 일</span><button class="btn btn-sm btn-outline-info fw-semibold" style="font-size:1.1rem;padding:.5em .8em" type="button"><i class="fas fa-chevron-down"></i> <strong>' + o.q + '</strong></button>' + acts(o).replace('hd-acts', 'hd-acts m-0') + '</div>') + '</td>' +
      txt('customer', '<b style="color:#212529">' + o.nm + '</b>') + txt('phone', '010-0000-' + o.id) + txt('address', '서울시 가상구 ' + o.ad) + txt('product', o.item) + dateCell('measure_date', o.m) + dateCell('construction_date', o.c) + txt('manager', o.by) + txt('attachment', '-') +
      '<td class="text-center" data-col-key="detail"><a class="badge bg-info text-white" href="#" title="제품 상세정보" style="font-size:1rem;padding:.4em .7em"><i class="fas fa-clipboard-list"></i></a></td><td class="text-end" data-col-key="open"><button class="erp-open-btn-icon" title="열기" type="button"><i class="fas fa-chevron-down"></i></button></td></tr>';
  }
  function drawPc() {
    all('.erp-pro-pipeline__stage').forEach(function (el) {
      var st = el.getAttribute('data-stage'), mine = S.filter(function (o) { return o.st === st; }), l = mine.filter(late).length, h = held(st);
      $('.erp-pro-pipeline__count', el).innerHTML = (st === '완료' ? 107 : mine.length) + (l ? ' <span class="erp-pro-badge erp-pro-badge--danger erp-pro-badge--sm" title="경보">' + l + '</span>' : '') + (h ? '<button type="button" class="hd-n" data-hold-st="' + st + '" title="' + st + ' 단계의 보류 주문만 봅니다" data-mock-line="@L@">보류 ' + h + '</button>' : '');
      el.classList.toggle('is-on', F.st === st);
    });
    $('[name=stage]').value = F.st; $('#f-hold').checked = F.hold; $('#f-has-alert').checked = F.al; $('#hd-ct').textContent = held();
    var r = shown();
    $('#erp-grid tbody').innerHTML = r.map(row).join('') || '<tr><td colspan="13" class="hd-none">조건에 맞는 주문이 없습니다.</td></tr>';
    $('.badge.bg-primary strong').textContent = r.length;
  }
  function setupPc() {
    var box = $('#f-has-alert').closest('.form-check'), n = box.cloneNode(true), i = $('input', n), l = $('label', n);
    i.id = i.name = 'f-hold'; l.setAttribute('for', 'f-hold'); l.innerHTML = '보류만 <span class="foms-hold-tag" id="hd-ct" style="margin-left:2px"></span>';
    box.after(n);
    $('#f-mine').checked = false;
    if (![].some.call($('[name=stage]').options, function (o) { return o.value === 'CS'; })) $('[name=stage]').add(new Option('CS', 'CS'), 7);
    $('[name=stage]').onchange = function () { F.st = this.value; draw(); };
    i.onchange = function () { F.hold = this.checked; draw(); };
    $('#f-has-alert').onchange = function () { F.al = this.checked; draw(); };
    $('#erp-filters-form').onsubmit = function (e) { e.preventDefault(); };
    var rs = $('#erp-filters-form a.btn'); rs.addEventListener('click', function () { F = { st: '', hold: false, al: false }; draw(); });
    all('.erp-pro-alert__value').forEach(function (v) { v.textContent = { '긴급 발주': 0, '실측 D-4': 1, '시공 D-3': 0, '생산 D-2': 0 }[v.previousElementSibling.textContent]; });
  }

  /* ── 휴대폰 ── */
  function card(o) {
    var a = alarm(o);
    return '<article class="hd-card" data-mock-line="@L@"><div class="hd-card__h"><span class="hd-st">' + o.st + '</span>' + (o.h ? '<span class="foms-hold-tag">보류</span>' : '') + (a ? '<span class="hd-al">' + a + '</span>' : '') + '<span class="hd-id">#' + o.id + '</span></div>' +
      '<h3 class="hd-nm">' + o.nm + '<span>' + o.item + '</span></h3><p class="hd-mt">서울시 가상구 ' + o.ad + ' · 시공 ' + (o.c ? md(o.c) : '미정') + '</p>' + (o.h ? '<div class="hd-note">' + holdText(o) + '</div>' : '') + acts(o) + '</article>';
  }
  function drawM() {
    var L = S.filter(late).length, r = shown();
    $('.hd-chips').innerHTML = [['all', '전체 ' + S.length, !F.hold && !F.al], ['hold', '보류 ' + held(), F.hold], ['al', '경보 ' + L, F.al]].map(function (c) { return '<button type="button" class="hd-chip" data-chip="' + c[0] + '" aria-pressed="' + c[2] + '" data-mock-line="@L@">' + c[1] + '</button>'; }).join('');
    $('.hd-list').innerHTML = r.map(card).join('') || '<p class="hd-none">조건에 맞는 주문이 없습니다.</p>';
  }
  function draw() { PC ? drawPc() : drawM(); }

  /* ── 창 ── */
  function pick(name, list, on) { return list.map(function (t) { return '<button type="button" class="hd-c" data-pick="' + name + '" data-v="' + esc(t[0]) + '" aria-pressed="' + (t[0] === on) + '">' + t[1] + '</button>'; }).join(''); }
  function whenField(lab) {
    var q = [['내일', 1], ['3일 뒤', 3], ['1주 뒤', 7], ['2주 뒤', 14]];
    return '<fieldset class="hd-f"><legend data-mock-line="@L@">' + lab + '</legend><div class="hd-ch">' + pick('chk', q.map(function (x) { return [add(x[1]), x[0]]; }), D.chk) + '<input class="hd-i hd-i--d" type="date" aria-label="날짜 직접 고르기" id="hd-chk" min="' + add(1) + '" value="' + D.chk + '"></div><p class="hd-h" id="hd-chk-h"></p></fieldset>';
  }
  var D;
  function open(kind, id, trigger) {
    back = trigger ? [kind, id] : null;
    var o = find(id), h = o.h;
    D = { kind: kind, id: +id, why: '', team: '', chk: add(7), memo: h ? h.memo : '', c: 'keep' };
    var title, body, go;
    if (kind === 'hold') {
      title = '주문 보류'; go = '보류하기';
      body = '<fieldset class="hd-f"><legend data-mock-line="@L@">왜 멈추나요?</legend><div class="hd-ch">' + pick('why', WHY[o.st].map(function (w) { return [w[0], w[0]]; }).concat([['etc', '직접 적기']]), '') + '</div><input class="hd-i" id="hd-etc" style="margin-top:8px" maxlength="60" aria-label="까닭 직접 적기" placeholder="까닭을 적어 주세요" hidden></fieldset>' +
        '<fieldset class="hd-f"><legend data-mock-line="@L@">어느 팀이 확인하나요?</legend><div class="hd-ch">' + pick('team', TEAMS.map(function (t) { return [t, t]; }), '') + '</div></fieldset>' + whenField('언제 다시 확인할까요?') +
        (o.c && gap(o.c) >= 0 && o.st !== 'AS처리' ? '<fieldset class="hd-f"><legend data-mock-line="@L@">잡아 둔 시공일 ' + md(o.c) + '은 어떻게 할까요?</legend><div class="hd-ch">' + pick('c', [['keep', '그대로 두기'], ['none', '미정으로 바꾸기']], 'keep') + '</div></fieldset>' : '') +
        '<div><label class="hd-l" for="hd-memo" style="display:block">메모 (선택)</label><input class="hd-i" id="hd-memo" maxlength="100" placeholder="예: 이사 날짜가 정해지면 연락 주신다고 함"></div>' +
        '<ul class="hd-fx" data-mock-line="@L@"><li>단계는 ' + o.st + ' 그대로이고, ' + STOP[o.st] + '</li><li>보류하는 동안에는 늦음 경보가 울리지 않습니다.</li></ul>';
    } else if (kind === 'more') {
      title = '더 기다리기'; go = '날짜 바꾸기'; 
      body = '<div>' + holdText(o) + '</div>' + whenField('언제 다시 확인할까요?') + '<div><label class="hd-l" for="hd-memo" style="display:block">메모 (선택)</label><input class="hd-i" id="hd-memo" maxlength="100" value="' + esc(h.memo) + '" placeholder="예: 다음 주에 다시 전화하기로 함"></div>';
    } else {
      title = '보류 풀기'; go = '보류 풀기';
      var past = o.c && gap(o.c) < 0, near = o.c && !past && ['시공', 'CS', 'AS처리'].indexOf(o.st) < 0 && gap(o.c) <= 7, ask = ['CS', 'AS처리'].indexOf(o.st) < 0;
      body = '<div>' + holdText(o) + '</div>' + (ask ? '<div><label class="hd-l" for="hd-c" style="display:block" data-mock-line="@L@">시공일</label><input class="hd-i hd-i--d" type="date" id="hd-c" value="' + o.c + '"><p class="hd-h">' +
        (h.was ? '보류하기 전 시공일은 ' + md(h.was) + '이었습니다. 아직 못 정했으면 비워 두어도 됩니다.' : past ? '<span class="hd-late">시공일이 이미 지났습니다. 새 날짜를 넣어 주세요.</span>' : near ? '<span class="hd-late">시공일까지 ' + gap(o.c) + '일 남았습니다. 맞출 수 있는지 확인해 주세요.</span>' : o.c ? '이 날짜가 맞는지 고객에게 확인해 주세요.' : '아직 못 정했으면 비워 두어도 됩니다.') + '</p></div>' : '') +
        '<ul class="hd-fx"><li>멈췄던 ' + o.st + ' 단계부터 이어서 합니다.</li><li>' + TEAM[o.st] + '에 보류가 풀렸다고 알립니다.</li></ul>';
    }
    close();
    dlg = document.createElement('div'); dlg.className = 'hd-ov';
    dlg.innerHTML = '<div class="hd-dlg" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="hd-t"><div class="hd-dlg__h"><div><h2 id="hd-t">' + title + '</h2><p>' + o.nm + ' #' + o.id + ' · ' + o.item + ' · ' + o.st + '</p></div><button type="button" class="hd-x" data-x aria-label="닫기"><i class="fas fa-times"></i></button></div><div class="hd-dlg__b">' + body + '</div><div class="hd-dlg__f"><button type="button" class="hd-b" data-x>닫기</button><button type="button" class="hd-b hd-b--go" data-ok data-mock-line="@L@">' + go + '</button></div></div>';
    document.body.appendChild(dlg); sync(); $('.hd-dlg', dlg).focus({ preventScroll: true });
  }
  function close() {
    if (!dlg) return; dlg.remove(); dlg = null;
    if (back) { var b = $('[data-do="' + back[0] + '"][data-id="' + back[1] + '"]'); if (b) b.focus({ preventScroll: true }); }
  }
  function sync() {
    all('[data-pick]', dlg).forEach(function (b) { b.setAttribute('aria-pressed', D[b.getAttribute('data-pick')] === b.getAttribute('data-v')); });
    var c = $('#hd-chk', dlg); if (c) { c.value = D.chk; $('#hd-chk-h', dlg).textContent = D.chk ? md(D.chk) + ' 아침에 ' + (D.kind === 'more' ? find(D.id).h.team : D.team || '고른 팀') + '의 할 일에 올라옵니다.' : '날짜를 골라 주세요.'; }
    var e = $('#hd-etc', dlg); if (e) e.hidden = D.why !== 'etc';
    $('[data-ok]', dlg).disabled = D.kind !== 'free' && (!D.chk || gap(D.chk) < 1 || (D.kind === 'hold' && (!D.team || !D.why || (D.why === 'etc' && !e.value.trim()))));
  }
  function ok() {
    var o = find(D.id), m = $('#hd-memo', dlg), msg;
    if (D.kind === 'hold') {
      o.h = { why: D.why === 'etc' ? $('#hd-etc', dlg).value.trim() : D.why, team: D.team, from: TODAY, chk: D.chk, memo: m.value.trim() };
      if (D.c === 'none') { o.h.was = o.c; o.c = ''; }
      msg = o.nm + ' 님 주문을 보류했습니다. ' + md(D.chk) + '에 다시 알려 드립니다.';
    } else if (D.kind === 'more') {
      o.h.chk = D.chk; o.h.memo = m.value.trim(); msg = '다시 확인할 날을 ' + md(D.chk) + '로' + ' 바꿨습니다.';
    } else {
      var c = $('#hd-c', dlg); if (c) o.c = c.value;
      delete o.h; delete o.al; msg = '보류를 풀었습니다. ' + o.st + ' 단계부터 이어서 합니다.';
    }
    back = null; close(); draw(); toast(msg);
  }
  function toast(m) { var t = $('.hd-toast'); t.textContent = m; t.hidden = false; clearTimeout(tt); tt = setTimeout(function () { t.hidden = true; }, 3600); }

  document.addEventListener('click', function (e) {
    var a = e.target.closest('a'), b;
    if (a) e.preventDefault();
    if ((b = e.target.closest('[data-do]'))) return open(b.getAttribute('data-do'), b.getAttribute('data-id'), b);
    if ((b = e.target.closest('[data-hold-st]'))) { F = { st: b.getAttribute('data-hold-st'), hold: true, al: false }; return draw(); }
    if ((b = e.target.closest('.erp-pro-pipeline__stage'))) { var s = b.getAttribute('data-stage'); F.st = F.st === s ? '' : s; F.hold = false; return draw(); }
    if ((b = e.target.closest('[data-chip]'))) { var k = b.getAttribute('data-chip'); F.hold = k === 'hold'; F.al = k === 'al'; draw(); return window.scrollTo(0, 0); }
    if (!dlg) return;
    if (e.target === dlg || e.target.closest('[data-x]')) return close();
    if ((b = e.target.closest('[data-pick]'))) {
      var n = b.getAttribute('data-pick'), o = find(D.id); D[n] = b.getAttribute('data-v');
      if (n === 'why') { var w = WHY[o.st].filter(function (x) { return x[0] === D.why; })[0]; if (w) { D.team = w[1]; D.c = w[2] && $('[data-pick=c]', dlg) ? 'none' : 'keep'; } }
      sync(); if (D.why === 'etc' && n === 'why') $('#hd-etc', dlg).focus();
      return;
    }
    if (e.target.closest('[data-ok]')) ok();
  });
  document.addEventListener('input', function (e) { if (!dlg) return; if (e.target.id === 'hd-chk') D.chk = e.target.value; if (e.target.id === 'hd-chk' || e.target.id === 'hd-etc') sync(); });
  document.addEventListener('keydown', function (e) {
    if (!dlg) return;
    if (e.key === 'Escape') return close();
    if (e.key !== 'Tab') return;
    var f = all('button:not(:disabled),input:not([hidden])', dlg), i = f.indexOf(document.activeElement);
    if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus(); }
  });
  function scene(v) {
    back = null; close(); S = fresh(); F = { st: '', hold: v === 'held', al: false }; $('.hd-toast').hidden = true; draw(); window.scrollTo(0, 0);
    if (v === 'hold') { open('hold', 9110); D.why = '고객 답을 기다림'; D.team = '영업팀'; sync(); }
    if (v === 'free') open('free', 9087);
  }
  window.addEventListener('message', function (e) { if (e.data && e.data.hd) scene(e.data.hd); });

  document.body.classList.add(PC ? 'is-pc' : 'is-m');
  var t = document.createElement('div'); t.className = 'hd-toast'; t.setAttribute('role', 'status'); t.hidden = true; document.body.appendChild(t);
  if (PC) setupPc(); else $('.foms-tower').outerHTML = '<section class="foms-shell-body" aria-label="주문 목록"><nav class="hd-chips" aria-label="주문 거르기"></nav><div class="hd-list"></div></section>';
  scene('list');
  parent.postMessage({ hdReady: window.__K }, '*');
})();
