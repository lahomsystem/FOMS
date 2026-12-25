/** 지식 연결 현황의 셈과 글, 점검 질문 칸의 '문장으로 채우기' 링크. */
import { describe, expect, it } from 'vitest';
import { cqTable } from '../../../frontend/knowledge/ontology/detail';
import { effectRows, effectText, renderLinking, splitRows, unlinkedLine, waitLine } from
  '../../../frontend/knowledge/ontology/linking';
import type { Linking, LinkCell } from '../../../frontend/knowledge/ontology/linking';

const MAKER = 'agent:cs_handoff_learning';

function cell(total: number, linked: number, pct: number | null): LinkCell {
  return { new: total, linked, pct };
}

function linking(after = 0, withEffect = true, split?: Record<string, LinkCell>): Linking {
  const data = { unlinked: 12, same_day_split: { [MAKER]: split || { steady_auto: cell(40, 30, 75),
    steady_human: cell(10, 6, 60), batch: cell(0, 0, null), old: cell(70, 20, 28.6) } } } as Record<string, unknown>;
  if (withEffect) {
    data.day_link_effect = { [MAKER]: {
      human: { before: cell(53, 0, 0), after: cell(after, Math.floor(after / 2), after ? 50 : null) },
      auto: { before: cell(80, 60, 75), after: cell(12, 9, 75) } } };
  }
  return data as unknown as Linking;
}

/** 화면에 놓인 차례대로 '태그:글'. */
function lines(data: Linking): string[] {
  const root = document.createElement('div');
  renderLinking(data).forEach((node) => root.appendChild(node));
  return [...root.querySelectorAll('.f-breadcrumbs, h1, p, .f-section-title, thead, td')].map((node) =>
    node.tagName === 'THEAD' ? 'table:' + [...node.querySelectorAll('th')].map((th) => th.textContent).join('|')
      : node.tagName.toLowerCase() + ':' + node.textContent);
}

describe('지식 연결 현황', () => {
  it('새 지식이 없는 갈래는 숨기고 차례를 지킨다', () => {
    const rows = splitRows(linking());
    expect(rows.map((r) => r.label)).toEqual(['평소 · AI가 바로 반영', '평소 · 사람이 승인', '옛 지식(11월 27일 전)']);
    expect(rows[0]).toEqual({ key: 'steady_auto', label: '평소 · AI가 바로 반영', total: 40, linked: 30, pct: '75%' });
    expect(splitRows({} as Linking)).toEqual([]);
    expect(splitRows(null)).toEqual([]);
    const some = splitRows(linking(0, false, { steady_auto: cell(17, 12, 71), steady_human: cell(0, 0, null),
      batch: cell(53, 21, 40), old: cell(0, 0, null) }));
    expect(some.map((r) => [r.key, r.pct])).toEqual([['steady_auto', '71%'], ['steady_human', '—'], ['batch', '40%']]);
  });

  it('켜기 전과 켠 뒤를 견주는 줄과 글을 만든다', () => {
    expect(effectRows(linking(10)).map((r) => [r.label, r.before, r.after])).toEqual([
      ['사람이 승인한 지식', '53개 중 0개(0%)', '10개 중 5개(50%)'],
      ['AI가 바로 반영한 지식(비교)', '80개 중 60개(75%)', '12개 중 9개(75%)']]);
    expect(effectText(cell(0, 0, null))).toBe('0개');
    expect(effectRows(linking(0, false))).toEqual([]);
  });

  it('판정을 기다리는 줄은 서른 개가 되기 전에만 보인다', () => {
    expect(waitLine(linking(7))).toBe('켠 뒤 지식이 30개가 되면 효과를 판정합니다. 지금은 7개입니다.');
    expect(waitLine(linking(29)).endsWith('지금은 29개입니다.')).toBe(true);
    expect(waitLine(linking(30))).toBe('');
    expect(waitLine(linking(0, false))).toBe('');
    expect(unlinkedLine(linking())).toBe('지금 연결 안 된 지식은 12개입니다.');
    expect(unlinkedLine({} as Linking)).toBe('');
    expect(unlinkedLine(null)).toBe('');
  });

  it('시안의 화면 글을 차례대로 그린다', () => {
    const drawn = lines(linking(7));
    const wanted = ['div:온톨로지지식 연결 현황', 'h1:지식 연결 현황', 'p:새 지식이 생긴 그날 다른 지식과 연결됐는지 봅니다.',
      'p:지금 연결 안 된 지식은 12개입니다.', 'table:구분|새 지식|그날 연결|비율', 'p:평소 실력은 위 두 줄로 봅니다.',
      'table:구분|켜기 전(11.27~12.11)|켠 뒤(12.12~)', 'td:사람이 승인한 지식', 'td:53개 중 0개(0%)',
      'td:AI가 바로 반영한 지식(비교)', 'p:낮 연결은 사람이 승인한 지식만 연결합니다. 아랫줄은 낮 연결과 상관없어 비교용입니다.',
      'p:켠 뒤 지식이 30개가 되면 효과를 판정합니다. 지금은 7개입니다.'];
    const at = wanted.map((line) => drawn.indexOf(line));
    expect(at).not.toContain(-1);
    expect(at).toEqual([...at].sort((a, b) => a - b));
    const text = drawn.join('\n');
    expect(text).toContain('span:AI가 상담에서 배운 지식 · 최근 30일');
    expect(text).toContain('span:낮 연결을 켠 효과 · 12월 12일부터');
    expect(text).not.toContain('한꺼번에 들어온 묶음');
  });

  it('서버에 값이 없으면 둘째 표를 숨기고 서른 개가 넘으면 기다리는 줄을 뺀다', () => {
    const none = lines(linking(0, false)).join('\n');
    expect(none).not.toContain('낮 연결');
    expect(none).not.toContain('판정합니다');
    const done = lines(linking(40)).join('\n');
    expect(done).toContain('낮 연결을 켠 효과');
    expect(done).not.toContain('판정합니다');
    const empty = lines(linking(0, false, {})).join('\n');
    expect(empty).toContain('p:최근 30일 안에 상담에서 배운 지식이 없습니다.');
    expect(empty).not.toContain('table:구분|새 지식');
  });
});

describe('점검 질문 표', () => {
  const cq = { covered: 0, total: 1, rows: [{ id: 'q1', question: '무엇이 있나요', covered: false, links: [],
    needs: [{ type: 'spec', label: '규격', erp: false, count: 0, have: false }] }] };

  function drawn(fill?: { url: string; kinds: { types: string[]; links: string[] } } | null): HTMLElement {
    const root = document.createElement('div');
    root.appendChild(cqTable(cq, null, fill));
    return root;
  }

  it('채울 수 있는 화면에서만 질문 뒤에 채우기 링크가 붙는다', () => {
    expect(drawn(null).querySelector('[data-ds-onto-fill]')).toBeNull();
    expect(drawn({ url: '/brain?tab=inbox', kinds: { types: [], links: [] } }).querySelector('[data-ds-onto-fill]')).toBeNull();
    const link = drawn({ url: '/brain?tab=inbox', kinds: { types: ['spec'], links: [] } }).querySelector('[data-ds-onto-fill]')!;
    expect(link.getAttribute('data-ds-onto-fill')).toBe('q1');
    expect(link.textContent).toBe('문장으로 채우기');
    expect(link.getAttribute('href')).toBe('/brain?tab=inbox&fill=q1');
  });
});
