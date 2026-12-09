/**
 * 정산 대시보드 · 탭 "설치 시공비" — 공용 조각(표기 · DOM · fetch) (설계서 §5.4 · 1-E).
 *
 * 이 탭의 스크립트는 5개로 나뉜다(파일당 300줄 래칫 — tests/harness/test_file_size_ratchet.py):
 *   installer-pay-core.js            표기 · DOM 만들기 · fetch 도우미(이 파일)
 *   installer-pay-settings-rules.js  설정 창의 칸(단가 · 추가 · AS · 운임 · 분류 규칙 · 기사님)
 *   installer-pay-settings.js        설정 창 열기 · 닫기 · 불러오기 · 저장
 *   installer-pay-detail.js          오른쪽 내역 창(날짜 · 제품별) · 다음 사람 · 바깥 클릭 · Esc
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

  P.TAX_LABELS = { WITHHOLD_3_3: '3.3% 떼고 지급', VAT_10: '세금계산서', NONE: '세금 없이 지급', UNSET: '지급 방식 정하지 않음' };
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

  P.core = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
