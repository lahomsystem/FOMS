/**
 * AI 직원 화면 그리기 부품. 왼쪽 직원 줄 · 머리 · 읽는 것 · 도구 · 할 일 표(수준 · 2주 승인율 막대 · 건수 · 메모) · 최근 실패 ·
 * 시간 · 비용 · 실행 기록을 요소로 만든다. 글은 textContent 만 · 막대는 <progress>(인라인 스타일 없음) · 수준 고르기는 <select>.
 */

import { clear, el } from '../shell/dom';
import { icon } from '../shell/icon';
import { details, plain } from '../shell/words';
import type { AgentDetail, AgentItem, Duty, Failure, HeadRefs, Rate, Run, RunStep, TraceRefs, Usage } from './types';

/** 수준 꼬리표 색 갈래(화면 CSS .fb-tone-*) — 0 읽기만 · 1 초안 · 2 제안. */
const LEVEL_TONES: Record<string, boolean> = { read: true, draft: true, propose: true };

/** 꼬리표 — tone: primary · success · warning · danger · read · draft · propose(없으면 바탕만). */
function tag(text: string, tone: string): HTMLSpanElement {
  const cls = !tone ? '' : (LEVEL_TONES[tone] ? ' fb-tone-' + tone : ' f-tag-' + tone);
  return el('span', { cls: 'f-tag f-tag-minimal' + cls, text: text });
}

/** 칸 이름표 — 넓은 표에서는 머리 줄이 말하므로 숨고, 줄이 카드로 쌓이면 보인다(brain-ds-agents.css). */
function label(text: string): HTMLSpanElement {
  return el('span', { cls: 'fb-agents-label', text: text });
}

/** 밀리초 → '7.2초' · '12초'(없으면 빈 글). */
export function secs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return '';
  const s = Number(ms) / 1000;
  return (s < 10 ? s.toFixed(1) : String(Math.round(s))) + '초';
}

/** 왼쪽 직원 줄 하나 — 이름 · 상태 꼬리표 · 한 줄. */
export function navItem(agent: AgentItem, selected: boolean, href: string): HTMLAnchorElement {
  const link = el('a', { cls: 'f-nav-item fb-agents-item' + (selected ? ' is-selected' : ''),
                       attrs: { href: href, 'data-ds-agent': agent.key, 'aria-current': selected ? 'page' : null } });
  link.appendChild(icon(agent.icon.replace(/^i-/, ''), 'fb-agents-item__icon'));
  const col = el('span', { cls: 'f-col f-gap4 f-grow' });
  const row = el('span', { cls: 'f-row-nw' });
  row.appendChild(el('span', { cls: 'f-strong', text: agent.label }));
  const badge = tag(agent.tag.text, agent.tag.tone);
  badge.classList.add('f-push');
  row.appendChild(badge);
  col.appendChild(row);
  col.appendChild(el('span', { cls: 'f-small fb-agents-sub', text: agent.sub }));
  link.appendChild(col);
  return link;
}

/** 머리 — 이름 · 모델 이름(설정 값) · 상태 꼬리표 · 설명. */
export function head(refs: HeadRefs, data: AgentDetail): void {
  refs.name.textContent = data.label;
  clear(refs.tags);
  if (data.model) refs.tags.appendChild(tag(data.model, ''));
  refs.tags.appendChild(tag(data.status.text, data.status.tone));
  refs.about.textContent = data.about;
}

/** 읽는 것 줄 · 도구 표. */
export function reads(list: Element, tbody: Element, data: AgentDetail): void {
  clear(list);
  data.reads.forEach(function (item) {
    const li = el('li', { cls: 'f-row-nw fb-agents-read' });
    li.appendChild(icon(item.icon, 'f-i-primary'));
    li.appendChild(el('span', { cls: 'f-col f-gap4', children: [
      el('span', { cls: 'f-strong', text: item.label }), el('span', { cls: 'f-small f-muted', text: item.help })] }));
    list.appendChild(li);
  });
  clear(tbody);
  data.tools.forEach(function (tool) {
    const tr = el('tr');
    tr.appendChild(el('td', { cls: 'f-td-nw f-strong', text: plainOr(tool.name, tool.what) }));
    tr.appendChild(el('td', { children: [el('span', { cls: 'f-small', text: tool.what })] }));
    tr.appendChild(el('td', { cls: 'f-td-nw', children: [tool.new ? tag('신규', 'primary') : null] }));
    tbody.appendChild(tr);
  });
  const box = tbody.closest('.fb-agents-reads');
  const old = box && box.querySelector('[data-ds-words-more]');
  if (old) box.removeChild(old);
  const more = details(data.tools.map(function (tool) { return [tool.what, tool.name] as const; }));
  if (box && more) box.appendChild(more);
}

