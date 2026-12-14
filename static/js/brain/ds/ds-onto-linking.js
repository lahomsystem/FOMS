/**
 * 새 온톨로지 화면 '지식 연결 현황'(관리자만 — 온톨로지 탭 오른쪽 점검 줄 '자세히 보기' · 주소 ?tab=onto&kind=linking).
 * 상담에서 학습한 지식이 생긴 그날 다른 지식과 연결됐는지(GET /api/brain/quality 의 linking 칸)를 표 둘로 그린다.
 *
 * - 표 1: 평소 · AI가 바로 반영 / 평소 · 사람이 승인 / 한꺼번에 들어온 묶음 / 옛 지식 — 새 지식 수 · 그날 연결 수 · 비율. 0개인 줄은 숨긴다.
 * - 표 2: 낮 연결을 켜기 전 · 켠 뒤 비교(사람이 승인한 지식 · 비교용 AI가 바로 반영한 지식). 서버 칸이 없으면 통째로 숨긴다.
 *   켠 뒤 사람 승인 지식이 30개 미만이면 '30개가 되면 효과를 판정합니다' 한 줄.
 * 읽기(요청)는 ds-onto.js 가 한다 — 여기는 받은 값 → 글 · DOM 만. 글은 textContent 만. window.FOMS_DS_ONTO_LINKING ·
 * node 에서는 module.exports(순수 함수만 — tests/domains/test_brain_ds_onto_linking.py).
 */
(function (root) {
  'use strict';

  var MAKER = 'agent:cs_handoff_learning';
  var ENOUGH = 30;
  var SPLIT = [['steady_auto', '평소 · AI가 바로 반영'], ['steady_human', '평소 · 사람이 승인'],
               ['batch', '한꺼번에 들어온 묶음'], ['old', '옛 지식(11월 27일 전)']];
  var LANES = [['human', '사람이 승인한 지식'], ['auto', 'AI가 바로 반영한 지식(비교)']];

  function count(value) {
    var n = Number(value);
    return isNaN(n) ? 0 : n;
  }

  function pctText(pct) {
    return pct === null || pct === undefined || isNaN(Number(pct)) ? '—' : Number(pct) + '%';
  }

  /** 표 1 줄 — [{key, label, total, linked, pct}]. '평소' 두 줄은 늘 보이고(안내 글 '위 두 줄'), 묶음 · 옛 지식은 0개면 뺀다.
   *  네 줄 모두 0개(또는 칸 없음)면 빈 목록. */
  function splitRows(linking) {
    var split = ((linking || {}).same_day_split || {})[MAKER] || {};
    var rows = SPLIT.map(function (pair) {
      var cell = split[pair[0]] || {};
      return { key: pair[0], label: pair[1], total: count(cell.new), linked: count(cell.linked), pct: pctText(cell.pct) };
    });
    if (!rows.some(function (row) { return row.total > 0; })) return [];
    return rows.filter(function (row) { return row.total > 0 || row.key.indexOf('steady_') === 0; });
  }

  /** '53개 중 0개(0%)' — 새 지식이 없으면 '0개'. */
  function effectText(cell) {
    var c = cell || {};
    if (!count(c.new)) return '0개';
    return count(c.new) + '개 중 ' + count(c.linked) + '개' + (c.pct === null || c.pct === undefined ? '' : '(' + Number(c.pct) + '%)');
  }

  /** 표 2 줄 — [{key, label, before, after}]. 서버 칸이 없거나 두 기간 모두 0개인 줄은 뺀다(줄이 없으면 표를 숨긴다). */
  function effectRows(linking) {
    var effect = ((linking || {}).day_link_effect || {})[MAKER];
    if (!effect) return [];
    return LANES.map(function (pair) {
      var lane = effect[pair[0]] || {};
      return { key: pair[0], label: pair[1], total: count((lane.before || {}).new) + count((lane.after || {}).new),
               before: effectText(lane.before), after: effectText(lane.after) };
    }).filter(function (row) { return row.total > 0; });
  }

  /** 켠 뒤 사람이 승인한 지식 수가 30개 미만일 때만 안내 한 줄(표 2 가 있을 때 — 아니면 빈 글). */
  function waitLine(linking) {
    var effect = ((linking || {}).day_link_effect || {})[MAKER];
    if (!effect || !effectRows(linking).length) return '';
    var now = count(((effect.human || {}).after || {}).new);
    return now < ENOUGH ? '켠 뒤 지식이 ' + ENOUGH + '개가 되면 효과를 판정합니다. 지금은 ' + now + '개입니다.' : '';
  }

  /** '지금 연결 안 된 지식은 12개입니다.' — 값이 없으면 빈 글. */
  function unlinkedLine(linking) {
    var n = (linking || {}).unlinked;
    return n === null || n === undefined || isNaN(Number(n)) ? '' : '지금 연결 안 된 지식은 ' + Number(n) + '개입니다.';
  }

  var api = { splitRows: splitRows, effectRows: effectRows, effectText: effectText, waitLine: waitLine,
              unlinkedLine: unlinkedLine, pctText: pctText };

  var dom = root.FOMS_BRAIN_DOM;
  var kit = root.FOMS_DS_ONTO_KIT;
  if (dom && kit) {
    var el = dom.el;
    var note = function (text) { return el('p', { cls: 'f-small f-muted', text: text }); };
    var row = function (cells) { return el('tr', { children: cells }); };

    /** 가운데 상세 — linking = GET /api/brain/quality 의 data.linking. 길 표시 · 제목 · 흰 칸 표 둘 · 안내 글. */
    api.render = function (linking) {
      var split = splitRows(linking);
      var effect = effectRows(linking);
      var head = el('header', { cls: 'f-col', children: [el('h1', { cls: 'f-h3', text: '지식 연결 현황' }),
        note('새 지식이 생긴 그날 다른 지식과 연결됐는지 봅니다.'), unlinkedLine(linking) ? note(unlinkedLine(linking)) : null] });
      var nodes = [kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: '지식 연결 현황' }]), head];
      var body = split.length ? kit.table(['구분', '새 지식', '그날 연결', '비율'], split.map(function (r) {
        return row([kit.cell(r.label, 'f-strong'), kit.cell(String(r.total), 'f-td-num'), kit.cell(String(r.linked), 'f-td-num'),
                    kit.cell(r.pct, 'f-td-num')]);
      })) : kit.emptyLine('최근 30일 안에 상담에서 학습한 지식이 없습니다.');
      nodes.push(kit.section('AI가 상담에서 학습한 지식 · 최근 30일', [], body));
      if (split.some(function (r) { return r.key === 'batch' || r.key === 'old'; })) {
        nodes.push(note('묶음은 10분 안에 20개 넘게 한꺼번에 들어온 지식이고, 옛 지식은 자동 연결을 켜기 전에 생긴 지식입니다. 평소 실력은 위 두 줄로 봅니다.'));
      }
      if (effect.length) {
        nodes.push(kit.section('낮 연결을 켠 효과 · 12월 12일부터', [], kit.table(['구분', '켜기 전(11.27~12.11)', '켠 뒤(12.12~)'],
          effect.map(function (r) { return row([kit.cell(r.label, 'f-strong'), kit.cell(r.before), kit.cell(r.after)]); }))));
        nodes.push(note('낮 연결은 사람이 승인한 지식만 연결합니다. 아랫줄은 낮 연결과 상관없어 비교용입니다.'));
        if (waitLine(linking)) nodes.push(note(waitLine(linking)));
      }
      return nodes;
    };
  }

  root.FOMS_DS_ONTO_LINKING = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
