/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 창 열고 닫기 · 불러오기 · 저장.
 *
 * 칸 그리기와 모으기는 installer-pay-settings-rules.js. 여기서는 창과 서버 주고받기만 한다.
 * 저장은 PUT /api/installer-pay/settings — base_version 이 어긋나면 서버가 409 와 한글 안내를 준다.
 * 저장이 되면 달 화면을 다시 불러온다(단가가 바뀌면 금액이 달라진다).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};

  function nodes(ctx) {
    var r = ctx.root;
    return {
      open: r.querySelector('[data-settlement-ip-settings-open]'),
      backdrop: r.querySelector('[data-settlement-ip-sbackdrop]'),
      body: r.querySelector('[data-settlement-ip-settings-body]'),
      msg: r.querySelector('[data-settlement-ip-settings-msg]'),
      save: r.querySelector('[data-settlement-ip-settings-save]'),
      cancel: r.querySelector('[data-settlement-ip-settings-cancel]'),
      close: r.querySelector('[data-settlement-ip-settings-close]'),
    };
  }

  P.bindSettings = function (ctx) {
    var n = nodes(ctx), loaded = null, busy = false;
    if (!n.open || !n.backdrop || !n.body || !n.save) return;

    function say(text, bad) {
      n.msg.textContent = text || '';
      n.msg.classList.toggle('is-bad', !!bad);
    }
    function isOpen() { return !n.backdrop.hidden; }
    function close() {
      n.backdrop.hidden = true;
      document.removeEventListener('keydown', onKey, true);
      n.open.focus();
    }
    function onKey(e) {
      if (e.key !== 'Escape' || !isOpen()) return;
      e.stopPropagation();
      close();
    }

    async function load() {
      say('불러오는 중입니다…');
      n.body.textContent = '';
      n.save.disabled = true;
      try {
        var res = await P.request('GET', ctx.urls.settings);
        loaded = res.data;
        P.buildSettingsForm(ctx, n.body, loaded.settings || {}, ctx.state.names || []);
        say('');
        n.save.disabled = false;
      } catch (err) {
        say(err.message, true);
      }
    }

    async function save() {
      if (busy || !loaded) return;
      var payload;
      try {
        payload = P.collectSettingsForm(n.body, loaded.settings || {});
      } catch (err) {
        say(err.message, true);
        return;
      }
      busy = true;
      n.save.disabled = true;
      say('저장하는 중입니다…');
      try {
        await P.request('PUT', ctx.urls.settings, { base_version: loaded.version, settings: payload });
        say('저장했습니다. 금액을 새로 셉니다.');
        await ctx.reload();
        close();
      } catch (err) {
        say(err.status === 409 ? err.message + ' 창을 닫았다가 다시 열어 주세요.' : err.message, true);
      } finally {
        busy = false;
        n.save.disabled = false;
      }
    }

    n.open.addEventListener('click', function () {
      n.backdrop.hidden = false;
      document.addEventListener('keydown', onKey, true);
      load();
    });
    [n.close, n.cancel].forEach(function (b) { if (b) b.addEventListener('click', close); });
    n.backdrop.addEventListener('mousedown', function (e) { if (e.target === n.backdrop) close(); });
    n.save.addEventListener('click', save);
  };

  P.settings = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
