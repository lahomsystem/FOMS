/**
 * AI 시험 '점검 질문' 줄 꾸밈 — 숫자는 굵게, '지식 부족 N개'를 누르면 모자란 질문 목록이 펼쳐지고 줄마다 [채우러 가기] 길이 있다.
 * 한 줄 뜻(item.meaning)은 숫자 아래에 같이 적는다. 새 칩 · 상자 없이 기존 줄 안에서만 그린다. 글은 textContent 만.
 * window.FOMS_DS_AGENTS_SHORT = {textNode(item, fillUrl)} — ds-agents-evals.js 가 줄을 그릴 때 부른다.
 */
(function () {
  'use strict';

  var NUMBER = /(\d+개)/;
  var SHORT_HEAD = '지식 부족';

  function fillHref(base, id) {
    return base + (base.indexOf('?') >= 0 ? '&' : '?') + 'fill=' + encodeURIComponent(id);
  }

  /** 모자란 질문 목록 — 줄마다 번호 · 질문 · 없는 것 · [채우러 가기]. */
  function listNode(el, items, fillUrl) {
    var list = el('ul', { cls: 'f-col f-gap8 fb-evals-short', attrs: { 'data-ds-evals-short': '' },
      children: items.map(function (item) {
        return el('li', { cls: 'fb-evals-short-item', children: [
          el('span', { cls: 'f-strong', text: item.id + ' ' + item.question }),
          el('span', { cls: 'f-small f-muted fb-block', text: '없는 것: ' + item.lack }),
          fillUrl ? el('a', { cls: 'fb-onto-link f-small', text: '채우러 가기',
                              attrs: { href: fillHref(fillUrl, item.id), 'data-ds-evals-fill': item.id } }) : null] });
      }) });
    list.hidden = true;
    return list;
  }

  /** 결과 글 칸 — 숫자 굵게 · '지식 부족 N개'는 누르는 단추 · 한 줄 뜻 · (펼치면) 모자란 질문 목록. */
  function textNode(item, fillUrl) {
    var el = window.FOMS_BRAIN_DOM.el;
    var items = item.short || [];
    var box = el('div', { cls: 'f-small fb-evals-text' });
    var list = items.length ? listNode(el, items, fillUrl) : null;
    String(item.text || '').split(',').forEach(function (piece, n) {
      var words = piece.trim();
      var pick = NUMBER.exec(words);
      var isShort = list && words.indexOf(SHORT_HEAD) === 0 && pick;
      var node = el(isShort ? 'button' : 'span', { cls: isShort ? 'fb-onto-link fb-evals-short-btn' : null,
                                                  attrs: isShort ? { type: 'button', 'aria-expanded': 'false' } : null });
      if (n) box.appendChild(document.createTextNode(', '));
      if (pick) {
        node.appendChild(document.createTextNode(words.slice(0, pick.index)));
        node.appendChild(el('strong', { cls: 'fb-evals-num', text: pick[1] }));
        node.appendChild(document.createTextNode(words.slice(pick.index + pick[1].length)));
      } else {
        node.textContent = words;
      }
      if (isShort) {
        node.addEventListener('click', function () {
          list.hidden = !list.hidden;
          node.setAttribute('aria-expanded', String(!list.hidden));
        });
      }
      box.appendChild(node);
    });
    if (item.meaning) box.appendChild(el('span', { cls: 'fb-block f-muted fb-evals-meaning', text: item.meaning }));
    if (list) box.appendChild(list);
    return box;
  }

  window.FOMS_DS_AGENTS_SHORT = { textNode: textNode };
})();
