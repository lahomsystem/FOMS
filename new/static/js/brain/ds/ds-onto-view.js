/**
 * 새 온톨로지 화면(판 ⑩ — 설계서 docs/specs/2026-11-14-foms-graft_SPEC.md 3.8 · 5.4 · 9절) 순수 계산 — DOM 을 만지지 않는다.
 *
 * - 주소의 고른 것(?kind=&id=) 읽기 · 쓰기 · 처음 고를 것(ERP 칸이 있으면 주문, 없으면 제품 라인 — 옛 화면과 같다).
 * - 왼쪽 목록 값(지식 유형 묶음 · ERP 물건 종류 · 정의 수) · 찾기 칸 거르기.
 * - 지식 종류 상세 글(수 · 표준 · 층 · 필요한 능력 질문 · 단위 · 범위 · 개수 규칙 · 상대 종류) — 옛 brain-onto-view.js 와 같은 글.
 * - ERP 물건 상세 글(정본 자리 한 줄 · 가림 칸 수) · 읽기 · 쓰기 갈래 색 · 할 일 수준 색 · 승인 자리 아이콘. '지금 칸'은 API 값 그대로.
 * - 능력 질문 상태 넷(맞게 답함 · 시험 안 봄 · 모자람 · 사람이 정함 — 설계 글 2026-11-29-brain-cq-ruler 6절) · 점수(맞게 답함 수) ·
 *   켜기 전 → 지금 · 연결 칩 글(「필요」 연결 2줄) · 아직 못 푸는 질문(모자람 — 재료 · 연결 · 시험 한 줄) · 문장으로 채우기 길 · 그 주소.
 * window.FOMS_DS_ONTO_VIEW · node 에서는 module.exports — tests/domains/test_brain_ds_onto.py.
 */