/** 수준 칸 — ADMIN 이고 바꿀 수 있으면 고르기, 아니면 꼬리표. */
function levelCell(row: Duty): HTMLElement {
  if (!row.editable || !row.choices.length) return tag(row.level_label, row.tone);
  const select = el('select', { cls: 'f-select fb-agents-level',
                              attrs: { 'aria-label': row.label + ' 수준', 'data-ds-agents-level': row.key } });
  row.choices.forEach(function (choice) {
    const option = el('option', { text: choice.label, attrs: { value: String(choice.value) } });
    option.selected = choice.value === row.level;
    select.appendChild(option);
  });
  return select;
}

/** 2주 승인율 칸 — 결정이 있으면 막대(<progress>) + 비율, 없으면 '—'. */
function rateCell(rate: Rate | null): HTMLDivElement {
  const wrap = el('div', { cls: 'f-row-nw' });
  if (!rate || rate.pct === null || rate.pct === undefined) {
    wrap.appendChild(el('span', { cls: 'f-small f-muted', text: '—' }));
    return wrap;
  }
  const bar = el('progress', { cls: 'fb-agents-progress ' + (rate.pct >= 70 ? 'is-success' : 'is-warning'),
                             attrs: { max: '100', value: String(rate.pct), 'aria-label': '2주 승인율' } });
  wrap.appendChild(bar);
  wrap.appendChild(el('span', { cls: 'f-small f-num f-muted', text: rate.pct + '% (' + rate.approved + '/' + rate.decided + ')' }));
  return wrap;
}

/** 할 일 표 — 줄마다 이름 · 수준 · 2주 승인율 · 건수 · 메모. */
export function duties(tbody: Element, rows: Duty[]): void {
  clear(tbody);
  rows.forEach(function (row) {
    const tr = el('tr', { attrs: { 'data-ds-agents-duty': row.key } });
    const name = el('span', { cls: 'f-row-nw fb-agents-duty-name', children: [el('span', { cls: 'f-strong', text: row.label })] });
    if (row.new) name.appendChild(tag('신규', 'primary'));
    tr.appendChild(el('td', { cls: 'f-td-nw', children: [name] }));
    tr.appendChild(el('td', { cls: 'f-td-nw', children: [levelCell(row)] }));
    const rate = rateCell(row.rate);
    rate.insertBefore(label('2주 승인율'), rate.firstChild);
    tr.appendChild(el('td', { cls: 'f-td-nw', children: [rate] }));
    tr.appendChild(el('td', { cls: 'f-td-num', children: [label('건수'),
      el('span', { text: row.count === null || row.count === undefined ? '—' : String(row.count) })] }));
    tr.appendChild(el('td', { children: row.note ? [el('span', { cls: 'f-small f-muted', text: row.note })] : [] }));
    tbody.appendChild(tr);
  });
}

/** 실패 코드 → 쉬운 말(할 일 실행 · 상담 초안 차례). 'send_' 로 시작하면 메모 올리기 실패. */
const FAILURE_TEXT: Record<string, string> = {
  ACTION_FAILED: '실행하지 못했습니다', ACTION_PRECONDITION: '주문 상태가 맞지 않았습니다',
  ACTION_BASE_CHANGED: '그사이 주문 내용이 바뀌었습니다', ACTION_NOT_OPEN: '이미 처리된 제안이었습니다',
  ACTION_SHAPE: '입력값이 맞지 않았습니다', ACTION_FORBIDDEN: '처리 권한이 없었습니다',
  claim_expired: '너무 오래 걸려 중단됐습니다', stopped: '중간에 중단됐습니다', error: '초안을 쓰는 중에 오류가 났습니다',
  read_failed: '상담 내용을 읽지 못했습니다', rate_limited: '요청이 몰려 잠시 처리되지 않았습니다',
  api_spend_limit: 'AI 사용 비용 한도를 다 썼습니다', daily_cap_reached: '하루 사용 한도를 다 썼습니다',
  not_verified: '등록한 메모를 확인하지 못했습니다'
};

/** 실패 코드 하나 → 화면 말(빈 코드는 빈 글 · 모르는 코드는 '알 수 없는 오류'). */
export function failureText(code: string | null | undefined): string {
  if (!code) return '';
  if (Object.prototype.hasOwnProperty.call(FAILURE_TEXT, code)) return FAILURE_TEXT[code]!;
  return String(code).indexOf('send_') === 0 ? '메모를 등록하지 못했습니다' : '알 수 없는 오류';
}

/** 최근 실패 — 없으면 한 줄 안내. */
export function failures(list: Element, items: Failure[]): void {
  clear(list);
  if (!items.length) {
    list.appendChild(el('li', { cls: 'f-small f-muted', text: '지난 2주 동안 실패한 건이 없습니다.' }));
    return;
  }
  items.forEach(function (item) {
    const li = el('li', { cls: 'f-row-nw' });
    li.appendChild(icon('cross', 'f-i-danger'));
    li.appendChild(el(item.href ? 'a' : 'span', { text: item.label, attrs: { href: item.href || null } }));
    const tail = [failureText(item.code), item.at].filter(Boolean).join(' · ');
    if (tail) li.appendChild(el('span', { cls: 'f-small f-muted', text: tail }));
    list.appendChild(li);
  });
}

