/**
 * 출고 화면에서 한 사람이 같은 주문을 이어서 저장할 때 제 저장끼리 부딪쳐 409 가 나지 않게 한다. 저장하는 스크립트들이 함께 부른다.
 * 서버는 저장할 때마다 주문의 판 번호를 하나씩 올리고, 화면이 옛 번호를 보내면 409 로 거절한다. 그래서
 * - line: 같은 주문의 앞 저장이 끝난 뒤에 다음 저장을 보낸다(번호는 보낼 때 읽는다).
 * - saved: 번호 없이 보낸 저장(현장주소 덧글 · 시간 · AS 내용)의 답으로 화면의 번호를 올린다. 화면의 번호가 저장 바로 앞
 *   번호(base_version)와 같을 때만 올린다. 다르면 그사이 남이 저장한 것이니 그대로 두어 다음 저장이 409 로 막히게 한다.
 * - forget: 저장할 때와 답이 왔을 때, 셸이 5분 동안 기억하는 출고 화면을 버린다. 안 버리면 다른 날에 다녀왔을 때 저장하기 전의 값과 번호가 나온다.
 */
(function () {
  'use strict';
  if (window.FomsShipSaves) return;

  var lines = {}; // 주문마다 { tail: 마지막 저장이 끝나는 때, workers: 아직 안 끝난 시공자 저장 수 }

  /**
   * @param {string} id 주문 번호
   * @param {function(boolean): Promise} send 보내는 일. 참을 받으면 새 번호가 아니라 고를 때의 번호로 보내야 한다.
   * @param {boolean} [workers] 시공자 저장. 앞 시공자 저장이 끝나기 전에 고른 것은 화면의 이름이 아직 옛것이었다. 새 번호로 보내면
   *   방금 넣은 이름을 지우니, 고를 때의 번호로 보내 409 로 막히고 화면을 다시 받게 한다.
   */
  function line(id, send, workers) {
    forget(); // 답이 오기 전에 다른 날로 가도 지금 화면의 옛 사본이 남지 않게
    var mine = lines[id] || (lines[id] = { tail: null, workers: 0 });
    var before = mine.tail;
    var early = !!workers && mine.workers > 0;
    var sent = before ? before.then(function () { return send(early); }) : send(early);
    if (workers) mine.workers += 1;
    var tail = Promise.all([before, sent.catch(function () {})]).then(function () {
      if (workers) mine.workers -= 1;
      if (mine.tail === tail) delete lines[id];
    });
    mine.tail = tail;
    return sent;
  }

  function forget() {
    var shell = window.FOMS_ERP_SHELL;
    if (!shell || typeof shell.invalidateFragmentCache !== 'function') return;
    var urls = [window.location.href, '/erp/shipment'];
    document.querySelectorAll('.erp-dashboard-shipment a[href]').forEach(function (a) {
      if (a.pathname === '/erp/shipment') urls.push(a.href);
    });
    urls.forEach(function (url) { shell.invalidateFragmentCache(url); });
  }

  /** @param {boolean} [workers] 시공자를 보낸 저장. 이름판 칸은 이름이 아직 옛것이라 번호도 그대로 두고, 다른 저장이 올리지 못하게 표시한다. */
  function saved(id, data, workers) {
    forget();
    var d = data || {};
    if (d.version == null || d.base_version == null) return;
    document.querySelectorAll('[data-order-id="' + id + '"][data-version="' + d.base_version + '"]').forEach(function (el) {
      if (workers && (el.matches('[data-ship-worker-cell], [data-items]') || el.querySelector('[data-ship-worker-cell]'))) { el.setAttribute('data-names-old', ''); return; }
      el.setAttribute('data-version', String(d.version));
    });
  }

  window.FomsShipSaves = { line: line, saved: saved, forget: forget };
})();
