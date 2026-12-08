/**
 * 새 승인 대기 화면 — ⑥ 규칙 잇기 · 다시 보기 카드의 물음 · 고르기 단추(설계 글 docs/specs/2026-11-29-brain-card-polish_SPEC.md
 * 2단계 1 · 3 · 4 · 3단계 4 · 6절). 있는 카드 상자(ds-inbox-card.js) 안 줄만 만든다.
 *
 * - 연결 카드: 물음 "「시작」을 어디에 이을까요?" · [「끝」에 잇기](승인) · [「고를 곳」에 잇기](서버가 준 choices — 둘까지) ·
 *   [둘 다 잇기](고를 곳이 하나일 때만 — 누르면 '언제 어느 쪽인지' 한 줄 칸, 비워도 된다) · [거절](한 줄 칸) · [나중에].
 * - 다시 보기 카드: 물음 "「시작」이 「끝」에 걸리는 게 맞아요?" · [맞아요 — 그대로 둬요] · [「고를 곳」로 옮기기] ·
 *   [틀려요 — 빼기](까닭 한 줄을 꼭) · [나중에].
 * - 끝 이름이 적힌 단추를 누르는 것이 확인이다(등급 B 확인 칸 없음). 보내기는 ds-inbox-act.js 가 POST …/<번호>/pick 으로 한다
 *   (body 는 여기 bodyOf).
 * 글은 textContent 만 · 인라인 스타일 없음. FOMS_DS_INBOX_LINKPICK = { question, actions, bodyOf, josa }.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var review = window.FOMS_BRAIN_REVIEW;
  var kit = window.FOMS_DS_INBOX_KIT;
  if (!dom || !review || !kit) return;
  var el = dom.el;
  var WHEN_HEAD = '어떤 경우에 어느 쪽이 해당하는지 한 줄로 적어 주세요. 비워 두어도 됩니다.';

  var DIGIT_FINAL = [21, 8, 0, 16, 0, 0, 1, 8, 8, 0];   // 영 일 이 삼 사 오 육 칠 팔 구 의 받침(영=ㅇ 21 · 일 · 칠 · 팔=ㄹ 8)

  /** 끝 글자 받침 — 없으면 0, ㄹ 은 8, 한글 · 숫자가 아니면 -1. 따옴표 · 물결 같은 글자가 아닌 끝은 건너뛴다. */
  function final(word) {
    var text = String(word || '').replace(/[^0-9A-Za-z가-힣]+$/, '');
    var code = text.charCodeAt(text.length - 1);
    if (code >= 0x30 && code <= 0x39) return DIGIT_FINAL[code - 0x30];
    return code >= 0xAC00 && code <= 0xD7A3 ? (code - 0xAC00) % 28 : -1;
  }

  /** 조사 — kind 'eul'(을/를) · 'i'(이/가) · 'wa'(과/와) · 'ro'(으로/로). */
  function josa(word, kind) {
    var f = final(word);
    if (kind === 'ro') return f > 0 && f !== 8 ? '으로' : '로';
    var pair = kind === 'i' ? ['이', '가'] : kind === 'wa' ? ['과', '와'] : ['을', '를'];
    return f > 0 ? pair[0] : pair[1];
  }

  function ends(prop) {
    var link = prop.link || {};
    return { from: String(link.from_label || link.from || ''), to: String(link.to_label || link.to || '') };
  }

  /** 물음 한 줄(③ 카드 "어느 쪽이 맞아요?" 와 같은 꼴). */
  function question(prop) {
    var e = ends(prop);
    var ask = "'" + e.from + "'" + josa(e.from, 'eul') + " '" + e.to + "'" + josa(e.to, 'wa');
    if (prop.action !== kit.RECHECK && prop.link && prop.link.question) return el('p', { cls: 'f-h6', text: prop.link.question });  // 종류 뜻이 드러나는 물음
    var text = ask + (prop.action === kit.RECHECK ? ' 연결한 것이 맞습니까?' : ' 연결할까요?');
    return el('p', { cls: 'f-h6', text: text });
  }

  function pickButton(text, pick, to, cls, icon) {
    var b = kit.button(text, 'pick', cls, icon);
    b.setAttribute('data-pick', pick);
    if (to) b.setAttribute('data-pick-to', to);
    return b;
  }

  /** '둘 다 잇기' 한 줄 칸(처음엔 숨김). */
  function bothBox(prop, choice) {
    var id = 'fb-when-' + prop.id;
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-pick-both-box': '1' } });
    box.hidden = true;
    box.appendChild(el('label', { cls: 'f-h6', text: WHEN_HEAD, attrs: { 'for': id } }));
    var input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-pick-when': '1' } });
    box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, pickButton('둘 다 연결', 'both', choice.key, 'f-btn-primary')] }));
    return box;
  }

  /** 단추 줄 + (둘 다 한 줄 칸) + 거절 · 빼기 한 줄 칸. */
  function actions(prop, c) {
    var e = ends(prop);
    var choices = (prop.choices || []).slice(0, 2);
    var recheck = prop.action === kit.RECHECK;
    var ok = review.actionsFor(prop, false).apply;
    var bar = el('div', { cls: 'f-actions fb-pick' });
    if (recheck) {
      bar.appendChild(pickButton('연결 유지', 'keep', null, 'f-btn-primary', 'tick'));
      choices.forEach(function (ch) {
        bar.appendChild(pickButton("'" + ch.label + "'" + josa(ch.label, 'ro') + ' 연결 대상 변경', 'other', ch.key, ''));
      });
      bar.appendChild(kit.button('연결 해제', 'reject', 'f-btn-minimal', 'cross'));
    } else {
      if (ok) bar.appendChild(pickButton("'" + e.to + "'" + josa(e.to, 'wa') + ' 연결', 'this', null, 'f-btn-primary', 'tick'));
      choices.forEach(function (ch) { bar.appendChild(pickButton("'" + ch.label + "'" + josa(ch.label, 'wa') + ' 연결', 'other', ch.key, '')); });
      if (ok && choices.length === 1) bar.appendChild(kit.button('둘 다 연결', 'pick-both', ''));
      bar.appendChild(kit.button(review.actionLabel(c.actions, 'reject'), 'reject', 'f-btn-minimal', 'cross'));
    }
    bar.appendChild(kit.button('보류', 'later', 'f-btn-minimal', 'time'));
    var hint = !recheck && choices.length ? [el('p', { cls: 'f-small f-muted', text: '어느 것과 이을까요? 맞는 것을 하나 누르세요. 다 아니면 [' +
      review.actionLabel(c.actions, 'reject') + ']를 누르세요.' })] : [];
    var wrap = el('div', { cls: 'f-col', children: hint.concat([bar]) });
    if (!recheck && ok && choices.length === 1) wrap.appendChild(bothBox(prop, choices[0]));
    var cardKit = window.FOMS_DS_INBOX_CARD;
    if (cardKit) wrap.appendChild(cardKit.rejectBox(c, prop));
    return wrap;
  }

  /** 보낼 본문 — pick · 고른 끝 · (둘 다 한 줄) · (까닭 한 줄) · 기준 판 · (잰 시간 — 1ms 이상일 때만). */
  function bodyOf(prop, pick, opts) {
    var o = opts || {};
    var body = { pick: pick, base_version: prop.base_version === undefined ? null : prop.base_version };
    if (o.to) body.to = o.to;
    if (o.when) body.when = o.when;
    if (o.note) body.note = o.note;
    var ms = Math.round(Number(o.viewMs) || 0);
    if (ms >= 1) body.view_ms = ms;
    return body;
  }

  window.FOMS_DS_INBOX_LINKPICK = { question: question, actions: actions, bodyOf: bodyOf, josa: josa };
})();
