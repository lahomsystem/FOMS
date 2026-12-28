/**
 * 정산 대시보드 · 탭 "설치 시공비" — 공용 조각(표기 · DOM · fetch) (설계서 §5.4 · 1-E).
 *
 * 이 탭의 스크립트는 11개로 나뉜다(파일당 300줄 래칫 — tests/harness/test_file_size_ratchet.py):
 *   installer-pay-core.js            표기 · DOM 만들기 · fetch 도우미 · 작은 입력 창(이 파일)
 *   installer-pay-settings-rules.js  설정 창의 칸(단가 · 추가 · AS · 운임 · 분류 규칙 · 기사님)
 *   installer-pay-settings.js        설정 창 열기 · 닫기 · 불러오기 · 저장
 *   installer-pay-extra.js           ② 추가 금액 창 · 하루 추가 금액 빼기
 *   installer-pay-override.js        ② 시공비 고치기 창(품목 줄 · 운임 · 5자 채움) · 자동으로 되돌리기
 *   installer-pay-issues.js          ② 확인 필요 모아 보기 · 시공비 없음 확정 · AS 확인 · 거리 · 짝 잃은 고침
 *   installer-pay-detail.js          오른쪽 내역 창(날짜 · 제품별) · 다음 사람 · 바깥 클릭 · Esc
 *   installer-pay-close.js           ③ 확인 끝 · 마감 · 마감 풀기 · 돈 드림 · 엑셀 받기
 *   installer-pay-adjust.js          ③ 내역 창 위쪽(상태 · 이 기사님 엑셀 · 알림 · 지난달 조정)
 *   installer-pay-charts.js          ③ [그래프 보기] 그래프 셋(SVG)
 *   installer-pay-table.js           마운트 · 조회 · 위 줄 · 합계 카드 · 사람별 표(진입점)
 * 서로는 전역 이름공간 `window.FomsSettleInstallerPay` 하나로만 만난다.
 *
 * 1단계는 보기 전용이다. **돈 셈은 서버가 한다** — 여기서는 서버가 준 숫자를 그대로 그린다.
 * 서버 문자열(이름 · 품목 · 사유)은 전부 textContent 로 넣는다(innerHTML 미사용).
 * 쓰기 요청의 CSRF 헤더는 공용 fetch 래퍼가 자동으로 싣는다(WRITE-GUARD-01).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};

  P.TAX_LABELS = { WITHHOLD_3_3: '3.3% 공제 지급', VAT_10: '세금계산서', NONE: '세금 없이 지급', UNSET: '지급 방식 정하지 않음' };
  P.TAX_CHIPS = { WITHHOLD_3_3: '3.3%', VAT_10: '세금계산서', NONE: '세금 없음', UNSET: '방식 없음' };
  P.TAX_NOTES = {
    WITHHOLD_3_3: '합계에서 3.3%를 뺀 금액을 지급합니다. 소득세 3%와 지방소득세 0.3%를 따로 10원 단위로 내려서 더합니다.',
    VAT_10: '시공비 · 5자 채움 · 운임 · 추가를 모두 합친 금액에 부가세 10%를 더해 세금계산서로 받습니다.',
  };
  P.NETWORK_MESSAGE = '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.';

  /* ═══════════════ 표기 ═══════════════ */

  P.won = function (v) {
    if (v === null || v === undefined || v === '') return '—';
    var n = Number(v);
    return isFinite(n) ? Math.round(n).toLocaleString('ko-KR') : '—';
  };
  /** 가불을 뺀 실지급액 — 서버의 pay_after_advance 를 그대로 쓰고, 없으면(옛 자료) pay. 돈 셈은 하지 않는다. */
  P.netPay = function (p) {
    return p && p.pay_after_advance != null ? p.pay_after_advance : (p ? p.pay : null);
  };
  /** 자수(서버가 소수 첫째 자리로 줄 때도 있고 문자열일 때도 있다). 보이는 모양만 맞춘다. */
  P.units = function (v) {
    var n = Number(v);
    return isFinite(n) ? n.toFixed(1) : '—';
  };
  /** "2026-11-05" → "11/05". */
  P.shortDay = function (day) {
    var m = /^\d{4}-(\d{2})-(\d{2})/.exec(String(day || ''));
    return m ? m[1] + '/' + m[2] : String(day || '');
  };
  /** 요일 한 글자 — 날짜 글자만 보고 센다(돈 셈 아님). */
  P.weekday = function (day) {
    var d = new Date(String(day || '') + 'T00:00:00');
    return isNaN(d.getTime()) ? '' : '일월화수목금토'.charAt(d.getDay());
  };
  P.monthOk = function (m) { return /^\d{4}-(0[1-9]|1[0-2])$/.test(String(m || '')); };
  /** 처음 보여 줄 달 — 지난달(시안과 같다). 브라우저 시계 기준이라 화면 기본값일 뿐이다. */
  P.defaultMonth = function () {
    var d = new Date();
    d.setDate(1);
    d.setMonth(d.getMonth() - 1);
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
  };
  /** 달 안의 날 수(날짜 고르기 칸용). */
  P.daysInMonth = function (month) {
    var y = parseInt(month.slice(0, 4), 10), m = parseInt(month.slice(5, 7), 10);
    return new Date(y, m, 0).getDate();
  };
  /** 숫자 칸 글자 → 정수. 빈칸은 null, 숫자가 아니면 NaN. 쉼표 · 공백 · "원" 은 무시한다. */
  P.parseWon = function (text) {
    var t = String(text == null ? '' : text).replace(/[\s,원]/g, '');
    if (!t) return null;
    if (!/^\d+$/.test(t)) return NaN;
    return parseInt(t, 10);
  };

  /* ═══════════════ DOM ═══════════════ */

  /** 요소 하나. text 는 textContent 로만 들어간다. */
  P.el = function (tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  };
  P.hide = function (node, hidden) { if (node) node.hidden = !!hidden; };
  /** 주문 번호 링크 — 같은 탭에서 ERP 주문 화면으로 간다(저장하면 이 정산 화면으로 돌아온다). */
  P.orderLink = function (id, cls, text) {
    var a = P.el('a', (cls ? cls + ' ' : '') + 's-ip-oidlink', text || '#' + id);
    a.href = '/edit/' + encodeURIComponent(id) + '?open=erp-order';
    a.title = '주문 화면 열기';
    return a;
  };
  /** 알약 표시. tone: ok · warn · bad · info · vio · org · asv. */
  P.chip = function (text, tone, title) {
    var c = P.el('span', 's-ip-chip s-ip-chip--' + (tone || 'info'), text);
    if (title) c.title = title;
    return c;
  };
  /** 자식을 한꺼번에 붙인다(문자열은 글자 노드로). */
  P.add = function (parent) {
    for (var i = 1; i < arguments.length; i += 1) {
      var kid = arguments[i];
      if (kid === null || kid === undefined || kid === false) continue;
      parent.appendChild(typeof kid === 'object' ? kid : document.createTextNode(String(kid)));
    }
    return parent;
  };
  /** 서버가 준 하루 현장 목록 → 글자(글자 · 객체 둘 다 견딘다). */
  P.sitesText = function (sites) {
    return (sites || []).map(function (s) {
      if (s && typeof s === 'object') return String(s.address || s.name || s.label || s.order_id || '');
      return String(s);
    }).filter(Boolean).join(' · ');
  };

  /* ═══════════════ fetch ═══════════════ */

  function failure(res, body) {
    if (body && (body.error || body.message)) return String(body.error || body.message);
    if (res && res.status === 403) return '회계팀과 관리자만 볼 수 있습니다.';
    return '불러오지 못했습니다. 잠시 뒤 다시 해 주세요.';
  }

  /**
   * JSON 요청 한 번. 성공이면 body, 아니면 `err.status` · `err.body` 를 단 Error 를 던진다.
   * 네트워크 실패도 Error 로 바꿔 던진다 — 부르는 쪽은 try/catch 하나로 받는다.
   */
  P.request = async function (method, url, payload) {
    var opts = { method: method, credentials: 'same-origin', headers: { Accept: 'application/json' } };
    if (payload !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(payload);
    }
    var res;
    try {
      res = await fetch(url, opts);
    } catch (networkError) {
      var netErr = new Error(P.NETWORK_MESSAGE);
      netErr.status = 0;
      throw netErr;
    }
    var body = null;
    try {
      body = await res.json();
    } catch (parseError) {
      body = null;
    }
    if (!res.ok || !body || body.success !== true) {
      var err = new Error(failure(res, body));
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  };

  /* ═══════════════ 입력 칸 · 작은 입력 창(② 추가 금액 · 고치기 · 확인 필요가 같이 쓴다) ═══════════════ */

  /** 입력 칸. type: 'num'(숫자 글자 — 치는 동안 1000 단위 쉼표, installer-pay-num.js) · 'text' · 'date'. plain 이면 쉼표 없이(주문 번호). */
  P.input = function (type, value, ph, plain) {
    var i = P.el('input', 's-ip-in s-ip-in--' + type);
    i.type = type === 'num' ? 'text' : type;
    if (type === 'num') i.inputMode = 'numeric';
    i.value = value == null ? '' : String(value);
    if (type === 'num' && !plain && P.numBind) P.numBind(i);
    if (ph) i.placeholder = ph;
    return i;
  };
  /** 여러 줄 글 칸(까닭 · 메모). */
  P.textarea = function (value, ph) {
    var t = P.el('textarea', 's-ip-in s-ip-in--area');
    t.rows = 3;
    t.value = value == null ? '' : String(value);
    if (ph) t.placeholder = ph;
    return t;
  };
  var fieldSeq = 0;
  /**
   * 입력 칸 하나(시안 .field) — 이름표가 칸 위에, 그 아래 칸 + 단위. 통째로 숨길 수 있게 한 덩어리로 돌려준다.
   * 칸이 input · select · textarea 면 이름표를 눌러도 그 칸으로 간다(for).
   */
  P.field = function (label, node, unit) {
    var form = /^(INPUT|SELECT|TEXTAREA)$/.test(node.tagName);
    var lb = P.el(form ? 'label' : 'div', 's-ip-fld-lb', label);
    if (form) {
      if (!node.id) { fieldSeq += 1; node.id = 'foms-settle-ip-f' + fieldSeq; }
      lb.htmlFor = node.id;
    }
    var row = P.add(P.el('div', 's-ip-fld-row'), node, unit ? P.el('span', 's-ip-unit', unit) : null);
    return P.add(P.el('div', 's-ip-fld'), lb, row);
  };
  /** 칸 아래 작은 설명. need 면 빨간 글(막힌 까닭). */
  P.fieldHelp = function (text, need) { return P.el('p', 's-ip-fld-help' + (need ? ' is-need' : ''), text || ''); };
  /** 소수 글자 → 보낼 글자. 빈칸은 null, 숫자가 아니면 NaN(셈은 서버가 한다). */
  P.parseNum = function (text) {
    var t = String(text == null ? '' : text).replace(/[\s,]/g, '');
    if (!t) return null;
    return /^\d+(\.\d+)?$/.test(t) ? t : NaN;
  };
  /** 고칠 수 있나 — 마감한 달과 일 마감한 날은 못 고친다. day 를 안 주면 지금 보는 날, null 이면 달만 본다(가불). */
  P.canWrite = function (ctx, day) {
    var d = ctx.state.data, at = day === undefined && ctx.state.mode === 'day' ? ctx.state.day : day;
    return !!(d && !d.closed && !(at && (d.day_closes || {})[at]));
  };

  /** 창 위 현장 상자(시안 .ctx). sub = 글 · 또는 줄 목록(줄은 글이나 { b: 굵은 앞글, t: 뒷글 }). */
  function fillContext(box, sub) {
    box.textContent = '';
    [].concat(sub || []).forEach(function (s) {
      if (!s) return;
      var row = P.el('div', 's-ip-dctx-line');
      if (typeof s === 'object') P.add(row, P.el('b', '', s.b || ''), s.t || '');
      else row.textContent = String(s);
      box.appendChild(row);
    });
    box.hidden = !box.childNodes.length;
  }

  /**
   * 작은 입력 창 하나(루트 안 `data-settlement-ip-dbackdrop`). o = { title, sub, build(body), okText, altText, onOk, onAlt, onInput, check }.
   * onOk · onAlt 는 async — 틀린 값이면 한글 안내를 단 Error 를 던진다(창에 그대로 보인다). 성공하면 창을 닫고 달 화면을 다시 읽는다.
   * onInput 은 창 안 칸이 바뀔 때마다 불린다(미리 보기). check 가 글을 돌려주면 [저장](ok)을 막는다 — [대신](alt)은 막지 않는다.
   * 저장하는 동안(busy)은 두 단추를 다 막아 두 번 눌러도 한 번만 보낸다.
   * 단추 · 키 연결은 on* 속성에 덮어 써서 여러 번 열어도 리스너가 쌓이지 않는다.
   */
  P.openDialog = function (ctx, o) {
    var bd = ctx.root.querySelector('[data-settlement-ip-dbackdrop]');
    if (!bd) return;
    var q = function (k) { return bd.querySelector('[data-settlement-ip-d' + k + ']'); };
    var body = q('body'), msg = q('msg'), ok = q('ok'), alt = q('alt'), busy = false;
    q('title').textContent = o.title || '';
    fillContext(q('sub'), o.sub);
    body.textContent = '';
    o.build(body);
    ok.textContent = o.okText || '저장';
    alt.textContent = o.altText || '';
    alt.hidden = !o.altText;
    function say(text, bad) { msg.textContent = text || ''; msg.classList.toggle('is-bad', !!bad); }
    function blocked() { return o.check ? o.check() : ''; }
    function gate() { ok.disabled = busy || !!blocked(); }
    function onKey(e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } }
    function close() { bd.hidden = true; document.removeEventListener('keydown', onKey, true); }
    async function run(fn, gated) {
      if (busy || !fn || (gated && blocked())) return;
      busy = true; ok.disabled = true; alt.disabled = true; say('저장하는 중입니다…');
      try {
        await fn();
        close();
        await ctx.reload();
      } catch (err) {
        say(err.message, true);
      } finally {
        busy = false; alt.disabled = false; gate();
      }
    }
    ok.onclick = function () { run(o.onOk, true); };
    alt.onclick = function () { run(o.onAlt, false); };
    q('cancel').onclick = close;
    q('close').onclick = close;
    bd.onmousedown = function (e) { if (e.target === bd) close(); };
    bd.oninput = bd.onchange = function () { if (o.onInput) o.onInput(); gate(); };
    say('');
    if (o.onInput) o.onInput();
    gate();
    bd.hidden = false;
    document.addEventListener('keydown', onKey, true);
    var first = body.querySelector('input:not([type="radio"]):not([type="checkbox"]), select, textarea');
    if (first) first.focus();
  };

  /** 까닭만 받는 창. run(까닭) 이 서버에 보낸다. */
  P.askReason = function (ctx, o) {
    var box;
    P.openDialog(ctx, {
      title: o.title, sub: o.sub, okText: o.okText,
      check: function () { return box && !box.value.trim() ? '까닭을 적어 주세요.' : ''; },   // 까닭을 쓰기 전엔 확인 단추가 꺼져 있다
      build: function (body) {
        if (o.line) body.appendChild(P.el('p', 's-ip-hint', o.line));
        box = P.textarea('', '까닭');
        body.appendChild(P.field('까닭 (꼭 적어 주세요)', box));
      },
      onOk: function () {
        var r = box.value.trim();
        if (!r) throw new Error('까닭을 적어 주세요.');
        return o.run(r);
      },
    });
  };

  P.core = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
