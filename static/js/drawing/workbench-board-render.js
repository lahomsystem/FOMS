/**
 * 도면 작업실 PC 첫 화면 새 판(B4) — 그리기.
 * 시안 drawing-workbench-mockup.html L375-416(dlChip · flags · cdText · actBtn · nextText) · L660-733(viewB4 · paneB4).
 * 글로 들어가는 값(고객명 · 담당 이름 · 회차)은 모두 esc() 를 거친다. 단계 색은 class(st-*), 막대 폭은 style.setProperty.
 * 2026-12-16: 넘길 준비 됨(READY)은 최종 도면 기다림 칸 맨 위 표시, 생산 넘어감(PRODUCTION) 카드는 흐린 읽기 전용 카드.
 */
(function () {
  'use strict';
  if (window.FomsB4Render) return;
  var D = window.FomsB4Data;
  if (!D) return;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function safeUrl(u) {
    var s = String(u || '');
    return s.charAt(0) === '/' && s.charAt(1) !== '/' ? s : '#';
  }
  function stCls(st) { return 'st-' + D.ST[st].k; }

  function dlChip(r, today) {
    if (!r.dlD) return '<span class="tag t-ok">시공일 미정</span>';
    var n = D.diff(r.dlD, today);
    if (r.st === 'TRANSFERRED' && n >= 0) return '<span class="muted">마감 ' + D.md(r.dlD) + '</span>';
    if (n < 0) return '<span class="tag t-late">마감 지남 · ' + D.md(r.dlD) + '</span>';
    if (n === 0) return '<span class="tag t-late">오늘 마감</span>';
    if (n === 1) return '<span class="tag t-soon">내일 마감</span>';
    if (n <= 3) return '<span class="tag t-soon">마감 ' + D.md(r.dlD) + '</span>';
    return '<span class="muted">마감 ' + D.md(r.dlD) + '</span>';
  }
  function flags(r) {
    var h = '';
    if (r.as) h += '<span class="tag t-as">AS ' + esc(r.r) + '</span>';
    if (r.lateFlag) h += '<span class="tag t-late">지연</span>';
    if (r.pend && !r.as) h += '<span class="tag t-pend">보낼 도면 ' + Number(r.pend) + '장</span>';
    if (r.u) h += '<span class="tag t-unread">미확인 ' + Number(r.u) + '건</span>';
    if (r.chg) h += '<span class="tag t-chg">주문변경</span>';
    return h;
  }
  /** 놓인 날 글 — 지방 상차 · 협력사 희망일이면 그 날을 앞에(생산 탭과 같은 출고일), 상차면 시공일도 함께. */
  function cdText(r) {
    if (r.cd && r.sk === '상차') return '상차 ' + D.md(r.cd) + ' · 시공 ' + (r.bdD ? D.md(r.bdD) : '미정');
    if (r.cd && r.sk === '희망일') return '희망일 ' + D.md(r.cd);
    return r.cd ? (r.as ? 'AS 방문 ' : '시공 ') + D.md(r.cd) : (r.as ? 'AS 방문 미정' : '시공일 미정');
  }
  /** 자세히 칸 날짜 줄 — 상차일 · 희망일이면 시공일 줄 위에 한 줄 더. */
  function dayDl(r) {
    if (r.as) return '<dt>AS 방문</dt><dd>' + (r.cd ? D.md(r.cd) : '미정') + '</dd>';
    if (!r.sk) return '<dt>시공일</dt><dd>' + (r.cd ? D.md(r.cd) : '미정') + '</dd>';
    return '<dt>' + (r.sk === '상차' ? '상차일' : '희망일') + '</dt><dd>' + (r.cd ? D.md(r.cd) : '미정') + '</dd>'
      + '<dt>시공일</dt><dd>' + (r.bdD ? D.md(r.bdD) : '미정') + '</dd>';
  }
  function nextText(r) {
    if (r.as) return r.st === 'TRANSFERRED' ? 'AS 확인 기다림 · ' + r.r : 'AS 도면 그리기 · ' + r.r;
    if (r.st === 'IN_PROGRESS' && r.pend) return '저장해 둔 도면 ' + Number(r.pend) + '장을 영업에게 보내 주세요';
    if (r.st === 'RETURNED' && r.pend) return D.NEXT.RETURNED + ' · 보낼 도면 ' + Number(r.pend) + '장';
    return D.NEXT[r.st];
  }
  function actHtml(r, meta) {
    var url = esc(safeUrl(r.url));
    var id = Number(r.id);
    if (meta.role === 'SALES') return '<a class="act" href="' + url + '" data-a="' + id + '">상세 보기</a>';
    if (r.free && meta.can_assign) {
      return '<button type="button" class="act wait" data-assign="' + id + '">도면 담당자 지정</button>';
    }
    if (r.mine || r.act) {  // act = 최종 도면 · 생산 넘기기는 도면팀 누구나(12-20)
      var s = D.ST[r.st];
      var label = s.btn;
      if (r.st === 'RETURNED' && !r.u) label = '도면 전달';
      if (r.st === 'IN_PROGRESS' && r.as) label = 'AS 도면 전달';
      var fix = r.st === 'READY'  // 다 올린 뒤에도 고칠 길(12-21 핫픽스) — 작업실의 펜 · 올리기 단추로 간다.
        ? '<a class="act ghost" href="' + url + '" data-a="' + id + '" data-fix-final>최종 도면 고치기</a>' : '';
      return '<a class="act ' + s.cls + '" href="' + url + '" data-a="' + id + '">' + label + '</a>' + fix;
    }
    return '<a class="act ghost" href="' + url + '" data-a="' + id + '">작업 열기</a>';
  }

  function tile(S, id, title, list, cls, extraHead) {
    var mine = 0, unread = 0, chg = 0;
    list.forEach(function (r) { if (r.mine || r.free) mine++; if (r.u) unread++; if (r.chg) chg++; });
    var bar = '';
    if (list.length) {
      D.ORDER.forEach(function (st) {
        var n = list.filter(function (r) { return D.colOf(r) === st; }).length;
        if (n) bar += '<i class="' + stCls(st) + '" data-w="' + (n * 100 / list.length).toFixed(2) + '"></i>';
      });
    }
    return '<button type="button" class="b3-tile ' + (cls || '') + '" data-day="' + id + '" aria-pressed="' + (S.day === id) + '">'
      + '<span class="b3-th"><span>' + title + '</span>' + (extraHead || '') + '</span>'
      + '<span class="b3-n">' + list.length + '<small>건</small></span>'
      + '<span class="b3-bar" aria-hidden="true">' + bar + '</span>'
      + '<span class="b3-meta">' + (mine ? '<span class="tag b3-tag-me">내 일 ' + mine + '</span>' : '')
      + (unread ? '<span class="tag t-unread">미확인 ' + unread + '</span>' : '')
      + (chg ? '<span class="tag t-chg">변경 ' + chg + '</span>' : '') + '</span></button>';
  }

  function stripHtml(S, c) {
    var h = tile(S, 'late', S.key === 'dl' ? '마감 지남' : '시공일 지남', c.lateRows, 'late side');
    c.weeks.forEach(function (w, wi) {
      h += '<span class="b4-sep">' + (wi === 0 ? '이번 주' : '다음 주') + '</span>';
      w.tiles.forEach(function (t) {
        if (t.off) {
          h += '<div class="b3-tile off"><span class="b3-th"><span>' + D.md(t.date) + '</span><span class="hol">쉬는 날</span></span></div>';
          return;
        }
        h += tile(S, t.id, D.md(t.date), c.dayRows(t.id), t.past ? 'past' : '', t.today ? '<span class="tdy">오늘</span>' : '');
      });
      if (w.weekend.show) h += tile(S, w.weekend.id, '주말', w.weekend.list, '', '');
    });
    h += '<span class="b4-sep">그 뒤</span>' + tile(S, 'later', '다음 주 뒤', c.laterRows, 'side')
      + tile(S, 'none', '시공일 미정', c.noneRows, 'side');
    return h;
  }

  function dayTitle(S, c) {
    if (S.day === 'late') return S.key === 'dl' ? '마감 지남' : '시공일 지남';
    if (S.day === 'later') return '다음 주 뒤';
    if (S.day === 'none') return '시공일 미정';
    var tail = S.key === 'dl' ? ' 도면 마감' : ' 시공';
    if (S.day === 'we0' || S.day === 'we1') return (S.day === 'we0' ? '이번 주' : '다음 주') + ' 주말' + tail;
    var d = D.parse(S.day);
    return (d ? D.md(d) : '') + (S.day === c.todayIso ? ' 오늘' : '') + tail;
  }

  // 확정 대기 = 영업 차례 → 영업 담당을 강조 색으로(시공일 보기에서는 마감 글을 뺀다, 사장님 2026-12-20).
  function l2Head(S, r, done) {
    var when = S.key === 'dl' || done ? cdText(r) : '';
    if (r.st === 'TRANSFERRED') {
      return '<span class="b4-sales">영업 ' + (r.sales ? esc(r.sales) : '미지정') + '</span>' + (when ? ' · ' + when : '');
    }
    return when || '마감 ' + (r.dlD ? D.md(r.dlD) : '-');
  }

  function cardHtml(S, r) {
    var done = D.isDone(r);
    return '<button type="button" class="b4-card' + (r.mine ? ' mine' : '') + (done ? ' done' : '') + '" data-o4="' + Number(r.id) + '" aria-pressed="' + (S.sel === r.id) + '">'
      + '<span class="l1"><span class="nm">' + esc(r.c) + '</span><span class="muted">#' + Number(r.id) + '</span>'
      + (r.st === 'READY' ? '<span class="tag t-rdy">넘길 준비 됨</span>' : '')
      + (r.mine ? '<span class="tag b3-tag-me">내 일</span>' : '') + flags(r) + '</span>'
      + '<span class="l2">' + l2Head(S, r, done) + ' · 도면 ' + (r.dr ? esc(r.dr) : '미지정') + '</span></button>';
  }

  function boardHtml(S, list) {
    var h = '';
    D.ORDER.filter(function (st) { return !S.hide[st]; }).forEach(function (st) {
      var g = D.colRows(list, st);
      h += '<section class="b4-col ' + stCls(st) + '"><div class="b4-colh"><span class="t">' + D.ST[st].label + '<b>' + g.length + '</b></span>'
        + '<span class="who">' + D.ST[st].who + '</span></div><div class="b4-colb">'
        + (g.map(function (r) { return cardHtml(S, r); }).join('') || '<div class="b4-empty">이 날은 없어요</div>')
        + '</div></section>';
    });
    return h;
  }

  /** 생산 넘어감 — 읽기 전용(도면팀 일 끝). 생산으로 넘긴 날은 알 때만. */
  function paneDoneHtml(r, meta) {
    var ho = D.parse(r.ho);
    return '<div><span class="b4-badge">' + D.ST[r.st].label + '</span></div>'
      + '<h3>' + esc(r.c) + ' <span class="muted">#' + Number(r.id) + '</span></h3>'
      + '<div class="next">' + esc(D.NEXT[r.st]) + '</div>'
      + '<dl>' + dayDl(r)
      + '<dt>도면 담당</dt><dd>' + (r.dr ? esc(r.dr) : '미지정') + '</dd>'
      + '<dt>영업</dt><dd>' + (r.sales ? esc(r.sales) : '-') + '</dd>'
      + (ho ? '<dt>생산 넘긴 날</dt><dd>' + D.md(ho) + '</dd>' : '')
      + '</dl>' + actHtml(r, meta)
      + '<button type="button" class="plink" data-b4-prodonly>생산 중 주문만 보기</button>'
      + '<p class="dmsg" data-b4-dmsg aria-live="polite"></p>';
  }

  function paneHtml(r, meta, today) {
    if (D.isDone(r)) return paneDoneHtml(r, meta);
    var f = flags(r);
    return '<div><span class="b4-badge">' + D.ST[r.st].label + '</span>' + (r.mine ? ' <span class="tag t-ok">내 할 일</span>' : '') + '</div>'
      + '<h3>' + esc(r.c) + ' <span class="muted">#' + Number(r.id) + '</span></h3>'
      + '<div class="next">다음 할 일 · ' + esc(nextText(r)) + '</div>'
      + '<dl>' + dayDl(r)
      + '<dt>도면 마감</dt><dd>' + dlChip(r, today) + '</dd>'
      + '<dt>도면 담당</dt><dd>' + (r.dr ? esc(r.dr) : '<b>미지정</b>') + '</dd>'
      + '<dt>영업</dt><dd>' + (r.sales ? esc(r.sales) : '-') + '</dd>'
      + (r.r ? '<dt>회차 · 파일</dt><dd>' + esc(r.r) + ' · ' + Number(r.f) + '건</dd>' : '')
      + (f ? '<dt>알림</dt><dd class="flags">' + f + '</dd>' : '')
      + '</dl>' + actHtml(r, meta)
      + '<p class="dmsg" data-b4-dmsg aria-live="polite"></p>';
  }

  function setPressed(el, on) { if (el) el.setAttribute('aria-pressed', on ? 'true' : 'false'); }

  /** 판 전체를 다시 그린다 — 위 줄의 입력 칸은 서버가 그린 그대로 둔다(글자 치는 중 커서 보존). */
  function render(root, ctx) {
    var S = ctx.S, meta = ctx.meta;
    var c = D.compute(S, ctx.all, meta);
    var pick = D.pickList(S, c);
    D.saveState(S);

    setPressed(root.querySelector('[data-b4-mine]'), S.mine);
    root.querySelectorAll('[data-st2]').forEach(function (b) { setPressed(b, !S.hide[b.getAttribute('data-st2')]); });
    root.querySelectorAll('[data-b4-n]').forEach(function (b) {
      var st = b.getAttribute('data-b4-n');
      b.textContent = st === 'PRODUCTION' ? String(Number(meta.production_count) || 0) : String(c.counts[st] || 0);
    });
    root.querySelectorAll('.seg [data-k]').forEach(function (b) { setPressed(b, b.getAttribute('data-k') === S.key); });

    var strip = root.querySelector('[data-b4-strip]');
    if (strip) strip.innerHTML = stripHtml(S, c);
    root.querySelectorAll('[data-w]').forEach(function (i) { i.style.setProperty('width', i.getAttribute('data-w') + '%'); });

    var title = root.querySelector('[data-b4-title]');
    if (title) title.textContent = dayTitle(S, c) + ' · ' + pick.all + '건';
    setPressed(root.querySelector('[data-b3mine]'), S.b3mine);
    var mineN = root.querySelector('[data-b4-mine-n]');
    if (mineN) mineN.textContent = String(pick.mineN);
    var board = root.querySelector('[data-b4-board]');
    if (board) board.innerHTML = boardHtml(S, pick.list);

    var pane = root.querySelector('[data-b4-pane]');
    if (!pane) return;
    var r = null;
    ctx.all.forEach(function (x) { if (x.id === S.sel) r = x; });
    if (!r) {
      pane.className = 'b4-pane';
      pane.removeAttribute('aria-label');
      pane.innerHTML = '<p class="hint">이 날에 고를 주문이 없어요. 위 날짜 줄에서 다른 날을 눌러 보세요.</p>';
      return;
    }
    pane.className = 'b4-pane ' + stCls(r.st);
    pane.setAttribute('aria-label', '주문 ' + Number(r.id));
    pane.innerHTML = paneHtml(r, meta, c.today);
  }

  window.FomsB4Render = { render: render, esc: esc, safeUrl: safeUrl, cdText: cdText, dayDl: dayDl };
})();
