/**
 * 기사님 폰 '내 시공비'(/erp/my-installer-pay) — 문의 창 · 문의한 줄로 내려가기 · 도면 크게 보기.
 * 시안 C:/tmp/installer-pay-mock/installer-pay-dashboard.html overlay5(문의 창) · screen5(보낸 뒤 '문의함' 상자).
 * 줄의 [이 줄 문의하기] 는 data-ref(서버 line.ref JSON 그대로) · data-what1 · data-what2 · data-reason 을 싣는다.
 * 보내기: POST data-api 에 {month, line_ref, reason, message}. CSRF 는 csrf_bootstrap 이 fetch 를 감싸 싣는다.
 */
(function () {
  'use strict';

  var MSG_PICK = '무엇이 이상한지 하나를 골라 주세요.';
  var MSG_FAIL = '보내지 못했습니다. 잠시 뒤 다시 해 주세요.';

  function safeJsonParse(val, fb) {
    try {
      var s = String(val || '').trim();
      if (!s) return fb;
      var o = JSON.parse(s);
      return (o && typeof o === 'object' && !Array.isArray(o)) ? o : fb;
    } catch (_) {
      return fb;
    }
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }

  function icon(cls) {
    var i = el('i', cls);
    i.setAttribute('aria-hidden', 'true');
    return i;
  }

  /** "2031-05-03 14:02" → "오늘 14:02"(오늘이면) · "5/3 14:02". */
  function stampText(stamp) {
    var t = String(stamp || '');
    if (t.length < 16) return t;
    var now = new Date();
    var today = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0') + '-' + String(now.getDate()).padStart(2, '0');
    if (t.slice(0, 10) === today) return '오늘 ' + t.slice(11, 16);
    return parseInt(t.slice(5, 7), 10) + '/' + parseInt(t.slice(8, 10), 10) + ' ' + t.slice(11, 16);
  }

  function init(root) {
    var sheet = root.querySelector('[data-ip-sheet]');
    if (!sheet) return;
    var what1 = sheet.querySelector('[data-ip-what1]');
    var what2 = sheet.querySelector('[data-ip-what2]');
    var message = sheet.querySelector('[data-ip-message]');
    var error = sheet.querySelector('[data-ip-error]');
    var send = sheet.querySelector('[data-ip-send]');
    var opts = Array.prototype.slice.call(sheet.querySelectorAll('[data-ip-reason]'));
    var current = null;   // 지금 문의 창을 연 단추
    var busy = false;

    function pick(code) {
      opts.forEach(function (b) {
        var on = b.getAttribute('data-ip-reason') === code;
        b.classList.toggle('is-on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
    }

    function picked() {
      var hit = opts.filter(function (b) { return b.classList.contains('is-on'); })[0];
      return hit ? hit.getAttribute('data-ip-reason') : '';
    }

    function showError(text) {
      error.textContent = text || '';
      error.hidden = !text;
    }

    function open(btn) {
      current = btn;
      what1.textContent = btn.getAttribute('data-what1') || '';
      what2.textContent = btn.getAttribute('data-what2') || '';
      what2.hidden = !what2.textContent;
      message.value = '';
      showError('');
      pick(btn.getAttribute('data-reason') || '');
      sheet.hidden = false;
      document.body.classList.add('foms-ip-sheet-open');
    }

    function close() {
      sheet.hidden = true;
      document.body.classList.remove('foms-ip-sheet-open');
      if (current) current.focus();
      current = null;
    }

    /** 보낸 문의의 '문의함' 상자(시안 screen5 .reply .rq) — 날짜 줄 · 달 전체가 같은 모양을 쓴다. */
    function buildReply(inquiry, reasonText) {
      var reply = el('div', 'foms-ip__reply');
      var rq = el('div', 'foms-ip__rq');
      var badge = el('span', 'foms-ip__badge is-check');
      badge.appendChild(icon('far fa-comment-dots'));
      var when = stampText(inquiry && inquiry.created_at);
      badge.appendChild(document.createTextNode('문의함' + (when ? ' · ' + when : '')));
      rq.appendChild(badge);
      var text = ' ' + reasonText + (inquiry && inquiry.message ? ' — "' + inquiry.message + '"' : '');
      rq.appendChild(document.createTextNode(text));
      reply.appendChild(rq);
      return reply;
    }

    /** 달 전체 문의를 보낸 뒤 — 목록 칸에 상자를 더하고, 단추 자리는 '답을 기다립니다' 표시로 바꾼다. */
    function markMonthAsked(btn, inquiry, reasonText) {
      var list = root.querySelector('[data-ip-month-asks]');
      var head = root.querySelector('[data-ip-month-head]');
      if (list) {
        var ln = el('div', 'foms-ip__ln');
        if (inquiry && inquiry.id) ln.setAttribute('data-inq-id', String(inquiry.id));
        ln.appendChild(buildReply(inquiry, reasonText));
        list.insertBefore(ln, list.firstChild);
        list.classList.add('foms-ip__card');
        list.hidden = false;
        if (head) head.hidden = false;
      }
      var wait = el('div', 'foms-ip__reply');
      wait.setAttribute('data-ip-month-wait', '');
      var rq = el('div', 'foms-ip__rq');
      var badge = el('span', 'foms-ip__badge is-check');
      badge.appendChild(icon('far fa-comment-dots'));
      badge.appendChild(document.createTextNode('문의함 · 답을 기다립니다'));
      rq.appendChild(badge);
      wait.appendChild(rq);
      btn.replaceWith(wait);
      if (list && !list.hidden) list.scrollIntoView({ block: 'nearest' });
    }

    /** 보낸 줄의 단추 자리에 '문의함' 상자를 둔다(답을 받은 뒤 '다시 문의하기' 도 같다 — 옛 상자 뒤에 새 상자가 선다). 달 전체 단추는 목록 칸 쪽으로 보낸다. */
    function markAsked(btn, inquiry, reasonText) {
      if (btn.hasAttribute('data-ip-month')) {
        markMonthAsked(btn, inquiry, reasonText);
      } else if (btn.classList.contains('foms-ip__ask')) {
        btn.replaceWith(buildReply(inquiry, reasonText));
      }
    }

    async function submit() {
      if (busy || !current) return;
      var reason = picked();
      if (!reason) { showError(MSG_PICK); return; }
      var payload = {
        month: root.getAttribute('data-month') || '',
        line_ref: safeJsonParse(current.getAttribute('data-ref'), {}),
        reason: reason,
        message: message.value.trim()
      };
      busy = true;
      send.disabled = true;
      showError('');
      try {
        var res = await fetch(root.getAttribute('data-api'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify(payload)
        });
        var data = null;
        try { data = await res.json(); } catch (_) { data = null; }
        if (!res.ok || !data || data.success !== true) {
          showError((data && data.error) ? String(data.error) : MSG_FAIL);
          return;
        }
        var chip = opts.filter(function (b) { return b.getAttribute('data-ip-reason') === reason; })[0];
        var btn = current;
        close();
        markAsked(btn, (data.data && data.data.inquiry) || null, chip ? chip.textContent : '');
      } catch (_) {
        showError(MSG_FAIL);
      } finally {
        busy = false;
        send.disabled = false;
      }
    }

    root.addEventListener('click', function (ev) {
      var btn = ev.target.closest('[data-ip-ask]');
      if (btn && root.contains(btn)) { ev.preventDefault(); open(btn); }
    });
    opts.forEach(function (b) {
      b.addEventListener('click', function () { pick(b.getAttribute('data-ip-reason')); showError(''); });
    });
    send.addEventListener('click', submit);
    sheet.addEventListener('click', function (ev) { if (ev.target === sheet) close(); });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !sheet.hidden) close();
    });
  }

  /** 도면 작은 그림을 누르면 그 주문의 도면을 화면 가득 넘겨 본다. 뷰어가 없으면 링크 그대로 새 창에서 연다. */
  function openDrawing(ev) {
    var link = ev.target.closest('[data-ip-draw]');
    var viewer = window.GlobalImageViewer;
    if (!link || !viewer || typeof viewer.open !== 'function') return;
    ev.preventDefault();
    var links = Array.prototype.slice.call(link.closest('[data-ip-draws]').querySelectorAll('[data-ip-draw]'));
    viewer.open(links.map(function (a) {
      return { view_url: a.getAttribute('href'), download_url: a.getAttribute('href'), filename: a.getAttribute('data-title') || '도면' };
    }), links.indexOf(link));
  }

  /** 알림에서 들어온 문의(?ask=) — 서버가 그 날을 맨 위에 펼쳐 두니 그 줄로 내려간다. */
  function focusAsked(root) {
    var id = root.getAttribute('data-focus-id');
    if (!id) return;
    var num = id.replace(/[^0-9]/g, '');   // 한 줄에 문의가 여럿이면 data-inq-ids 에 번호가 모두 실려 있다
    var line = root.querySelector('[data-inq-id="' + num + '"], [data-inq-ids~="' + num + '"]');
    if (!line) return;
    var day = line.closest('details');
    if (day) day.open = true;
    line.classList.add('is-focus');
    line.scrollIntoView({ block: 'center' });
  }

  function boot() {
    var root = document.querySelector('[data-ip-root]');
    if (!root) return;
    init(root);
    root.addEventListener('click', openDrawing);
    focusAsked(root);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