/** 시간 · 수 · (ADMIN 만) 비용 한 줄. */
export function usage(box: Element, data: Usage): void {
  clear(box);
  const parts: [string, string][] = [];
  if (Object.prototype.hasOwnProperty.call(data, 'cost')) {
    parts.push(['dollar', '지난 ' + data.cost_days + '일 비용 ' + (data.cost || '—')]);
  }
  if (data.avg_ms !== null && data.avg_ms !== undefined) parts.push(['time', '평균 ' + secs(data.avg_ms)]);
  if (data.count !== null && data.count !== undefined) {
    parts.push(['', '지난 ' + data.days + '일 ' + data.unit + ' ' + data.count + (data.unit === '실행' ? '번' : '건')]);
  }
  if (!parts.length) parts.push(['time', '아직 기록이 없습니다.']);
  parts.forEach(function (part, index) {
    if (index) box.appendChild(el('span', { text: '·', attrs: { 'aria-hidden': 'true' } }));
    if (part[0]) box.appendChild(icon(part[0]));
    box.appendChild(el('span', { text: part[1] }));
  });
}

/** 사전에 있는 이름이면 쉬운 말, 없으면 `other`. */
function plainOr(name: string, other: string): string {
  const said = plain(name);
  return said === '—' || said === '관리용 이름' ? other : said;
}

/** 단계 상태 → 아이콘(끝남 초록 체크 · 승인 대기 주황 시계) · 색 · 읽어 주는 말. */
const STEP_ICONS: Record<string, [string, string, string]> = {
  done: ['small-tick', 'f-i-success', '완료'], skipped: ['disable', 'f-i-primary', '건너뜀'],
  warn: ['warning-sign', 'f-i-warning', '검사에 걸림'], wait: ['time', 'f-i-warning', '승인 대기'],
  failed: ['cross', 'f-i-danger', '실패']
};

/** 실행 기록 머리의 '담당' — 이름이 있을 때만. */
function paintWho(node: HTMLElement | null, run: Run | null): void {
  if (!node) return;
  node.textContent = run && run.who ? '담당 ' + run.who : '';
  node.hidden = !(run && run.who);
}

/** 단계 하나 — 상태 아이콘 · 한 일 · 도구 · 자세한 말 · 걸린 시간. */
function stepNode(step: RunStep, perStep: boolean): HTMLLIElement {
  const li = el('li', { cls: 'fb-agents-step', attrs: { 'data-ds-agents-step': step.state || 'done' } });
  const look = STEP_ICONS[step.state as string] || STEP_ICONS.done!;
  li.appendChild(icon(look[0], look[1]));
  li.appendChild(el('div', { cls: 'f-col f-gap4', children: [
    el('span', { cls: 'f-strong', children: [el('span', { cls: 'f-sr', text: look[2] + ': ' }),
                                               el('span', { text: step.what })] }),
    step.tool ? el('span', { cls: 'f-small f-muted', text: plainOr(step.tool, step.tool) }) : null,
    step.detail ? el('span', { cls: 'f-small f-muted', text: step.detail }) : null] }));
  li.appendChild(el('span', { cls: 'f-small f-muted f-num', text: perStep ? secs(step.ms) : '' }));
  return li;
}

/** 실행 기록 하나 — 단계(상태 아이콘) · 모두 걸린 시간 · 만든 제안 수 · 담당(있을 때만). 상담 AI 는 단계 시간이 없다. */
export function trace(refs: TraceRefs, run: Run | null, foot?: string | null): void {
  clear(refs.list);
  refs.foot.textContent = foot || '';
  refs.title.textContent = run && run.at ? '실행 기록(' + run.at + ')' : '실행 기록';
  paintWho(refs.who, run);
  if (!run) {
    refs.list.appendChild(el('li', { cls: 'f-small f-muted', text: '아직 실행 기록이 없습니다.' }));
    refs.sum.hidden = true;
    return;
  }
  run.steps.forEach(function (step) {
    refs.list.appendChild(stepNode(step, run.per_step));
  });
  const total = run.total_ms === null || run.total_ms === undefined ? '' : '전체 ' + secs(run.total_ms) + ' 걸렸습니다. ';
  refs.text.textContent = total + '결과: ' + run.outcome + '. 만든 업무 제안 ' + run.proposals + '건.' +
    (run.per_step ? '' : ' 단계별 시간은 기록되지 않고 전체 시간만 있습니다.');
  refs.sum.hidden = false;
}