(function (root) {
  'use strict';

  var KINDS = ['type', 'erp', 'links', 'actions', 'erp_actions', 'cq', 'linking'];
  var DATATYPES = { text: '문자', int: '숫자', number: '숫자', date: '날짜', datetime: '날짜와 시간', enum: '하나 선택', list: '목록' };
  var BASIS = { rule: '규칙', calculator: '견적 계산기', order_data: '주문 정보', photo: '사진', human_judgment: '담당자 판단' };
  var STAGES = { propose: '제안', decide: '결정' };
  /** 읽기 · 쓰기 갈래 → 꼬리표 색(읽기만은 옅은 회색 — 상태 배지가 아니라 갈래 표). */
  var ACCESS_TONES = { read: '', action: 'primary', link: 'primary', person: 'warning', masked: 'warning', money: 'danger' };
  var WHERE_ICONS = { '휴대폰 승인': 'mobile-phone', 'PC 승인': 'panel-stats', '사장님이 PC에서 처리': 'shield', '주문 화면에서 처리': 'link' };

  function text(value) {
    return value === null || value === undefined ? '' : String(value);
  }

  /** 주소 글(?kind=&id=) → {kind, id} — 모르는 갈래 · 빈 값이면 null. */
  function pickFromQuery(search) {
    var params = new URLSearchParams(text(search).replace(/^\?/, ''));
    var kind = params.get('kind') || '';
    var id = (params.get('id') || '').slice(0, 60);
    if (KINDS.indexOf(kind) < 0) return null;
    if ((kind === 'type' || kind === 'erp') && !id) return null;
    return { kind: kind, id: kind === 'type' || kind === 'erp' ? id : 'all' };
  }

  /** {kind, id} → 주소 글('tab=onto&kind=…&id=…'). */
  function pickQuery(pick) {
    var params = new URLSearchParams();
    params.set('tab', 'onto');
    params.set('kind', pick.kind);
    if (pick.kind === 'type' || pick.kind === 'erp') params.set('id', pick.id);
    return params.toString();
  }

  /** 처음 고를 것 — ERP 칸이 있으면 주문, 없으면 제품 라인(옛 화면 첫 상세). */
  function defaultPick(summary) {
    return summary && summary.erp ? { kind: 'erp', id: 'erp:order' } : { kind: 'type', id: 'product_line' };
  }

  /** 왼쪽 목록 값 — {total, groups: [{key, label, count, types: [{type, label, count}]}], erp: [..] | null, defs: [..]}. */
  function navModel(summary) {
    var s = summary || {};
    var groups = (s.groups || []).map(function (g) {
      return { key: g.key, label: text(g.label), count: (g.types || []).length,
               types: (g.types || []).map(function (t) { return { type: t.type, label: text(t.label), count: t.count }; }) };
    });
    var kinds = groups.reduce(function (n, g) { return n + g.count; }, 0);
    var erp = s.erp ? (s.erp.types || []).map(function (t) {
      return { type: t.type, label: text(t.label), sub: text(t.sub), icon: text(t.icon).replace(/^i-/, '') || 'cube' };
    }) : null;
    var cq = s.cq || { covered: 0, total: 0 };
    var defs = [{ kind: 'links', label: '연결 종류', icon: 'link', count: String((s.links || []).length) }];
    if (s.erp) defs.push({ kind: 'erp_actions', label: '업무 종류', icon: 'flash', count: String((s.erp.actions || []).length) });
    defs.push({ kind: 'actions', label: '동작 종류', icon: 'properties', count: String((s.actions || []).length) });
    defs.push({ kind: 'cq', label: '점검 질문', icon: 'lab-test', count: (Number(cq.answered) || 0) + ' / ' + cq.total });
    return { kinds: kinds, groups: groups, erp: erp, defs: defs };
  }

  /** 찾기 칸 — 줄 글에 찾을 말이 있나(빈 말이면 늘 참). */
  function matches(label, query) {
    var q = text(query).trim().toLowerCase();
    return !q || text(label).toLowerCase().indexOf(q) >= 0;
  }

  /** 지식 종류 상세 머리 아래 줄 — '3개 · 표준 schema:Product · 층 공통 · 능력 질문 4개가 필요'. */
  function typeSub(data) {
    var d = data || {};
    var parts = ['지식 ' + (d.count || 0) + '개'];
    if ((d.layers || []).length) parts.push('쓰는 곳 ' + d.layers.join(', '));
    parts.push('이 종류가 필요한 점검 질문 ' + (d.cq || []).length + '개');
    return parts.join(' · ');
  }

  function rangeText(prop) {
    var parts = [];
    if (prop.low !== null && prop.low !== undefined) parts.push(prop.low + ' 이상');
    if (prop.high !== null && prop.high !== undefined) parts.push(prop.high + ' 이하');
    return [text(prop.unit), parts.join(' ')].filter(Boolean).join(', ');
  }

  function requiredText(prop) {
    return prop.required === 'always' ? '필수' : prop.required === 'active' ? '사용 중일 때 필수' : '';
  }

  function cardinalityText(link) {
    if (link.direction === 'in') return '';
    var max = link.max === null || link.max === undefined ? '여러 개' : link.max;
    return link.min + ' ~ ' + max;
  }

  /** 연결 끝 이름들 — {type} 은 표시 표의 이름, {group} 은 '<묶음> 전체'. */
  function endsText(display, groupLabels, ends) {
    var types = (display && display.types) || {};
    return (ends || []).map(function (end) {
      if (end.group) return text((groupLabels || {})[end.group] || end.group) + ' 전체';
      return text((types[end.type] || {}).label || end.type);
    }).join(', ') || '없음';
  }

  /** ERP 물건 상세 머리 아래 줄 — ['표 orders + JSONB 칸 structured_data', '새 표 없음', '가림 4칸', '능력 질문 9개가 씀']. */
  function erpMeta(detail) {
    var d = detail || {};
    var src = d.source || {};
    var parts = ['저장 위치 ' + text(src.table) + ' 표' + (src.json ? '의 ' + src.json + ' 항목' : ''), '새로 만든 표 없음'];
    if (d.masked) parts.push('AI에게 가리는 항목 ' + d.masked + '개');
    parts.push('이 정보를 쓰는 점검 질문 ' + (d.cq || []).length + '개');
    return parts;
  }

  function accessTone(access) {
    return Object.prototype.hasOwnProperty.call(ACCESS_TONES, access) ? ACCESS_TONES[access] : 'primary';
  }

  /** 할 일 수준 꼬리표 색 — 사람만 빨강 · 0 읽기만 옅은 회색 · 그 밖 파랑. */
  function levelTone(action) {
    if (!action || action.mode === 'human') return 'danger';
    return /^0\b/.test(text(action.level_label)) ? '' : 'primary';
  }

  function whereIcon(where) {
    return WHERE_ICONS[where] || 'info-sign';
  }

  /** 질문 상태 넷 → [화면 말, 색 갈래](넷 다 다름 · 무채색 없음 — 설계 글 2026-11-29-brain-cq-ruler 3.1 · 6절). */
  var STATES = { answered: ['정답', 'success'], untested: ['시험 전', 'warning'], short: ['지식 부족', 'danger'],
                 human: ['담당자 판단', 'primary'] };

  /** 질문 줄의 상태 — {key, text, tone}(모르는 값은 모자람). */
  function stateOf(row) {
    var key = row && STATES[row.state] ? row.state : 'short';
    return { key: key, text: STATES[key][0], tone: STATES[key][1] };
  }

  /** 상태 칸 아래 작은 글 한 줄 — '시험 2문제 중 1 맞음' · '시험 문제 없음' · 사람이 정함이면 'AI 는 넘기면 맞아요'. */
  function examLine(row) {
    if (row && row.human) return 'AI가 담당자에게 넘기면 정답';
    var exam = row && row.exam;
    return exam && exam.judged ? '시험 ' + exam.judged + '문제 중 ' + (Number(exam.right) || 0) + '문제 정답' : '시험 문제 없음';
  }

  /** 연결 칩 글 — '「필요」 연결 2줄' · '「필요」 연결 아직 없음'(이름을 꺾쇠로 묶어 '필요 없다'로 읽히지 않게). */
  function linkChip(link) {
    var head = "'" + text(link && link.label) + "'(으)로 이어진 것 ";
    return link && link.have ? head + (Number(link.count) || 0) + '건' : head + '아직 없음';
  }

  /** 재료가 이어진 질문 수(사람이 정함 빼고). */
  function materialsLinked(cq) {
    return ((cq && cq.rows) || []).filter(function (row) { return !row.human && row.covered; }).length;
  }

  /** 상태별 수 한 줄 — '맞게 답함 n · 시험 안 봄 n · 모자람 n · 사람이 정함 n. 번호가 안 붙은 시험 문제 n개.' */
  function stateSummary(cq) {
    var c = cq || {};
    var parts = ['answered', 'untested', 'short', 'human'].map(function (key) { return STATES[key][0] + ' ' + (Number(c[key]) || 0); });
    return parts.join(', ') + '. 점검 질문 번호가 정해지지 않은 시험 문제는 ' + (Number((c.exam_info || {}).untagged) || 0) + '개입니다.';
  }

  /** 점수 — {text, answered, total, before, change, help}. 맨 위 숫자는 맞게 답함 수. before 는 ERP 재료를 세기 전 (가) 수(erp
   *  칸이 있을 때만 — 재료가 이어진 질문 수가 ERP 로 바뀐 것). */
  function score(cq) {
    var c = cq || { covered: 0, total: 0 };
    var before = c.covered_before === undefined || c.covered_before === null ? null : Number(c.covered_before);
    var answered = Number(c.answered) || 0;
    return { text: answered + ' / ' + c.total, answered: answered, total: Number(c.total) || 0, before: before,
             change: before === null ? '' : 'ERP 연결 전 ' + before + '개, 연결 후 ' + c.covered + '개',
             help: 'AI가 답할 수 있어야 하는 질문 가운데 매주 보는 AI 시험에서 문제를 모두 맞힌 질문 수입니다. 지식이 갖춰진 질문 ' +
                   materialsLinked(c) + '개, 담당자 판단 ' + (Number(c.human) || 0) + '개' + linkedText(c) };
  }

  /** 점수 줄에 붙일 한 마디 — ' · 이어진 지식 38%'(살아 있는 지식 가운데 잇기가 있는 비율). 값이 없으면 빈 글. */
  function linkedText(cq) {
    var pct = cq ? cq.linked_pct : null;
    return pct === undefined || pct === null || isNaN(Number(pct)) ? '' : ', 다른 지식과 연결된 지식 ' + Number(pct) + '%';
  }

  /** 점검 줄 — '안 이어진 지식 3개 · 규칙 어긋남 2개'(summary.health). 값이 없으면 빈 글. more(관리자 — 누르면 '지식 연결 현황')이면
   *  '연결 안 된 지식 3개 · 규칙 어긋남 2개 · 자세히 보기'. */
  function healthText(summary, more) {
    var h = summary && summary.health;
    if (!h) return '';
    var rule = '규칙 어긋남 ' + (Number(h.violations_total) || 0) + '개';
    return more ? '연결 안 된 지식 ' + (Number(h.unlinked) || 0) + '개 · ' + rule + ' · 자세히 보기'
                : '안 이어진 지식 ' + (Number(h.unlinked) || 0) + '개 · ' + rule;
  }

  /** 아직 못 푸는 질문(상태 '모자람'만) — 앞 n 개 {id, question, missing: [{label, erp}], erpFix} + 모두 수. 모자란 것은 재료 ·
   *  연결('「필요」 연결'), 재료가 다 있으면 시험 한 줄('시험 3문제 중 1 맞음'). */
  function fails(cq, n) {
    var rows = ((cq && cq.rows) || []).filter(function (row) { return stateOf(row).key === 'short'; });
    return { total: rows.length, rows: rows.slice(0, n).map(function (row) {
      var missing = (row.needs || []).filter(function (x) { return !x.have; })
        .map(function (x) { return { label: text(x.label), erp: !!x.erp }; })
        .concat((row.links || []).filter(function (x) { return !x.have; })
          .map(function (x) { return { label: "'" + text(x.label) + "'로 이어진 것", erp: false }; }));
      if (!missing.length) missing = [{ label: examLine(row), erp: false }];
      return { id: text(row.id), question: text(row.question), missing: missing,
               erpFix: missing.length > 0 && missing.every(function (x) { return x.erp; }) };
    }) };
  }

  /** 문장으로 채우기 길을 달 줄인가 — 못 푸는 질문 가운데 회사 지식으로 채울 수 있는 모자람(kinds = 서버 data-fill-kinds
   *  {types, links})이 하나라도 있으면. ERP 재료만 · 못 채우는 것(가격 규칙 · 사장님 결정)만 모자라면 달지 않는다. */
  function fillable(row, kinds) {
    var k = kinds || {};
    var types = k.types || [];
    var links = k.links || [];
    if (!row || row.covered) return false;
    return (row.needs || []).some(function (n) { return !n.have && !n.erp && types.indexOf(n.type) >= 0; }) ||
           (row.links || []).some(function (l) { return !l.have && links.indexOf(l.kind) >= 0; });
  }

  /** 채우기 주소 — '/brain?tab=inbox' + '&fill=<질문 번호>'. */
  function fillHref(base, id) {
    return text(base) + (text(base).indexOf('?') >= 0 ? '&' : '?') + 'fill=' + encodeURIComponent(text(id));
  }

  var api = { pickFromQuery: pickFromQuery, pickQuery: pickQuery, defaultPick: defaultPick, navModel: navModel,
              matches: matches, typeSub: typeSub, rangeText: rangeText, requiredText: requiredText,
              cardinalityText: cardinalityText, endsText: endsText, erpMeta: erpMeta, accessTone: accessTone,
              levelTone: levelTone, whereIcon: whereIcon, score: score, linkedText: linkedText, healthText: healthText, fails: fails,
              fillable: fillable, fillHref: fillHref, stateOf: stateOf, examLine: examLine, linkChip: linkChip,
              stateSummary: stateSummary, DATATYPES: DATATYPES, BASIS: BASIS, STAGES: STAGES, STATES: STATES };
  root.FOMS_DS_ONTO_VIEW = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
