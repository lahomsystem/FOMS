/**
 * 정산 대시보드 · 탭 "설치 시공비" — 일 마감(사장님 12-27 "더블체크 완료 되야 당일 마감 · 일 마감 후 시공자들에게 보이게").
 *
 * - 날짜로 볼 때만 보인다. 진행 글은 '체크 n/m줄', 알약은 '12/24 일 마감 전 · 일 마감함', 아래 띠는 막힌 까닭과 [12/24 일 마감].
 * - 두 분씩 모두 체크하고 확인 필요가 없으면 바로 마감한다. 남았으면 같은 단추가 [강제 마감]이 되고, 남은 것을 보여 주며 한 번 묻는다(12-28).
 * - 마감하면 그날은 고칠 수 없고(P.canWrite) 기사님 폰에 그날 금액이 보인다. [일 마감 풀기]로 되돌린다.
 *
 * 쓰는 곳: installer-pay-footbar.js 가 마감 띠를 다 그린 뒤 P.renderDayClose(ctx), 단추는 installer-pay-close.js 가 P.dayCloseAct 로 넘긴다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  function q(ctx, name) { return P.closeQ(ctx, name); }
  function url(ctx) { return P.closeAttr(ctx, 'day-closings-api') || '/api/installer-pay/day-closings'; }

  function renderProgress(ctx, s) {
    var txt = q(ctx, 'progtxt'), bar = q(ctx, 'progbar'), all = s ? Number(s.lines) || 0 : 0, on = s ? Number(s.ticked) || 0 : 0;
    P.hide(txt, !s); P.hide(bar, !s);
    if (txt) txt.textContent = '체크 ' + won(on) + '/' + won(all) + '줄';
    if (!bar) return;
    bar.style.setProperty('--done', String(all ? Math.round(100 * on / all) : 0) + '%');
    bar.setAttribute('aria-label', '체크 진행');
    bar.setAttribute('aria-valuemax', String(all));
    bar.setAttribute('aria-valuenow', String(on));
  }

  function renderBadge(ctx, label, done) {
    var box = q(ctx, 'closebadge');
    if (!box) return;
    box.textContent = '';
    if (!done) { box.appendChild(P.chip(label + ' 일 마감 전', 'warn')); return; }
    var b = el('button', 's-ip-btn s-ip-btn--sm', '일 마감 풀기');
    b.type = 'button';
    b.setAttribute('data-settlement-ip-act', 'reopen-day');
    box.appendChild(add(el('span', 's-ip-closebar'), P.chip([label + (done.forced ? ' 강제 마감함' : ' 일 마감함'), done.by].filter(Boolean).join(' · '), 'ok', done.at || ''), b));
  }

  function footText(s, done) {
    if (done && s && (s.changed || []).length) return '마감한 뒤 내용이 바뀐 기사님: ' + s.changed.join(' · ') + '. 일 마감을 풀고 다시 확인해 주세요.';
    if (done) return '일 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.';
    if (!s) return "시공자와 시공 끝 거르기를 '전체'로 두면 일 마감할 수 있습니다.";
    return (s.blocked || []).join(' ') || '체크가 모두 끝났습니다. 일 마감하면 기사님 폰에 이 날 금액이 보입니다.';
  }

  /** 날짜로 보고 달 마감 전이면 마감 띠를 그날 것으로 바꾼다. 아니면 일 마감 단추만 숨긴다. */
  P.renderDayClose = function (ctx) {
    var st = ctx.state, data = st.data || {}, day = st.mode === 'day' ? st.day : '', btn = q(ctx, 'dayclosebtn');
    var on = !!day && !data.closed, done = on ? (data.day_closes || {})[day] : null, s = data.day_close || null, label = P.shortDay(day);
    P.hide(btn, !on || !!done);
    if (!on) return;
    P.hide(q(ctx, 'closebtn'), true);
    renderProgress(ctx, s);
    renderBadge(ctx, label, done);
    var msg = q(ctx, 'footmsg');
    if (msg) msg.textContent = footText(s, done);
    if (btn) { btn.textContent = label + (s && s.can_force ? ' 강제 마감' : ' 일 마감'); btn.disabled = !s || !(s.can_close || s.can_force); }
  };

  async function send(ctx, b, path, body, text) {
    b.disabled = true;
    try {
      await P.request('POST', url(ctx) + path, body);
      P.closeSay(ctx, '');
      if (P.toast) P.toast(ctx, text);
    } catch (err) {
      P.closeSay(ctx, err.message, true);
    }
    await ctx.reload();
  }

  /** 남은 것을 보여 주고 한 번 물은 뒤 그대로 마감한다. */
  function askForce(ctx, day, s) {
    P.openDialog(ctx, {
      title: P.shortDay(day) + ' 강제 마감', okText: '강제 마감', sub: s.blocked.join(' '),
      build: function (body) { add(body, el('p', 's-ip-hint', '남은 것을 그대로 두고 마감합니다. 기사님 폰에는 지금 금액이 보입니다. 고칠 것이 있으면 [일 마감 풀기]로 풀어 주세요.')); },
      onOk: async function () {
        await P.request('POST', url(ctx), { day: day, force: true });
        P.closeSay(ctx, '');
        if (P.toast) P.toast(ctx, P.shortDay(day) + ' 강제 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.');
      },
    });
  }

  P.dayCloseAct = function (ctx, act, b) {
    var day = ctx.state.day, s = (ctx.state.data || {}).day_close;
    if (!day) return;
    if (act === 'close-day' && s && s.can_force) askForce(ctx, day, s);
    else if (act === 'close-day') send(ctx, b, '', { day: day }, P.shortDay(day) + ' 일 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.');
    else if (act === 'reopen-day') send(ctx, b, '/' + encodeURIComponent(day) + '/reopen', {}, P.shortDay(day) + ' 일 마감을 풀었습니다. 고친 뒤 다시 마감해 주세요.');
  };

  P.dayClose = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
