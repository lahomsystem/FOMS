/**
 * 정산 대시보드 · 탭 "설치 시공비" — 설정 화면 열고 닫기 · 불러오기 · 저장 · 저장하지 않은 내용 표시.
 *
 * 설정은 창이 아니라 탭 안의 화면이다(시안 1201~1283). P.openSettings(ctx) 가 화면을 보이고 root 에 'is-ip-settings' 를 단다
 * (CSS 가 달 화면을 가린다). P.closeSettings(ctx) 는 저장하지 않은 것이 있으면 먼저 묻고, 돌아가면 true 를 낸다.
 * 칸 그리기와 모으기는 installer-pay-settings-rules.js · installer-pay-settings-extra.js. 여기서는 화면과 서버 주고받기만 한다.
 * 저장은 PUT /api/installer-pay/settings — base_version 이 어긋나면 서버가 409 와 한글 안내를 주고, 최신 설정을 다시 읽는다.
 * 저장이 되면 달 화면도 다시 불러온다(단가가 바뀌면 금액이 달라진다).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var LEAVE_ASK = '저장하지 않은 내용이 있습니다. 저장하지 않고 돌아갈까요?';

  function nodes(ctx) {
    var r = ctx.root, q = function (sel) { return r.querySelector(sel); };
    return {
      open: q('[data-settlement-ip-settings-open]'), view: q('[data-settlement-ip-settings-view]'),
      body: q('[data-settlement-ip-settings-body]'), msg: q('[data-settlement-ip-settings-msg]'),
      back: q('[data-settlement-ip-settings-back]'), dirty: q('[data-settlement-ip-settings-dirty]'),
      title: q('#foms-settle-ip-settings-title'),
    };
  }

  P.bindSettings = function (ctx) {
    var n = nodes(ctx), loaded = null, busy = false, dirty = false;
    if (!n.view || !n.body || !n.back) return;

    function say(text, bad) {
      n.msg.textContent = text || '';
      n.msg.hidden = !text;
      n.msg.classList.toggle('is-bad', !!bad);
    }
    function tell(text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }
    function setDirty(on) {
      dirty = !!on;
      if (n.dirty) n.dirty.hidden = !dirty;
    }
    function isOpen() { return !n.view.hidden; }
    function saveButtons(disabled) {
      n.body.querySelectorAll('[data-ip-save]').forEach(function (b) { b.disabled = disabled; });
    }

    async function load(keepMsg) {
      if (!keepMsg) say('불러오는 중입니다…');
      n.body.textContent = '';
      loaded = null;
      setDirty(false);
      try {
        var res = await P.request('GET', ctx.urls.settings);
        if (!isOpen()) return;
        loaded = res.data;
        P.ipAccounts = loaded.accounts || [];   // 기사님 줄 '로그인 계정' 칸(시공팀 계정만)
        P.buildSettingsForm(ctx, n.body, loaded.settings || {}, ctx.state.names || []);
        if (!keepMsg) say('');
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
        tell(err.message);
        return;
      }
      busy = true;
      saveButtons(true);
      say('저장하는 중입니다…');
      try {
        var res = await P.request('PUT', ctx.urls.settings, { base_version: loaded.version, settings: payload });
        var y = window.scrollY;
        loaded = res.data;
        P.buildSettingsForm(ctx, n.body, loaded.settings || {}, ctx.state.names || []);
        window.scrollTo(0, y);
        setDirty(false);
        say('저장했습니다. 금액을 새로 셉니다.');
        tell('설정을 저장했습니다.');
        if (typeof ctx.reload === 'function') await ctx.reload();
      } catch (err) {
        if (err.status === 409) {
          var text = err.message + ' 최신 설정을 다시 불러왔으니, 고친 것을 다시 넣어 주세요.';
          await load(true);
          say(text, true);
          tell(text);
        } else {
          say(err.message, true);
          tell(err.message);
        }
      } finally {
        busy = false;
        saveButtons(false);
      }
    }

    function open() {
      if (isOpen()) { if (n.title) n.title.focus(); return; }
      if (ctx.state.ipOpen && typeof P.hideIssues === 'function') P.hideIssues(ctx);
      if (ctx.state.panelKey && typeof P.closePanel === 'function') P.closePanel(ctx);
      n.view.hidden = false;
      ctx.root.classList.add('is-ip-settings');
      if (n.open) n.open.setAttribute('aria-pressed', 'true');
      if (n.title) n.title.focus();
      load(false);
    }
    function close(force) {
      if (!isOpen()) return true;
      if (dirty && !force && !window.confirm(LEAVE_ASK)) return false;
      n.view.hidden = true;
      ctx.root.classList.remove('is-ip-settings');
      if (n.open) { n.open.setAttribute('aria-pressed', 'false'); n.open.focus(); }
      n.body.textContent = '';
      loaded = null;
      setDirty(false);
      say('');
      return true;
    }
    ctx.ipSettings = { open: open, close: close, isOpen: isOpen };

    if (n.open) n.open.addEventListener('click', open);
    n.back.addEventListener('click', function () { close(false); });
    n.body.addEventListener('click', function (e) {
      if (e.target.closest('[data-ip-save]')) { save(); return; }
      if (e.target.closest('[data-ip-edit]')) setDirty(true);
    });
    var touched = function (e) { if (loaded && !e.target.closest('[data-ip-calc]')) setDirty(true); };
    n.body.addEventListener('input', touched);
    n.body.addEventListener('change', touched);
    window.addEventListener('beforeunload', function (e) {
      if (!isOpen() || !dirty) return;
      e.preventDefault();
      e.returnValue = '';
    });
  };

  /** 설정 화면 열기(톱니 · 확인 필요의 "지급 방식 정하기"가 부른다). */
  P.openSettings = function (ctx) { if (ctx && ctx.ipSettings) ctx.ipSettings.open(); };
  /** 설정 화면 닫기. 저장하지 않은 것이 있으면 묻고, 그대로 머물면 false. force 면 묻지 않는다. */
  P.closeSettings = function (ctx, force) { return ctx && ctx.ipSettings ? ctx.ipSettings.close(!!force) : true; };

  P.settings = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
