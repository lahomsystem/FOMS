/* 도면 작업실 "요청 · 알림" 서랍 — '시공일 지남' 줄(사장님 12-23 "확인 하면 없어지게 해")과 도면을 보낸 AS 줄의 [확인].
 * 누른 사람의 서랍에서만 빠진다(AS 줄은 '끝남' 칩으로 옮긴다). 그사이 고쳐 달라는 요청이 온 AS 면 서버가 409 로 거절하고, 목록을 다시 받아 온다. 주문 · 요청 기록은 그대로이고, 같은 주문에 새 요청이 오면 새 줄로 다시 뜬다. */
(function () {
  'use strict';
  if (typeof window === 'undefined' || window.__FOMS_REQUEST_DRAWER_DISMISS_BOUND) return;
  window.__FOMS_REQUEST_DRAWER_DISMISS_BOUND = true;

  async function dismiss(btn) {
    var A = window.FOMSRequestDrawer, W = window.FOMSNotificationWrite, id = btn.getAttribute('data-dwrd-dismiss');
    var root = btn.closest('[data-dwrd-root]');
    var it = A && A.items().filter(function (x) { return String(x.id) === id; })[0];
    if (!it || !root || btn.disabled) return;
    btn.disabled = true;
    var opts = { method: 'POST', credentials: 'same-origin', body: JSON.stringify({ note_ids: it.note_ids || [it.id] }),
      headers: { 'Content-Type': 'application/json', 'X-FOMS-Notification-Write': '1' } };
    try {
      var url = root.getAttribute('data-dwrd-url') + '/dismiss';
      var res = await (W && typeof W.fetch === 'function' ? W.fetch(url, opts) : fetch(url, opts));
      var data = await res.json();
      if (res.status === 409 && data && data.error) {
        window.alert(data.error);
        await A.reload('dismiss');
        btn.disabled = false;
        return;
      }
      if (!data || !data.success) throw new Error((data && data.error) || '');
      await A.reload('dismiss');
    } catch (err) {
      btn.disabled = false;
      window.alert('확인하지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    }
  }

  document.addEventListener('click', function (e) {
    var btn = e.target && e.target.closest ? e.target.closest('[data-dwrd-dismiss]') : null;
    if (btn) dismiss(btn);
  });
})();
