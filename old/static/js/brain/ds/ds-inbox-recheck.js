/**
 * 새 승인 대기 화면의 '다시 확인' 보기(?tab=recheck — 설계서 2026-11-14-foms-graft 5.4 · 옛 brain-recheck.js 와 같은 흐름 · D103).
 * GET /api/brain/recheck(확인 날이 지났거나 다가오는 지식 · 쓰인 횟수 순 · 내가 결정할 수 있고 볼 수 있는 것만),
 * '아직 맞음' 한 번 = POST /api/brain/recheck/confirm(서버가 확인 날만 바꾸는 제안을 만들어 반영 동작으로 넣는다).
 * 열린 제안이 있는 지식은 승인 대기로 보낸다. 값이 틀리면 지식 카드의 '고칠 말 제안'으로. 폰 폭에서 그대로 쓴다.
 * 사장님에게는 지식 줄 아래 다시 볼 연결 줄(data.links — 연결 수명 설계 글 5절)이 같은 카드 꼴로 붙는다: [그대로 두기] · [닫기]
 * (은퇴 줄은 [닫기] 하나) = POST /api/brain/recheck/link(줄마다 한 번 — 한꺼번에 없음).
 * 글은 textContent 만 · 인라인 스타일 없음 · 전역 듣개는 한 번만(window.__FOMS_DS_RECHECK_BOUND).
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var view = window.FOMS_BRAIN_VIEW;
  var review = window.FOMS_BRAIN_REVIEW;
  var iv = window.FOMS_DS_INBOX_VIEW;
  var kit = window.FOMS_DS_INBOX_KIT;
  if (!dom || !view || !review || !iv || !kit || window.__FOMS_DS_RECHECK_BOUND) return;
  var c = kit.ctx();
  var list = c && c.root.querySelector('[data-ds-recheck]');
  if (!list || !c.urls.recheck) return;
  window.__FOMS_DS_RECHECK_BOUND = true;

  var line = c.root.querySelector('[data-ds-recheck-line]');
  var status = c.root.querySelector('[data-ds-recheck-status]');
  var linkUrl = c.root.getAttribute('data-recheck-link-url') || '';
  var items = {};
  var links = {};
  var LINK_DONE = { keep: '연결을 유지했습니다. 내용이 또 바뀌면 다시 확인 목록에 올립니다.', close: '연결을 해제했습니다. AI가 이 연결을 다시 만들지 않습니다.' };

  function renderRow(item) {
    var li = dom.el('li', { cls: 'f-card f-card-compact f-col fb-recheck' + (item.overdue ? ' is-late' : ''),
                            attrs: { 'data-recheck-key': item.key, 'data-shown-at': Math.round(window.performance.now()) } });
    var href = view.itemHref(c.urls.itemBase, item.key);
    li.appendChild(dom.el('div', { cls: 'f-row f-gap4', children: [kit.typeTag(c, item, null),
      dom.el('a', { cls: 'f-strong', text: item.name, attrs: { href: href } })] }));
    var when = review.recheckWhen(item) + ', 마지막 확인 ' + (item.checked_at || '없음') + ', ' + item.usage_count + '번 사용됨';
    li.appendChild(dom.el('p', { cls: 'f-small' + (item.overdue ? ' fb-late' : ' f-muted'), text: when }));
    if (item.snippet) li.appendChild(dom.el('p', { cls: 'f-small', text: item.snippet }));
    var bar = dom.el('div', { cls: 'f-actions' });
    if (item.open) {
      bar.appendChild(dom.el('a', { cls: 'f-btn', text: '승인 대기 중인 수정 먼저 보기', attrs: { href: iv.addressFor(c.urls.page, '') } }));
    } else {
      var ok = kit.button(review.actionLabel(c.actions, 'recheck'), null, 'f-btn-primary', 'tick');
      ok.setAttribute('data-recheck-ok', '1');
      bar.appendChild(ok);
    }
    bar.appendChild(dom.el('a', { cls: 'f-btn f-btn-minimal', text: '틀린 내용 수정', attrs: { href: href + '#brain-card-propose' } }));
    li.appendChild(bar);
    li.appendChild(kit.statusLine('data-recheck-status'));
    return li;
  }

  function linkId(row) {
    return [row.kind, row.from, row.to].join('|');
  }

  /** 연결 줄 — 첫 줄(시작 → 끝 · 연결 이름) · 까닭 줄 · 이을 때 / 지금 글(글이 바뀐 줄만) · 단추. */
  function renderLink(row) {
    var li = dom.el('li', { cls: 'f-card f-card-compact f-col fb-recheck',
                            attrs: { 'data-recheck-link': linkId(row), 'data-shown-at': Math.round(window.performance.now()) } });
    li.appendChild(dom.el('div', { cls: 'f-row f-gap4', children: [
      dom.el('a', { cls: 'f-strong', text: row.from_name, attrs: { href: view.itemHref(c.urls.itemBase, row.from) } }),
      dom.el('span', { text: view.linkInfo(c.display, row.kind).out + ': ' + row.to_name })] }));
    li.appendChild(dom.el('p', { cls: 'f-small' + (row.close_only ? ' fb-late' : ''), text: row.line }));
    if (row.then || row.now) {
      li.appendChild(dom.el('p', { cls: 'f-small f-muted', text: '연결 당시 내용: ' + row.then }));
      li.appendChild(dom.el('p', { cls: 'f-small', text: '현재 내용: ' + row.now }));
    }
    var bar = dom.el('div', { cls: 'f-actions' });
    if (row.open) {
      bar.appendChild(dom.el('a', { cls: 'f-btn', text: '승인 대기 중인 수정 먼저 보기', attrs: { href: iv.addressFor(c.urls.page, '') } }));
    } else {
      if (!row.close_only) bar.appendChild(dom.el('button', { cls: 'f-btn f-btn-primary', text: '연결 유지',
                                                              attrs: { type: 'button', 'data-link-answer': 'keep' } }));
      bar.appendChild(dom.el('button', { cls: 'f-btn', text: '연결 해제', attrs: { type: 'button', 'data-link-answer': 'close' } }));
    }
    li.appendChild(bar);
    li.appendChild(kit.statusLine('data-recheck-status'));
    return li;
  }

  function setCount(n) {
    Array.prototype.slice.call(document.querySelectorAll('[data-ds-count="recheck"]')).forEach(function (node) {
      node.textContent = String(n);
    });
  }

  async function load() {
    dom.setStatus(status, '불러오는 중…');
    var res = await dom.getJson(c.urls.recheck);
    if (!res.ok) {
      dom.setStatus(status, res.error, 'error');
      return;
    }
    items = {};
    links = {};
    dom.clear(list);
    res.data.items.forEach(function (item) {
      items[item.key] = item;
      list.appendChild(renderRow(item));
    });
    var rows = res.data.links || [];
    rows.forEach(function (row) {
      links[linkId(row)] = row;
      list.appendChild(renderLink(row));
    });
    if (res.data.counts.links && res.data.counts.links.total && !rows.length) {
      list.appendChild(dom.el('li', { cls: 'f-small f-muted', attrs: { 'data-recheck-links-done': '1' },
                                      text: '오늘 확인할 연결은 모두 확인했습니다. 내일 다시 보여 드립니다.' }));
    }
    if (line) line.textContent = res.data.counts.line;
    dom.setStatus(status, '');  // 빈 목록 글은 위 묶음 줄(counts.line)이 이미 말한다
    setCount(res.data.counts.total + rows.length);
  }

  async function confirmRow(row) {
    var item = items[row.getAttribute('data-recheck-key')];
    var button = row.querySelector('[data-recheck-ok]');
    var rowStatus = row.querySelector('[data-recheck-status]');
    if (!item || !button) return;
    button.disabled = true;
    dom.setStatus(rowStatus, '보내는 중…');
    var res = await dom.postJson(c.urls.recheckConfirm, { key: item.key, version: item.version,
      view_ms: review.elapsed(row.getAttribute('data-shown-at'), window.performance.now()) });
    if (!res.ok) {
      button.disabled = false;
      dom.setStatus(rowStatus, res.error, 'error');
      return;
    }
    dom.setStatus(rowStatus, res.data.message);
    row.classList.add('is-done');
    window.setTimeout(load, 600);
  }

  /** 연결 줄 하나 정하기 — 화면 판이 지금 판과 다르면(다른 사람이 먼저 정함) 알리고 목록을 다시 불러온다. */
  async function answerLink(row, answer) {
    var link = links[row.getAttribute('data-recheck-link')];
    var buttons = Array.prototype.slice.call(row.querySelectorAll('[data-link-answer]'));
    var rowStatus = row.querySelector('[data-recheck-status]');
    if (!link || !linkUrl) return;
    buttons.forEach(function (b) { b.disabled = true; });
    dom.setStatus(rowStatus, '보내는 중…');
    var res = await dom.postJson(linkUrl, { kind: link.kind, from: link.from, to: link.to, version: link.version,
      answer: answer, view_ms: review.elapsed(row.getAttribute('data-shown-at'), window.performance.now()) });
    if (!res.ok) {
      var stale = res.data && res.data.code === 'BRAIN_BASE_CHANGED';
      buttons.forEach(function (b) { b.disabled = stale; });
      dom.setStatus(rowStatus, stale ? '그사이 연결이 바뀌었습니다. 목록을 다시 불러옵니다.' : res.error, 'error');
      if (stale) window.setTimeout(load, 1200);
      return;
    }
    dom.setStatus(rowStatus, LINK_DONE[answer]);
    row.classList.add('is-done');
    window.setTimeout(load, 900);
  }

  list.addEventListener('click', function (event) {
    var answer = event.target.closest('[data-link-answer]');
    if (answer && list.contains(answer)) {
      answerLink(answer.closest('[data-recheck-link]'), answer.getAttribute('data-link-answer'));
      return;
    }
    var button = event.target.closest('[data-recheck-ok]');
    if (!button || !list.contains(button)) return;
    confirmRow(button.closest('[data-recheck-key]'));
  });
  load();
})();
