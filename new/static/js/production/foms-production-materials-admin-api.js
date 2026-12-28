/* 생산 자재 목록 관리 화면(/erp/production/materials) — 공용 조각: 서버 부르기 · 토스트 · 글 만들기.
 * 설계서 docs/specs/2026-12-17-production-materials_SPEC.md §6 · §11 D, 시안 docs/plans/mockups/2026-12-17-production-materials.html 탭 ④.
 * 서버는 foms/api/production/materials.py({success, data, error}). 쓰기는 CSRF 토큰을 헤더에 싣는다(공용 csrf_bootstrap 의 fetch 도 붙인다).
 * 이 파일이 window.FomsMatAdminApi 를 한 번만 만든다. 뷰(-admin-view.js) · 몸통(-admin.js)이 쓴다. */
(function () {
  'use strict';
  if (window.FomsMatAdminApi) { return; }

  var OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var CATEGORY_LABEL = { BOARD: '판재', EDGE: '엣지', GLASS: '유리·거울', HARDWARE: '철물', ETC: '기타' };
  // 시안 CATC — 종류 색 class(읽기 전용 표에서 종류 알약에 쓴다)
  var CATEGORY_COLOR = { BOARD: 'k-mdf18', EDGE: 'k-add', GLASS: 'k-pb15', HARDWARE: 'k-mdf27', ETC: 'k-etc' };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text != null) { node.textContent = text; }
    return node;
  }

  function safeJsonParse(value, fallback) {
    try { return JSON.parse(value); } catch (e) { return fallback; }
  }

  // 서버 시각(UTC, 'Z' 없는 ISO 글) → 한국 시각 "MM/DD"
  function mdText(iso) {
    if (!iso) { return ''; }
    var t = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z');
    if (isNaN(t)) { return ''; }
    var d = new Date(t + 9 * 3600 * 1000);
    return ('0' + (d.getUTCMonth() + 1)).slice(-2) + '/' + ('0' + d.getUTCDate()).slice(-2);
  }

  // 서버 부르기 — 끊겨도 reject 하지 않고 { ok, status, code, data, message } 로 답한다
  function call(method, url, body) {
    var opts = { method: method, credentials: 'same-origin', headers: { 'Accept': 'application/json' } };
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    if (method !== 'GET' && typeof window.fomsCsrfToken === 'function') { opts.headers['X-CSRFToken'] = window.fomsCsrfToken(); }
    var offline = { ok: false, status: 0, code: '', data: {}, message: OFFLINE };
    try {
      return window.fetch(url, opts).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (json) {
          var okay = !!json && res.ok && json.success === true;
          var info = json && json.data && typeof json.data === 'object' ? json.data : {};
          return {
            ok: okay, status: res.status, code: okay ? '' : String(info.code || ''),
            data: okay ? info : {}, message: okay ? '' : (json && typeof json.error === 'string' && json.error) || '저장하지 못했어요. 잠시 뒤 다시 해 주세요.'
          };
        });
      }).catch(function () { return offline; });
    } catch (err) {
      return Promise.resolve(offline);
    }
  }

  var toastTimer = 0;
  function toast(text) {
    var box = document.getElementById('fpmToast');
    if (!box) { return; }
    box.textContent = text;
    box.classList.add('is-on');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { box.classList.remove('is-on'); }, 2600);
  }

  window.FomsMatAdminApi = {
    el: el, call: call, toast: toast, safeJsonParse: safeJsonParse, mdText: mdText,
    label: function (code) { return CATEGORY_LABEL[code] || code; },
    color: function (code) { return CATEGORY_COLOR[code] || 'k-etc'; }
  };
})();
