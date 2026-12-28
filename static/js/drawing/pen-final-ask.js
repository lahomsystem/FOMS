/**
 * 펜으로 적어 저장한 최종 도면이 빠지는 전달이면 한 번 묻는다(2026-12-28 주문 6669, 서버 foms/services/orders/final_pen_guard.py).
 * 고객컨펌 단계의 작업실 전달 창 · 마법사 [저장] 창 · 태블릿 '시트 전달'이 같이 쓴다. 생산 · 시공 단계는 drawing-fix-send.js 가 묻는다.
 */
(function () {
  'use strict';

  if (window.FomsPenFinal) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만

  /** post(body) 로 보낸다. 서버가 되물으면 그 글로 묻고, 보내겠다고 하면 물어본 도면 열쇠를 실어 다시 보낸다.
      그만두면 {success: false, cancelled: true}. */
  function send(post, body) {
    return post(body).then(function (data) {
      var info = (data && data.data) || {};
      if (!data || data.success === true || info.code !== 'PEN_FINAL_LOST') { return data; }
      if (!window.confirm(info.warnings.map(function (w) { return w.text; }).join('\n') + '\n\n그래도 보낼까요?')) {
        return { success: false, cancelled: true, message: '' };
      }
      var idents = info.warnings.map(function (w) { return w.ident; });
      return post(Object.assign({}, body, { ack_worked: (body.ack_worked || []).concat(idents) }));
    });
  }

  window.FomsPenFinal = { send: send };
})();
