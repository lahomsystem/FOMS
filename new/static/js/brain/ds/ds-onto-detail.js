/**
 * 새 온톨로지 화면(판 ⑩ — 설계서 docs/specs/2026-11-14-foms-graft_SPEC.md 3.2 · 3.8 · 5.4 · 9절) 가운데 상세 — 받은 값 → DOM 노드 목록.
 *
 * - 지식 종류(GET /api/brain/ontology/types/<유형>): 머리 · 수 · 표준 · 층 · '지식 표에서 보기' · 작은 탭(속성 틀 · 채움 · 연결 ·
 *   예시 · 능력 질문) — 옛 온톨로지 탭과 같은 내용.
 * - ERP 물건(GET /api/brain/ontology/erp/<종류>): 머리 · 정본 자리 한 줄 · 이어진 것 · 작은 탭(개요 · 속성 ↔ 지금 칸 · 연결 · 할 일 ·
 *   질문). '지금 칸'은 API 값 그대로(목업의 orders.status 같은 옛 칸이 아니다 — 설계서 3.2 · 9절).
 * - 정의: 연결 종류 · 할 일 종류(ERP) · 동작 종류 · 능력 질문 전체 표.
 * - 능력 질문 표의 질문 칸: 쓸 수 있는 사람(ctx.fill)이면 채울 수 있는 모자란 줄에 [문장으로 채우기] 링크 하나.
 * 고르는 단추는 data-onto-kind · data-onto-id(ds-onto.js 가 받는다). 글은 textContent 만. window.FOMS_DS_ONTO_DETAIL.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var ov = window.FOMS_DS_ONTO_VIEW;
  var kit = window.FOMS_DS_ONTO_KIT;
  var words = window.FOMS_DS_WORDS;
  if (!dom || !ov || !kit || !words) return;
  var el = dom.el;
  var cell = kit.cell;
  var NEW = function () { return kit.tag('신규', 'primary'); };

  /** 흰 칸에 담기(표 · 빈 줄 · 목록). */
  function boxed(node, more) {
    return el('section', { cls: 'f-section', children: [node, more || null] });
  }

  function tr(cells, attrs) {
    return el('tr', { attrs: attrs || null, children: cells });
  }

  function crumbs(group, label) {
    return kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: group }, { text: label }]);
  }

  function needChip(need) {
    if (need.have) return kit.tag(need.label + ' 있음', 'success');
    return need.erp ? kit.tag(need.label + ': ERP 연결 시 해결', 'primary') : kit.tag(need.label + ' 없음', 'danger');
  }

  /** 연결 칩 — '「필요」 연결 2줄' · '「필요」 연결 아직 없음'(그 질문 재료끼리 센 수 — 설계 글 2026-11-29-brain-cq-ruler 6절). */
  function linkChip(link) {
    return kit.tag(ov.linkChip(link), link.have ? 'success' : 'danger');
  }

  /** 지금 상태 칸 — 상태 꼬리표(넷 다 다른 색) + 그 아래 작은 글 한 줄(시험 몇 문제 중 몇 맞음 · 사람이 정함 안내). */
  function stateCell(row) {
    var st = ov.stateOf(row);
    return el('td', { cls: 'f-td-nw', children: [kit.tag(st.text, st.tone), kit.small(ov.examLine(row), 'fb-block')] });
  }

  /** 질문 칸 — 질문 글, 채울 수 있는 모자란 줄이면 그 아래 [문장으로 채우기](fill = ctx.fill — 쓸 수 있는 사람만, 설계서
   *  2026-11-18-brain-sentence-change 5절 3판). 폭이 남는 질문 칸의 글 뒤에 이어 두어(자리가 모자랄 때만 다음 줄) 표 폭 · 줄
   *  높이를 거의 바꾸지 않는다(좁은 답 재료 칸에 두면 그 칸이 넓어져 화면 크기 110% 에서 표가 카드로 바뀌었다). fill 이 없으면
   *  지금 칸 그대로. */
  function questionCell(row, fill) {
    if (!fill || !ov.fillable(row, fill.kinds)) return cell(row.question);
    return el('td', { children: [el('span', { text: row.question }), document.createTextNode(' '),
                                 el('a', { cls: 'fb-onto-link fb-onto-fill', text: '문장으로 채우기',
                                                                          attrs: { href: ov.fillHref(fill.url, row.id), 'data-ds-onto-fill': row.id } })] });
  }

  /** 능력 질문 표 — ids 를 주면 그 질문만. */
  function cqTable(cq, ids, fill) {
    var rows = (cq.rows || []).filter(function (row) { return !ids || ids.indexOf(row.id) >= 0; });
    if (!rows.length) return kit.emptyLine('이 종류가 필요한 점검 질문이 없습니다.');
    return kit.table(['번호', '영역', '질문', '답의 근거', '필요한 지식', '지금 상태'], rows.map(function (row) {
      var chips = row.needs.map(needChip).concat(row.human ? [] : (row.links || []).map(linkChip));  // 사람이 정함 — 연결 칩 없음
      return tr([cell(row.id, 'f-mono f-td-nw'), cell(row.domain, 'f-td-nw'), questionCell(row, fill),
                 cell(ov.BASIS[row.basis] || row.basis, 'f-td-nw'),
                 el('td', { children: [el('span', { cls: 'f-row f-gap4', children: chips })] }), stateCell(row)]);
    }));
  }

  function fill(prop) {
    return el('td', { cls: 'f-td-nw', children: [
      el('meter', { cls: 'fb-onto-meter', attrs: { min: 0, max: Math.max(prop.total, 1), value: prop.filled,
                                                   'aria-label': prop.label + ' 입력 현황' } }),
      kit.small(' ' + prop.filled + ' / ' + prop.total)] });
  }

  function typePropsTable(data) {
    if (!data.props.length) return kit.emptyLine('이 종류에는 아직 정해진 속성이 없습니다. 형식만 검사합니다.');
    return kit.table(['속성', '값의 종류', '필수', '단위와 범위', '선택할 수 있는 값', '뜻', '입력 현황'], data.props.map(function (p) {
      return tr([cell(p.label, 'f-td-nw f-strong'), cell(ov.DATATYPES[p.datatype] || p.datatype, 'f-td-nw'),
                 cell(ov.requiredText(p), 'f-td-nw'), cell(ov.rangeText(p)),
                 cell(p.choices.map(function (c) { return c.label; }).join(', ')), cell(words.plain(p.standard)), fill(p)]);
    }));
  }

  function typeLinksTable(ctx, data) {
    if (!data.links.length) return kit.emptyLine('이 종류에 허용된 연결이 없습니다.');
    return kit.table(['방향', '연결', '상대 종류', '허용 개수', '현재 수'], data.links.map(function (link) {
      return tr([cell(link.direction === 'out' ? '나가는 연결' : '들어오는 연결', 'f-td-nw'), cell(link.label + ' (' + link.phrase + ')'),
                 cell(ov.endsText(ctx.display, ctx.summary.group_labels, link.ends)), cell(ov.cardinalityText(link)),
                 cell(String(link.count), 'f-td-num')]);
    }));
  }

  function examplesList(ctx, data) {
    if (!data.examples.length) return kit.emptyLine('아직 이 종류의 지식이 없습니다.');
    return el('ul', { cls: 'f-col f-gap4 fb-onto-list', children: data.examples.map(function (item) {
      return el('li', { children: [el('a', { text: item.name, attrs: {
        href: ctx.itemBase + String(item.key).split('/').map(encodeURIComponent).join('/') } })] });
    }) });
  }

  /** 지식 종류 상세. ctx = {display, summary, itemBase, pageUrl}. */
  function knowledgeType(ctx, data) {
    var open = el('a', { cls: 'f-btn f-btn-small', attrs: { href: ctx.pageUrl + '?tab=table&type=' + encodeURIComponent(data.type) },
                         children: [kit.icon('th'), document.createTextNode('지식 목록에서 보기')] });
    var head = el('header', { cls: 'f-col', children: [
      kit.header({ typeText: '지식 종류', typeIcon: 'lightbulb', title: data.label,
                   tags: [kit.tag(words.plain(data.standard), ''), el('span', { cls: 'f-push', children: [open] })].filter(function (t, i) { return i > 0 || words.plain(data.standard) !== '—'; }) }),
      el('div', { cls: 'f-row f-small f-muted', text: ov.typeSub(data) }),
      words.details([['지식 종류 이름', data.type], ['표준 이름', data.standard]].concat(
        data.props.map(function (p) { return ['속성 ' + p.label, p.standard]; }),
        data.links.map(function (l) { return ['연결 ' + l.label, l.standard]; })))] });
    return [crumbs('지식 유형', data.label), head].concat(kit.tabs([
      { key: 'props', label: '속성 ' + data.props.length, nodes: [boxed(typePropsTable(data))] },
      { key: 'links', label: '연결 ' + data.links.length, nodes: [boxed(typeLinksTable(ctx, data))] },
      { key: 'examples', label: '예시', nodes: [boxed(examplesList(ctx, data))] },
      { key: 'cq', label: '질문 ' + data.cq.length, nodes: [boxed(cqTable(ctx.summary.cq, data.cq, ctx.fill))] }], 'props'));
  }

  function erpPropsSection(detail) {
    var body = detail.props.length ? kit.table(['속성 이름', '값 형식', '읽기와 쓰기'], detail.props.map(function (p) {
      return tr([cell(p.name, 'f-td-nw f-strong'), cell(el('span', { cls: 'f-small', text: p.shape }), 'f-td-nw'),
                 el('td', { children: [
                   el('span', { cls: 'f-row-nw f-gap4', children: [kit.tag(p.access_label, ov.accessTone(p.access)),
                                                                   p.via ? kit.small(p.via) : null] }),
                   p.note ? kit.small(p.note, 'fb-block') : null] })],
        { 'data-onto-prop': p.key });
    })) : el('div', { cls: 'f-section-body', children: [kit.emptyLine('지금은 속성 표 없이 원본 위치만 보여 줍니다. 원본 위치는 아래 자세히(관리용)에서 볼 수 있습니다.'),
                                                              words.details([['원본 위치', (detail.source || {}).text]])] });
    var more = words.details(detail.props.map(function (p) { return [p.name, p.column]; }));
    return kit.section('속성', [el('span', { cls: 'f-section-sub', text: '지금 FOMS에 있는 항목에 이름만 붙여 읽습니다' })], body, more);
  }

  function erpActionRows(actions, withTarget) {
    return actions.map(function (a) {
      var cells = [cell(a.label, 'f-strong')];  // 긴 이름은 낱말 단위로 줄을 바꾼다(110 ~ 130% 에서도 네 칸이 다 보이게)
      if (withTarget) cells.push(cell(a.target_label));
      return tr(cells.concat([
        el('td', { children: [el('span', { cls: 'fb-block', text: a.wraps_label || a.label })] }),
        cell(kit.tag(a.level_label, ov.levelTone(a)), 'f-td-nw'),
        el('td', { children: [el('span', { cls: 'f-row-nw f-small', children: [
          kit.icon(ov.whereIcon(a.where), 'f-i-muted'), el('span', { text: a.where })] })] })]));
    });
  }

  function erpActionsSection(actions, withTarget) {
    var legend = [NEW(), el('span', { cls: 'f-section-sub', text: '새 기능을 만들지 않고 지금 있는 기능에 이름을 붙여 씁니다' }),
                  kit.small('0 읽기만 · 1 초안 · 2 제안 · 직원만', 'f-push fb-onto-legend')];
    var heads = ['업무'].concat(withTarget ? ['대상'] : [], ['사용하는 기존 기능', 'AI 자율 수준', '승인 방법']);
    var body = actions.length ? kit.table(heads, erpActionRows(actions, withTarget))
                              : el('div', { cls: 'f-section-body', children: [kit.emptyLine('이 정보에 연결된 업무가 없습니다.')] });
    return kit.section('업무 종류', legend, body, words.details(actions.map(function (a) { return [a.label, a.wraps_code]; })));
  }

  function erpLinksTable(detail) {
    if (!detail.links.length) return kit.emptyLine('연결된 정보가 없습니다.');
    return kit.table(['방향', '연결', '상대 종류'], detail.links.map(function (l) {
      return tr([cell(l.direction === 'out' ? '나가는 연결' : '들어오는 연결', 'f-td-nw'), cell(l.rel),
                 el('td', { children: [el('button', { cls: 'fb-onto-link', text: l.label,
                                                      attrs: { type: 'button', 'data-onto-kind': 'erp', 'data-onto-id': l.type } })] })]);
    }));
  }

  function erpHead(ctx, detail) {
    var tags = [NEW(), kit.tag('원본: FOMS에 이미 있는 정보', '', { icon: 'th' })];
    if (detail.actions.length) tags.push(kit.tag('변경은 업무로만', 'warning', { icon: 'lock' }));
    if (detail.hidden) tags.push(kit.tag('AI에게 보내지 않음', 'warning', { icon: 'eye-off' }));
    var meta = el('div', { cls: 'f-row f-small f-muted' });
    ov.erpMeta(detail).forEach(function (part, i) {
      if (i) meta.appendChild(el('span', { text: '·', attrs: { 'aria-hidden': 'true' } }));
      meta.appendChild(el('span', { text: part }));
    });
    var types = {};
    ((ctx.summary.erp || {}).types || []).forEach(function (t) { types[t.type] = String(t.icon || '').replace(/^i-/, ''); });
    var chips = detail.links.map(function (l) {
      return el('button', { cls: 'f-chip fb-onto-chip', attrs: { type: 'button', 'data-onto-kind': 'erp', 'data-onto-id': l.type },
                            children: [kit.icon(types[l.type] || 'cube'), document.createTextNode(l.label)] });
    });
    var rows = [kit.header({ typeText: 'ERP 정보 종류', typeIcon: detail.icon.replace(/^i-/, '') || 'cube', title: detail.label,
                             tags: tags }), meta, words.details([['정보 종류 이름', detail.type], ['원본 표', (detail.source || {}).table],
                                                                                    ['읽는 방법', detail.read_note]])];
    var known = (detail.knowledge || []).map(function (k) {
      return el('button', { cls: 'f-chip fb-onto-chip', attrs: { type: 'button', 'data-onto-kind': 'type', 'data-onto-id': k.type },
                            children: [kit.icon('lightbulb'), document.createTextNode(k.label)] });
    });
    if (known.length) chips = chips.concat([kit.small('관련 지식')], known);
    if (chips.length) rows.push(el('div', { cls: 'f-row f-gap4', children: [kit.small('연결된 항목')].concat(chips) }));
    return el('header', { cls: 'f-col', children: rows });
  }

  /** ERP 물건 상세. */
  function erpType(ctx, detail) {
    return [crumbs('ERP 정보 종류', detail.label), erpHead(ctx, detail)].concat(kit.tabs([
      { key: 'overview', label: '개요', nodes: [erpPropsSection(detail), erpActionsSection(detail.actions, false)] },
      { key: 'props', label: '속성 ' + detail.props.length, nodes: [erpPropsSection(detail)] },
      { key: 'links', label: '연결 ' + detail.links.length, nodes: [boxed(erpLinksTable(detail))] },
      { key: 'actions', label: '업무 ' + detail.actions.length, nodes: [erpActionsSection(detail.actions, false)] },
      { key: 'cq', label: '질문 ' + detail.cq.length, nodes: [boxed(cqTable(ctx.summary.cq, detail.cq, ctx.fill))] }], 'overview'));
  }

  function plainHead(title, sub) {
    return el('header', { cls: 'f-col', children: [el('h1', { cls: 'f-h3', text: title }), sub ? kit.small(sub) : null] });
  }

  /** 정의 — 연결 종류 · 할 일 종류 · 동작 종류 · 능력 질문 전체. */
  function definition(ctx, kind) {
    var s = ctx.summary;
    if (kind === 'links') {
      return [kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: '연결 종류' }]), plainHead('연결 종류', '지식과 지식을 연결하는 방법입니다. 정해진 종류끼리만 연결할 수 있습니다.'),
              boxed(kit.table(['연결', '시작 종류', '끝 종류', '현재 수'], s.links.map(function (link) {
                return tr([cell(link.label + (link.open ? '' : ' (허용된 종류 없음)'), 'f-strong'),
                           cell(ov.endsText(ctx.display, s.group_labels, link.from)),
                           cell(ov.endsText(ctx.display, s.group_labels, link.to)), cell(String(link.count), 'f-td-num')], { 'data-onto-link': link.kind });
              })), words.details(s.links.map(function (link) { return [link.label, link.standard]; })))];
    }
    if (kind === 'erp_actions' && s.erp) {
      return [kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: '업무 종류' }]), plainHead('업무 종류', '주문 정보를 바꾸는 일은 여기 있는 업무로만 합니다.'),
              erpActionsSection(s.erp.actions, true)];
    }
    if (kind === 'actions') {
      return [kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: '동작 종류' }]),
              plainHead('동작 종류', '사람이 승인하는 동작과 AI가 자동으로 하는 동작입니다. 회사 지식을 바꾸는 일은 이 동작으로만 합니다.'),
              boxed(kit.table(['동작', '단계', '담당', '하는 일'], s.actions.map(function (a) {
                return tr([cell(a.label, 'f-strong'), cell(ov.STAGES[a.stage] || a.stage), cell(a.agent ? 'AI(자동)' : '사람'),
                           cell(a.summary)]);
              })))];
    }
    return [kit.crumbs([{ text: '온톨로지', kind: 'home' }, { text: '점검 질문' }]),
            plainHead('점검 질문', 'AI가 답할 수 있어야 하는 질문입니다. ' + ov.stateSummary(s.cq)),
            boxed(cqTable(s.cq, null, ctx.fill))];
  }

  window.FOMS_DS_ONTO_DETAIL = { knowledgeType: knowledgeType, erpType: erpType, definition: definition, cqTable: cqTable };
})();
