/**
 * AS 접수 앞 확인 창 — "이 주문은 아직 시공 완료 처리가 안 됐습니다. 시공 완료로 처리할까요?"(사장님 2026-12-24)
 *
 * 물을 주문인지는 서버가 정한다(GET /api/orders/<id>/as/finish-ask — 시공 단계 · 시공일이 모두 지남 · 지금 닫을 수 있음).
 * 주문 화면 · 시공 탭 · 폰 AS 다시 접수가 접수 요청 바로 앞에서 부른다. [네]면 부른 쪽이 접수 요청에
 * finish_construction: true 를 실어, 서버가 시공 완료와 AS 접수를 한 번에 한다.
 * 창은 <dialog> 이고 부트스트랩 창 안(host)에 붙인다 — 밖에 붙이면 그 창이 초점을 도로 가져간다.
 */
(function () {
  'use strict';

  if (window.FomsAsFinishAsk) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만

  var LINES = ['이 주문은 아직 시공 완료 처리가 안 됐습니다.', '시공 완료로 처리할까요?'];

  function node(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) { el.className = cls; }
    if (text) { el.textContent = text; }
    return el;
  }

  /** 물을 주문인가. 못 읽으면 묻지 않고 지금처럼 AS 만 접수한다. */
  async function needed(orderId) {
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/finish-ask', {
        credentials: 'same-origin', headers: { 'Accept': 'application/json' }
      });
      var data = await res.json();
      return !!(data && data.success === true && data.data && data.data.ask === true);
    } catch (err) {
      console.warn('[as-finish-ask]', err);
      return false;
    }
  }

  function show(host) {
    var dialog = node('dialog', 'foms-as-finish');
    if (typeof dialog.showModal !== 'function') {
      return Promise.resolve(window.confirm(LINES.join('\n')) ? 'yes' : 'no');
    }
    var text = node('div', 'foms-as-finish__text');
    text.id = 'foms-as-finish-text';
    LINES.forEach(function (line) { text.appendChild(node('p', '', line)); });
    dialog.setAttribute('aria-labelledby', text.id);
    var foot = node('div', 'foms-as-finish__foot');
    var yes = node('button', 'foms-as-finish__btn foms-as-finish__btn--yes', '네, 시공 끝났어요');
    var no = node('button', 'foms-as-finish__btn', '아니요, 아직이에요');
    yes.type = 'button';
    no.type = 'button';
    foot.appendChild(yes);
    foot.appendChild(no);
    dialog.appendChild(text);
    dialog.appendChild(foot);
    (host || document.body).appendChild(dialog);
    return new Promise(function (resolve) {
      var answer = 'cancel';   // Esc · 뒤로 가기로 닫으면 접수도 멈춘다
      yes.addEventListener('click', function () { answer = 'yes'; dialog.close(); });
      no.addEventListener('click', function () { answer = 'no'; dialog.close(); });
      // 바깥 부트스트랩 창까지 Esc 로 닫히지 않게 한다.
      dialog.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); } });
      dialog.addEventListener('close', function () {
        dialog.remove();
        resolve(answer);
      });
      dialog.showModal();
      yes.focus();
    });
  }

  window.FomsAsFinishAsk = {
    /**
     * @param {number|string} orderId
     * @param {HTMLElement} [host] 열려 있는 부트스트랩 창
     * @returns {Promise<'yes'|'no'|'cancel'>} 물을 주문이 아니면 'no'
     */
    ask: async function (orderId, host) {
      return (await needed(orderId)) ? show(host) : 'no';
    },
    /** 접수 결과 알림에 붙일 글. [네]가 아니었으면 빈 글. */
    resultNote: function (answer, data) {
      if (answer !== 'yes') { return ''; }
      return data && data.main_flow_closed === true
        ? ' · 시공 완료로 처리했습니다'
        : ' · 시공 완료 처리는 못 했습니다. 주문 상태를 확인해 주세요';
    }
  };
})();
