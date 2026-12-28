/**
 * AI 직원 화면 그리기 부품(판 ⑪ — 설계서 docs/specs/2026-11-14-foms-graft_SPEC.md 3.10 · 9절) — ds-agents.js 가 쓴다.
 *
 * 왼쪽 직원 줄 · 머리 · 읽는 것 · 도구 · 할 일 표(수준 · 2주 승인율 막대 · 건수 · 메모) · 최근 실패 · 시간 · 비용 · 실행 기록을
 * 요소로 만든다. 글은 textContent 만(brain-dom.js 의 el) · 막대는 <progress>(인라인 스타일 없음) · 수준 고르기는 <select>.
 * 점검 2차(11-15): 수준 꼬리표 색 갈래(read · draft · propose — w3-14) · 할 일 '새로 붙음'(w3-18) · 칸 이름표(좁은 칸에서 줄이 카드로
 * 쌓일 때만 보임 — w3-01) · 실행 기록 단계 아이콘이 상태를 따름(w3-15) · 실행 기록 머리 '담당'(w3-19).
 * window.FOMS_DS_AGENTS_KIT 로 내놓는다.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  if (!dom || window.FOMS_DS_AGENTS_KIT) return;
  var el = dom.el;

  /** 아이콘(장식) — cls 는 'i-chat' 처럼 'i-' 가 붙은 이름. */
  function icon(cls, extra) {
    return el('span', { cls: 'f-i ' + cls + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
  }

  /** 수준 꼬리표 색 갈래(화면 CSS .fb-tone-*) — 0 읽기만 · 1 초안 · 2 제안. */
  var LEVEL_TONES = { read: true, draft: true, propose: true };

  /** 꼬리표 — tone: primary · success · warning · danger · read · draft · propose(없으면 바탕만). */
  function tag(text, tone) {
    var cls = !tone ? '' : (LEVEL_TONES[tone] ? ' fb-tone-' + tone : ' f-tag-' + tone);
    return el('span', { cls: 'f-tag f-tag-minimal' + cls, text: text });
  }

  /** 칸 이름표 — 넓은 표에서는 머리 줄이 말하므로 숨고, 줄이 카드로 쌓이면 보인다(brain-ds-agents.css). */
  function label(text) {
    return el('span', { cls: 'fb-agents-label', text: text });
  }

  /** 밀리초 → '7.2초' · '12초'(없으면 빈 글). */
  function secs(ms) {
    if (ms === null || ms === undefined) return '';
    var s = Number(ms) / 1000;
    return (s < 10 ? s.toFixed(1) : String(Math.round(s))) + '초';
  }

  /** 왼쪽 직원 줄 하나 — 이름 · 상태 꼬리표 · 한 줄. */
  function navItem(agent, selected, href) {
    var link = el('a', { cls: 'f-nav-item fb-agents-item' + (selected ? ' is-selected' : ''),
                         attrs: { href: href, 'data-ds-agent': agent.key, 'aria-current': selected ? 'page' : null } });
    link.appendChild(icon(agent.icon, 'fb-agents-item__icon'));
    var col = el('span', { cls: 'f-col f-gap4 f-grow' });
    var row = el('span', { cls: 'f-row-nw' });
    row.appendChild(el('span', { cls: 'f-strong', text: agent.label }));
    var badge = tag(agent.tag.text, agent.tag.tone);
    badge.classList.add('f-push');
    row.appendChild(badge);
    col.appendChild(row);
    col.appendChild(el('span', { cls: 'f-small fb-agents-sub', text: agent.sub }));
    link.appendChild(col);
    return link;
  }

  /** 머리 — 이름 · 모델 이름(설정 값) · 상태 꼬리표 · 설명. */
  function head(refs, data) {
    refs.name.textContent = data.label;
    dom.clear(refs.tags);
    if (data.model) refs.tags.appendChild(tag(data.model, ''));
    refs.tags.appendChild(tag(data.status.text, data.status.tone));
    refs.about.textContent = data.about;
  }

  /** 읽는 것 줄 · 도구 표. */
  function reads(list, tbody, data) {
    dom.clear(list);
    data.reads.forEach(function (item) {
      var li = el('li', { cls: 'f-row-nw fb-agents-read' });
      li.appendChild(icon('i-' + item.icon, 'f-i-primary'));
      li.appendChild(el('span', { cls: 'f-col f-gap4', children: [
        el('span', { cls: 'f-strong', text: item.label }), el('span', { cls: 'f-small f-muted', text: item.help })] }));
      list.appendChild(li);
    });
    dom.clear(tbody);
    var words = window.FOMS_DS_WORDS;
    data.tools.forEach(function (tool) {
      var tr = el('tr');
      tr.appendChild(el('td', { cls: 'f-td-nw f-strong', text: words && words.PLAIN[tool.name] ? words.PLAIN[tool.name] : tool.what }));
      tr.appendChild(el('td', { children: [el('span', { cls: 'f-small', text: tool.what })] }));
      tr.appendChild(el('td', { cls: 'f-td-nw', children: [tool.new ? tag('신규', 'primary') : null] }));
      tbody.appendChild(tr);
    });
    var box = tbody.closest('.fb-agents-reads');
    var old = box && box.querySelector('[data-ds-words-more]');
    if (old) box.removeChild(old);
    var more = words && words.details(data.tools.map(function (tool) { return [tool.what, tool.name]; }));
    if (box && more) box.appendChild(more);
  }

  /** 수준 칸 — ADMIN 이고 바꿀 수 있으면 고르기, 아니면 꼬리표. */
  function levelCell(row) {
    if (!row.editable || !row.choices.length) return tag(row.level_label, row.tone);
    var select = el('select', { cls: 'f-select fb-agents-level',
                                attrs: { 'aria-label': row.label + ' 수준', 'data-ds-agents-level': row.key } });
    row.choices.forEach(function (choice) {
      var option = el('option', { text: choice.label, attrs: { value: String(choice.value) } });
      option.selected = choice.value === row.level;
      select.appendChild(option);
    });
    return select;
  }

  /** 2주 승인율 칸 — 결정이 있으면 막대(<progress>) + 비율, 없으면 '—'. */
  function rateCell(rate) {
    var wrap = el('div', { cls: 'f-row-nw' });
    if (!rate || rate.pct === null || rate.pct === undefined) {
      wrap.appendChild(el('span', { cls: 'f-small f-muted', text: '—' }));
      return wrap;
    }
    var bar = el('progress', { cls: 'fb-agents-progress ' + (rate.pct >= 70 ? 'is-success' : 'is-warning'),
                               attrs: { max: '100', value: String(rate.pct), 'aria-label': '2주 승인율' } });
    wrap.appendChild(bar);
    wrap.appendChild(el('span', { cls: 'f-small f-num f-muted', text: rate.pct + '% (' + rate.approved + '/' + rate.decided + ')' }));
    return wrap;
  }

  /** 할 일 표 — 줄마다 이름 · 수준 · 2주 승인율 · 건수 · 메모. */
  function duties(tbody, rows) {
    dom.clear(tbody);
    rows.forEach(function (row) {
      var tr = el('tr', { attrs: { 'data-ds-agents-duty': row.key } });
      var name = el('span', { cls: 'f-row-nw fb-agents-duty-name', children: [el('span', { cls: 'f-strong', text: row.label })] });
      if (row.new) name.appendChild(tag('신규', 'primary'));
      tr.appendChild(el('td', { cls: 'f-td-nw', children: [name] }));
      tr.appendChild(el('td', { cls: 'f-td-nw', children: [levelCell(row)] }));
      var rate = rateCell(row.rate);
      rate.insertBefore(label('2주 승인율'), rate.firstChild);
      tr.appendChild(el('td', { cls: 'f-td-nw', children: [rate] }));
      tr.appendChild(el('td', { cls: 'f-td-num', children: [label('건수'),
        el('span', { text: row.count === null || row.count === undefined ? '—' : String(row.count) })] }));
      tr.appendChild(el('td', { children: row.note ? [el('span', { cls: 'f-small f-muted', text: row.note })] : [] }));
      tbody.appendChild(tr);
    });
  }

  /** 실패 코드 → 쉬운 말(할 일 실행 · 상담 초안 차례). 'send_' 로 시작하면 메모 올리기 실패. */
  var FAILURE_TEXT = {
    ACTION_FAILED: '실행하지 못했습니다', ACTION_PRECONDITION: '주문 상태가 맞지 않았습니다',
    ACTION_BASE_CHANGED: '그사이 주문 내용이 바뀌었습니다', ACTION_NOT_OPEN: '이미 처리된 제안이었습니다',
    ACTION_SHAPE: '입력값이 맞지 않았습니다', ACTION_FORBIDDEN: '처리 권한이 없었습니다',
    claim_expired: '너무 오래 걸려 중단됐습니다', stopped: '중간에 중단됐습니다', error: '초안을 쓰는 중에 오류가 났습니다',
    read_failed: '상담 내용을 읽지 못했습니다', rate_limited: '요청이 몰려 잠시 처리되지 않았습니다',
    api_spend_limit: 'AI 사용 비용 한도를 다 썼습니다', daily_cap_reached: '하루 사용 한도를 다 썼습니다',
    not_verified: '등록한 메모를 확인하지 못했습니다'
  };

  /** 실패 코드 하나 → 화면 말(빈 코드는 빈 글 · 모르는 코드는 '알 수 없는 오류'). */
  function failureText(code) {
    if (!code) return '';
    if (Object.prototype.hasOwnProperty.call(FAILURE_TEXT, code)) return FAILURE_TEXT[code];
    return String(code).indexOf('send_') === 0 ? '메모를 등록하지 못했습니다' : '알 수 없는 오류';
  }

  /** 최근 실패 — 없으면 한 줄 안내. */
  function failures(list, items) {
    dom.clear(list);
    if (!items.length) {
      list.appendChild(el('li', { cls: 'f-small f-muted', text: '지난 2주 동안 실패한 건이 없습니다.' }));
      return;
    }
    items.forEach(function (item) {
      var li = el('li', { cls: 'f-row-nw' });
      li.appendChild(icon('i-cross', 'f-i-danger'));
      li.appendChild(el(item.href ? 'a' : 'span', { text: item.label, attrs: { href: item.href || null } }));
      var tail = [failureText(item.code), item.at].filter(Boolean).join(' · ');
      if (tail) li.appendChild(el('span', { cls: 'f-small f-muted', text: tail }));
      list.appendChild(li);
    });
  }

  /** 시간 · 수 · (ADMIN 만) 비용 한 줄. */
  function usage(box, data) {
    dom.clear(box);
    var parts = [];
    if (Object.prototype.hasOwnProperty.call(data, 'cost')) {
      parts.push(['i-dollar', '지난 ' + data.cost_days + '일 비용 ' + (data.cost || '—')]);
    }
    if (data.avg_ms !== null && data.avg_ms !== undefined) parts.push(['i-time', '평균 ' + secs(data.avg_ms)]);
    if (data.count !== null && data.count !== undefined) {
      parts.push(['', '지난 ' + data.days + '일 ' + data.unit + ' ' + data.count + (data.unit === '실행' ? '번' : '건')]);
    }
    if (!parts.length) parts.push(['i-time', '아직 기록이 없습니다.']);
    parts.forEach(function (part, index) {
      if (index) box.appendChild(el('span', { text: '·', attrs: { 'aria-hidden': 'true' } }));
      if (part[0]) box.appendChild(icon(part[0]));
      box.appendChild(el('span', { text: part[1] }));
    });
  }

  /** 단계 상태 → 아이콘(목업 판 ⑪ — 끝남 초록 체크 · 승인 대기 주황 시계) · 읽어 주는 말. */
  var STEP_ICONS = {
    done: ['i-small-tick', 'f-i-success', '완료'], skipped: ['i-disable', 'f-i-primary', '건너뜀'],
    warn: ['i-warning-sign', 'f-i-warning', '검사에 걸림'], wait: ['i-time', 'f-i-warning', '승인 대기'],
    failed: ['i-cross', 'f-i-danger', '실패']
  };

  /** 실행 기록 하나 — 단계(상태 아이콘) · 모두 걸린 시간 · 만든 제안 수 · 담당(있을 때만). 상담 AI 는 단계 시간이 없다. */
  function trace(refs, run, foot) {
    dom.clear(refs.list);
    refs.foot.textContent = foot || '';
    refs.title.textContent = run && run.at ? '실행 기록(' + run.at + ')' : '실행 기록';
    if (refs.who) {
      refs.who.textContent = run && run.who ? '담당 ' + run.who : '';
      refs.who.hidden = !(run && run.who);
    }
    if (!run) {
      refs.list.appendChild(el('li', { cls: 'f-small f-muted', text: '아직 실행 기록이 없습니다.' }));
      refs.sum.hidden = true;
      return;
    }
    run.steps.forEach(function (step) {
      var li = el('li', { cls: 'fb-agents-step', attrs: { 'data-ds-agents-step': step.state || 'done' } });
      var look = STEP_ICONS[step.state] || STEP_ICONS.done;
      li.appendChild(icon(look[0], look[1]));
      li.appendChild(el('div', { cls: 'f-col f-gap4', children: [
        el('span', { cls: 'f-strong', children: [el('span', { cls: 'f-sr', text: look[2] + ': ' }),
                                                   el('span', { text: step.what })] }),
        step.tool ? el('span', { cls: 'f-small f-muted', text: (window.FOMS_DS_WORDS && window.FOMS_DS_WORDS.PLAIN[step.tool]) || step.tool }) : null,
        step.detail ? el('span', { cls: 'f-small f-muted', text: step.detail }) : null] }));
      li.appendChild(el('span', { cls: 'f-small f-muted f-num', text: run.per_step ? secs(step.ms) : '' }));
      refs.list.appendChild(li);
    });
    var total = run.total_ms === null || run.total_ms === undefined ? '' : '전체 ' + secs(run.total_ms) + ' 걸렸습니다. ';
    refs.text.textContent = total + '결과: ' + run.outcome + '. 만든 업무 제안 ' + run.proposals + '건.' +
      (run.per_step ? '' : ' 단계별 시간은 기록되지 않고 전체 시간만 있습니다.');
    refs.sum.hidden = false;
  }

  window.FOMS_DS_AGENTS_KIT = { navItem: navItem, head: head, reads: reads, duties: duties, failures: failures,
                                usage: usage, trace: trace, secs: secs, failureText: failureText, icon: icon,
                                stepIcons: STEP_ICONS };
})();
