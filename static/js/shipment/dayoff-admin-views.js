/* 출고 담당 휴무 신청 — 화면 글 짜기(그리기만, 요청 · 동작은 dayoff-admin.js).
   시안 docs/specs/2026-12-17-installer-dayoff_mockup.html ③ 291~355줄(폰) · ④ 377~390줄(PC 창) · ⑤ 404~418줄(설정 시공자). */
(function () {
  'use strict';
  if (window.FomsDayoffViews) return;

  var WD = ['일', '월', '화', '수', '목', '금', '토'];
  var STATUS = {
    WAITING: ['fdo-b-wait', '기다림'], APPROVED: ['fdo-b-ok', '받음'],
    REJECTED: ['fdo-b-no', '안 됨'], CANCELED: ['fdo-b-cancel', '기사님이 취소']
  };
  var RULES = '*최소 7일전에 휴무신청을 해주셔야 합니다. *월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다.';

  function statusOf(r) {
    if (r.canceled_by_shipment) return ['fdo-b-cancel', '출고에서 취소'];
    return STATUS[r.status] || STATUS.CANCELED;
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function mon(s) { return +String(s).slice(5, 7); }
  function day(s) { return +String(s).slice(8, 10); }
  function wd(s) { return WD[new Date(+s.slice(0, 4), mon(s) - 1, day(s)).getDay()]; }
  function created(r) { return String(r.created_at || '').slice(5, 10); }

  // 날짜 이어 쓰기 — 같은 달이면 둘째부터 달을 뺀다. withWd: "12월 28일(월) · 29일(화)", 아니면 "12월 28일, 29일".
  function dates(list, withWd) {
    var prev = '';
    return (list || []).slice().sort().map(function (s) {
      var m = s.slice(0, 7);
      var txt = (m === prev ? '' : mon(s) + '월 ') + day(s) + '일' + (withWd ? '(' + wd(s) + ')' : '');
      prev = m;
      // 날짜 하나는 줄이 끊기지 않게 한 조각으로 묶는다(withWd 일 때 화면 글).
      return withWd ? '<span class="fdo-dt">' + txt + '</span>' : txt;
    }).join(withWd ? ' · ' : ', ');
  }
  function datesCard(r) {
    var list = r.dates || [];
    return dates(list, true) + (list.length === 1 ? ' 하루' : '');
  }

  // 이번 달 휴무 = 신청이 걸친 달 가운데 가장 많은 달(서버 month_breakdown). 받은 휴무 + (아직 안 받은 신청) + 이번 = 합.
  function count(r) {
    var rows = r.month_breakdown || [];
    var top = rows[0] || null;
    rows.forEach(function (x) { if (x.total > top.total) top = x; });
    if (!top) return { approved: 0, other: 0, mine: (r.dates || []).length, total: +r.month_count || 0 };
    var other = Math.max(0, top.total - top.approved - top.this_request);
    return { approved: top.approved, other: other, mine: top.this_request, total: top.total };
  }
  function totalHtml(c, text) {
    return c.total >= 4 ? '<b class="fdo-over">' + text + '</b>' : text;
  }
  function countLong(c) {
    return '이번 달 휴무: 받은 휴무 ' + c.approved + '번 + ' + (c.other ? '아직 안 받은 신청 ' + c.other + '번 + ' : '')
      + '이번 신청 ' + c.mine + '번 = ' + totalHtml(c, c.total + '번');
  }
  function countShort(c) {
    return totalHtml(c, '받은 휴무 ' + c.approved + '번 + ' + (c.other ? '안 받은 신청 ' + c.other + '번 + ' : '') + '이번 ' + c.mine + '번 = ' + c.total + '번');
  }
  function memoLine(r) {
    var canceled = r.status === 'CANCELED' && r.decided_at ? ' · ' + String(r.decided_at).slice(5, 10) + ' 취소' : '';
    return esc(created(r) + ' 신청' + canceled + (r.memo ? ' · ' + r.memo : ''));
  }
  function clashLong(r) {
    return (r.clashes || []).map(function (c) {
      return '<div class="fdo-clash">' + mon(c.date) + '월 ' + day(c.date) + '일(' + wd(c.date) + ')에 이미 시공 ' + c.count + '곳이 잡혀 있습니다</div>';
    }).join('');
  }
  function clashShort(r, suffix) {
    return (r.clashes || []).map(function (c) { return day(c.date) + '일 ' + (suffix ? '시공 ' : '') + c.count + '곳' + (suffix || ''); }).join(', ');
  }
  function buttons(r, pc) {
    if (r.status !== 'WAITING') {
      var s = statusOf(r);
      return '<span class="fdo-badge ' + s[0] + '">' + s[1] + '</span>';
    }
    var id = esc(r.id);
    if (pc) {
      return '<button type="button" class="fdo-sb fdo-sb--no" data-fdo-reject="' + id + '">안 됨</button> '
        + '<button type="button" class="fdo-sb fdo-sb--ok" data-fdo-approve="' + id + '">받아 주기</button>';
    }
    return '<div class="fdo-two"><button type="button" class="fdo-btn fdo-btn--no" data-fdo-reject="' + id + '">안 됨</button>'
      + '<button type="button" class="fdo-btn" data-fdo-approve="' + id + '">받아 주기</button></div>';
  }

  // ③-2 폰 카드(시안 315~328줄)
  function phoneCard(r) {
    var s = statusOf(r);
    var meta = memoLine(r);
    if (r.status === 'WAITING') meta += '<br>' + countLong(count(r));
    else if (r.status === 'REJECTED' && r.reject_reason) meta += '<br>까닭: ' + esc(r.reject_reason);
    return '<div class="fdo-card fdo-req" data-fdo-req="' + esc(r.id) + '">'
      + '<div class="fdo-rtop"><span class="fdo-nm">' + esc(r.worker_name) + '</span><span class="fdo-badge ' + s[0] + '">' + s[1] + '</span></div>'
      + '<div class="fdo-dates">' + datesCard(r) + '</div>'
      + '<div class="fdo-meta">' + meta + '</div>'
      + (r.status === 'WAITING' ? clashLong(r) + buttons(r, false) : '') + '</div>';
  }

  function phoneList(waiting, past) {
    var html = waiting.length ? waiting.map(phoneCard).join('') : '<div class="fdo-empty">기다리는 신청이 없습니다.</div>';
    html += '<button type="button" class="fdo-sec" data-fdo-past>지난 신청 보기 ›</button>';
    if (past) html += past.length ? past.map(phoneCard).join('') : '<div class="fdo-empty">지난 신청이 없습니다.</div>';
    return html;
  }

  // ④ PC 창(시안 377~390줄)
  function pcRow(r) {
    var c = count(r);
    var clash = clashShort(r, ' 잡혀 있음');
    return '<tr data-fdo-req="' + esc(r.id) + '"><td><b>' + esc(r.worker_name) + '</b><div class="fdo-small">' + memoLine(r) + '</div></td>'
      + '<td>' + dates(r.dates, true) + (clash ? '<div class="fdo-clashs">' + clash + '</div>' : '') + '</td>'
      + '<td>' + totalHtml(c, c.total + '번') + '</td><td class="fdo-nw">' + buttons(r, true) + '</td></tr>';
  }
  function pcPop(waiting, settingsUrl) {
    return '<div class="fdo-h">🌙 휴무 신청 · 기다리는 ' + waiting.length + '건 <button type="button" class="fdo-x" data-fdo-pop-close aria-label="닫기">✕</button></div>'
      + '<table class="fdo-rq"><tr><th>기사님</th><th>쉬려는 날</th><th class="fdo-nw">이번 달</th><th></th></tr>'
      + (waiting.length ? waiting.map(pcRow).join('') : '<tr><td colspan="4" class="fdo-small">기다리는 신청이 없습니다.</td></tr>')
      + '</table><a class="fdo-pop-foot" href="' + esc(settingsUrl) + '">지난 신청 · 기사님별 달력은 출고 설정 › 시공자 ›</a>';
  }

  // ⑤ 설정 · 시공자 위 칸(시안 404~410줄)
  function setRow(r) {
    var clash = clashShort(r, '');
    var cells = '<td>' + dates(r.dates, true) + '</td><td>' + (r.memo ? esc(r.memo) : '—') + '</td>';
    if (r.status === 'WAITING') {
      cells += '<td>' + countShort(count(r)) + '</td>'
        + (clash ? '<td class="fdo-clashs">' + clash + '</td>' : '<td>없음</td>');
    } else {
      cells += '<td class="fdo-small">' + memoLine(r) + '</td><td>' + (r.reject_reason ? esc(r.reject_reason) : '') + '</td>';
    }
    return '<tr data-fdo-req="' + esc(r.id) + '"><td><b>' + esc(r.worker_name) + '</b></td>' + cells
      + '<td class="fdo-nw">' + buttons(r, true) + '</td></tr>';
  }
  function settingsCard(waiting, past) {
    var html = '<div class="fdo-set-card"><div class="fdo-h">🌙 휴무 신청 <span class="fdo-badge fdo-b-wait">기다림 ' + waiting.length + '</span>'
      + '<button type="button" class="fdo-link" data-fdo-past>지난 신청 보기 ›</button></div>'
      + '<div class="fdo-ruleline">기사님 화면 안내: ' + RULES + '</div>'
      + '<table class="fdo-rq"><tr><th>기사님</th><th>쉬려는 날</th><th>하실 말씀</th><th>이번 달 휴무</th><th>그날 잡힌 시공</th><th></th></tr>'
      + (waiting.length ? waiting.map(setRow).join('') : '<tr><td colspan="6" class="fdo-small">기다리는 신청이 없습니다.</td></tr>')
      + '</table>';
    if (past) {
      html += '<table class="fdo-rq"><tr><th>기사님</th><th>쉬려는 날</th><th>하실 말씀</th><th>신청</th><th>까닭</th><th>지난 신청</th></tr>'
        + (past.length ? past.map(setRow).join('') : '<tr><td colspan="6" class="fdo-small">지난 신청이 없습니다.</td></tr>') + '</table>';
    }
    return html + '<div class="fdo-set-gap"></div></div>';
  }

  // ③-3 안 됨 창(시안 334~346줄)
  function rejectSheet(r) {
    return '<div class="fdo-dim" data-fdo-reject-close></div>'
      + '<div class="fdo-sheet fdo-sheet--short" role="dialog" aria-modal="true" aria-label="안 됨으로 보내기">'
      + '<div class="fdo-grab"></div><p class="fdo-sh-t"><span>' + esc(r.worker_name) + ' · ' + dates(r.dates, false) + ' 안 됨</span></p>'
      + '<div class="fdo-label">까닭(기사님께 보입니다)</div>'
      + '<input class="fdo-memo" type="text" maxlength="200" data-fdo-reason aria-label="까닭" placeholder="까닭을 한 줄 적어 주세요">'
      + '<div class="fdo-chips"><button type="button" class="fdo-pill" data-fdo-chip>그날 시공이 많습니다</button>'
      + '<button type="button" class="fdo-pill" data-fdo-chip>이미 쉬는 기사님이 많습니다</button></div>'
      + '<button type="button" class="fdo-btn fdo-btn--send-no" data-fdo-send-reject="' + esc(r.id) + '">안 됨으로 보내기</button></div>';
  }

  window.FomsDayoffViews = {
    esc: esc, dates: dates, phoneList: phoneList, pcPop: pcPop, settingsCard: settingsCard, rejectSheet: rejectSheet
  };
})();
