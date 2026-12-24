/**
 * 도면 작업실 PC 첫 화면 새 판(B4) — 상태 · 거르기 · 날짜 칸 셈.
 * 시안 drawing-workbench-mockup.html L305-318(단계 · 다음 할 일) · L361-416(도우미) · L660-733(viewB4).
 * 사장님 결정(2026-12-15): 확정 대기도 마감이 지나면 '마감 지남' 칸, 시공일로 볼 때 토 · 일 · 쉬는 날은 주마다 '주말' 칸,
 * 영업에게 '내 일' = 주문 담당이 나(서버 mine), 위 줄 확정 대기는 처음에 꺼 둔다.
 * 사장님 결정(2026-12-16 "준비됨 칸 빼고 '생산 넘어감' 칸"): 생산 넘김 준비됨(READY)은 칸 없이 최종 도면 기다림 칸 맨 위에
 * '넘길 준비 됨' 표시로 서고(colOf), 마지막 칸은 생산 넘어감(PRODUCTION — 도면팀 일이 끝난 주문, 시공일 지남 칸 · 내 일 셈 밖).
 * 그리기는 workbench-board-render.js, 누르기는 workbench-board-actions.js.
 */
(function () {
  'use strict';
  if (window.FomsB4Data) return;

  // 칸 순서. READY 는 칸이 없다 — FINAL_WAIT 칸에 선다(colOf).
  var ORDER = ['WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED', 'FINAL_WAIT', 'PRODUCTION'];
  var ST = {
    WAITING: { k: 'wait', label: '대기중', who: '도면팀 차례 · 담당 정하기', team: true, btn: '담당 지정', cls: 'wait' },
    IN_PROGRESS: { k: 'prog', label: '작업중', who: '도면팀 차례 · 그리기', team: true, btn: '도면 전달', cls: '' },
    RETURNED: { k: 'ret', label: '수정 요청됨', who: '도면팀 차례 · 고쳐서 다시 전달', team: true, btn: '수정 요청 보기', cls: 'ret' },
    TRANSFERRED: { k: 'tra', label: '확정 대기', who: '영업 차례 · 고객 확인 중', team: false, btn: '', cls: '' },
    FINAL_WAIT: { k: 'fin', label: '최종 도면 기다림', who: '도면팀 차례 · 최종 도면 올리기', team: true, btn: '최종 도면 올리기', cls: 'fin' },
    READY: { k: 'rdy', label: '생산 넘김 준비됨', who: '도면팀 차례 · 생산으로 넘기기', team: true, btn: '생산으로 넘기기', cls: 'rdy' },
    PRODUCTION: { k: 'pro', label: '생산 넘어감', who: '생산 차례 · 도면팀 일 끝', team: false, btn: '', cls: '' }
  };
  var NEXT = {
    WAITING: '도면 담당자를 정해 주세요', IN_PROGRESS: '다 그리면 영업에게 보내 주세요', RETURNED: '고친 도면을 다시 보내 주세요',
    TRANSFERRED: '영업이 고객에게 확인받는 중이에요', FINAL_WAIT: '고객 확인이 끝났어요. 최종 도면을 올려 주세요',
    READY: '최종 도면을 다 올렸어요. 생산으로 넘겨 주세요', PRODUCTION: '생산 차례예요. 도면팀 일은 끝났어요'
  };
  // 단추를 누르면 상세 화면(작업실)으로 간다 — 첫 화면에서 바로 단계를 바꾸지 않는다.
  var MSG = {
    ASSIGN: '도면 담당자 지정 창을 엽니다.',
    WAITING: '작업실을 엽니다. 담당이 정해지면 그리기를 시작합니다.',
    IN_PROGRESS: '작업실을 엽니다. 다 그리면 [도면 전달]로 영업에게 보냅니다.',
    RETURNED: '작업실을 엽니다. 수정 요청 내용을 보고 도면을 고쳐서 영업에게 다시 보내 주세요.',
    TRANSFERRED: '작업실을 엽니다. 이 단계는 영업이 고객에게 확인받는 중이에요.',
    FINAL_WAIT: '작업실을 엽니다. 최종 도면을 다 올리면 이 칸 맨 위에 \'넘길 준비 됨\' 표시가 붙어요.',
    READY: '작업실을 엽니다. 거기서 [생산으로 넘기기]를 누르면 주문이 생산 단계로 넘어가요.',
    PRODUCTION: '작업실을 엽니다.'
  };
  // 지연 표시를 붙이는 단계. READY 는 뺀다 — 도면은 이미 다 올라가 마감은 지켰고 남은 일은 [생산으로 넘기기] 한 번뿐이다.
  var LATE_ST = { WAITING: true, IN_PROGRESS: true, RETURNED: true, FINAL_WAIT: true };
  var WD = ['일', '월', '화', '수', '목', '금', '토'];
  var STORE_KEY = 'foms-drawing-board-b4-v2';  // v2: 단계를 모두 켠 기본값(2026-12-16) — 옛 저장값을 버린다

  /** 줄이 서는 칸 — 생산 넘김 준비됨은 최종 도면 기다림 칸에 선다. */
  function colOf(r) { return r.st === 'READY' ? 'FINAL_WAIT' : r.st; }
  /** 한 칸의 카드 — 넘길 준비 됨을 맨 위로, 그다음 내 일 먼저 → 마감 빠른 순. */
  function colRows(list, col) {
    return list.filter(function (r) { return colOf(r) === col; }).sort(function (a, b) {
      return ((b.st === 'READY') - (a.st === 'READY')) || sortRows(a, b);
    });
  }
  function isDone(r) { return r.st === 'PRODUCTION'; }

  function safeJsonParse(val, fb) {
    try { return val ? JSON.parse(val) : fb; } catch (_) { return fb; }
  }
  function pad(n) { return String(n).padStart(2, '0'); }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parse(s) {
    if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null;
    var p = s.split('-').map(Number);
    return new Date(p[0], p[1] - 1, p[2]);
  }
  function md(d) { return (d.getMonth() + 1) + '/' + d.getDate() + '(' + WD[d.getDay()] + ')'; }
  function diff(a, b) { return Math.round((a - b) / 86400000); }
  function addDays(d, n) { var x = new Date(d); x.setDate(x.getDate() + n); return x; }

  function prepare(rows, meta) {
    var sales = meta.role === 'SALES';
    return (Array.isArray(rows) ? rows : []).filter(function (r) { return r && ST[r.st]; }).map(function (r) {
      var o = Object.assign({}, r);
      // 확정 대기인데 저장만 하고 아직 안 보낸 도면이 있으면 도면팀이 보낼 차례다 — 처음에 꺼 둔 '확정 대기' 칸에 숨지 않게 '작업중'으로 본다.
      if (o.st === 'TRANSFERRED' && !o.as && Number(o.pend) > 0) o.st = 'IN_PROGRESS';
      o.cd = parse(o.day);
      o.dlD = parse(o.dl);
      o.bdD = parse(o.bd);
      o.mine = !!o.mine && (sales || ST[o.st].team);
      o.free = !sales && o.st === 'WAITING' && !o.dr;
      o.lateFlag = !!o.late && !!LATE_ST[o.st];
      o.hay = [o.c, o.id, o.dr, o.sales].join(' ').toLowerCase();
      return o;
    });
  }

  function defaultState() {
    return { key: 'cd', hide: {}, mine: false, b3mine: false, q: '', day: '', sel: null };
  }
  function loadState() {
    var s = defaultState();
    try {
      var saved = safeJsonParse(window.sessionStorage.getItem(STORE_KEY), null);
      if (saved && typeof saved === 'object') {
        if (saved.key === 'dl' || saved.key === 'cd') s.key = saved.key;
        if (saved.hide && typeof saved.hide === 'object') s.hide = saved.hide;
        s.mine = !!saved.mine;
        s.b3mine = !!saved.b3mine;
        s.day = typeof saved.day === 'string' ? saved.day : '';
        s.sel = typeof saved.sel === 'number' ? saved.sel : null;
      }
    } catch (_) { /* 저장소를 못 쓰면 기본값 */ }
    return s;
  }
  function saveState(s) {
    try {
      window.sessionStorage.setItem(STORE_KEY, JSON.stringify(
        { key: s.key, hide: s.hide, mine: s.mine, b3mine: s.b3mine, day: s.day, sel: s.sel }));
    } catch (_) { /* 무시 */ }
  }

  /** 처음 화면에서 고르는 칸 — 지난 칸에 도면팀 차례 일이 있으면 그 칸, 없으면 오늘부터 처음으로 건수가 있는 칸, 다 비었으면 오늘. */
  function firstDay(weeks, lateRows, dayRows) {
    var isWork = function (r) { return !isDone(r); };  // 생산 넘어감만 있는 날은 처음에 고르지 않는다
    if (lateRows.some(function (r) { return ST[r.st].team; })) return 'late';
    var open = null, filled = null;
    weeks.forEach(function (w) {
      w.tiles.forEach(function (t) {
        if (t.off || t.past) return;
        if (!open) open = t.id;
        if (!filled && dayRows(t.id).some(isWork)) filled = t.id;
      });
      if (!filled && w.weekend.show && w.weekend.list.some(isWork)) filled = w.weekend.id;
    });
    return filled || open || 'late';
  }

  /** 날짜 칸 셈 — 시안 viewB4 L660-701 + 주말 칸. */
  function compute(S, all, meta) {
    var today = parse(meta.today) || new Date();
    var todayIso = iso(today);
    var offSet = {};
    (meta.off_days || []).forEach(function (d) { offSet[d] = true; });
    var isOff = function (d) { return d.getDay() === 0 || d.getDay() === 6 || !!offSet[iso(d)]; };
    var keyOf = function (r) { return S.key === 'dl' ? r.dlD : r.cd; };
    var q = (S.q || '').trim().toLowerCase();
    var base = all.filter(function (r) {
      return (!S.mine || r.mine || r.free) && (!q || r.hay.indexOf(q) !== -1);
    });
    var rows = base.filter(function (r) { return !S.hide[colOf(r)]; });
    var days = (meta.weekdays || []).map(parse).filter(Boolean);
    var mon = days[0] || addDays(today, -((today.getDay() + 6) % 7));
    var end = addDays(mon, 11);
    // 생산 넘어감은 시공일 지남 칸에 넣지 않는다 — 이미 넘겼으면 도면팀이 늦은 게 아니다.
    var lateRows = rows.filter(function (r) { var k = keyOf(r); return k && k < today && !isDone(r); });
    var lateIds = {};
    lateRows.forEach(function (r) { lateIds[r.id] = true; });
    var laterRows = rows.filter(function (r) { var k = keyOf(r); return k && k > end; });
    var noneRows = rows.filter(function (r) { return !keyOf(r); });
    var weekendOf = function (w) {
      var from = addDays(mon, w * 7), to = addDays(from, 6);
      return rows.filter(function (r) {
        var k = keyOf(r);
        return k && !lateIds[r.id] && k >= from && k <= to && isOff(k);
      });
    };
    var weeks = [0, 1].map(function (w) {
      var tiles = [0, 1, 2, 3, 4].map(function (i) {
        var d = days[w * 5 + i] || addDays(mon, w * 7 + i);
        var id = iso(d);
        return { id: id, date: d, off: isOff(d), today: id === todayIso, past: d < today && id !== todayIso };
      });
      var we = weekendOf(w);
      return { tiles: tiles, weekend: { id: 'we' + w, list: we, show: S.key === 'cd' || we.length > 0 } };
    });
    var dayRows = function (id) {
      if (id === 'late') return lateRows;
      if (id === 'later') return laterRows;
      if (id === 'none') return noneRows;
      if (id === 'we0') return weeks[0].weekend.list;
      if (id === 'we1') return weeks[1].weekend.list;
      return rows.filter(function (r) { var k = keyOf(r); return k && iso(k) === id && !lateIds[r.id] && !isOff(k); });
    };
    var ids = ['late', 'later', 'none'];
    weeks.forEach(function (w) {
      w.tiles.forEach(function (t) { if (!t.off) ids.push(t.id); });
      if (w.weekend.show) ids.push(w.weekend.id);
    });
    if (ids.indexOf(S.day) === -1) S.day = firstDay(weeks, lateRows, dayRows);
    var counts = {};
    ORDER.forEach(function (st) { counts[st] = base.filter(function (r) { return colOf(r) === st; }).length; });
    return {
      today: today, todayIso: todayIso, base: base, rows: rows, weeks: weeks, counts: counts,
      lateRows: lateRows, laterRows: laterRows, noneRows: noneRows, dayRows: dayRows
    };
  }

  /** 칸마다 내 일 먼저 → 마감 빠른 순(시안 sortRows). */
  function sortRows(a, b) {
    if (a.mine !== b.mine) return a.mine ? -1 : 1;
    var x = a.dlD ? a.dlD.getTime() : 9e15, y = b.dlD ? b.dlD.getTime() : 9e15;
    return x - y;
  }

  /** 고른 날의 줄과 고른 주문(없으면 내 일 1순위 → 첫 줄). */
  function pickList(S, c) {
    var list = c.dayRows(S.day);
    var all = list.length;
    var mineN = list.filter(function (r) { return r.mine || r.free; }).length;
    if (S.b3mine) list = list.filter(function (r) { return r.mine || r.free; });
    var has = list.some(function (r) { return r.id === S.sel; });
    if (!has) {
      var work = list.filter(function (r) { return !isDone(r); });
      var f = list.filter(function (r) { return r.mine || r.free; }).sort(sortRows)[0]
        || work.slice().sort(sortRows)[0] || list.slice().sort(sortRows)[0];
      S.sel = f ? f.id : null;
    }
    return { list: list, all: all, mineN: mineN };
  }

  window.FomsB4Data = {
    ORDER: ORDER, ST: ST, NEXT: NEXT, MSG: MSG,
    safeJsonParse: safeJsonParse, parse: parse, iso: iso, md: md, diff: diff,
    prepare: prepare, loadState: loadState, saveState: saveState, compute: compute,
    sortRows: sortRows, pickList: pickList, colOf: colOf, colRows: colRows, isDone: isDone
  };
})();
