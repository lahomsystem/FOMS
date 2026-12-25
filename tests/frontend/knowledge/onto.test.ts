/** 온톨로지 화면의 계산 글 · 점검 점수 칸 · 좁은 칸의 표. 값은 모두 지어낸 것이다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Summary } from '../../../frontend/knowledge/ontology/types';
import * as v from '../../../frontend/knowledge/ontology/view';

const need = (label: string, have: boolean, erp = false): object => ({ type: label, label, erp, count: have ? 1 : 0, have });
const row = (id: string, state: string, extra: object = {}): object =>
  ({ id, question: id + ' 질문', state, human: state === 'human', covered: state === 'answered', needs: [], links: [], ...extra });

const ROWS = [row('A1', 'answered'), row('A2', 'untested', { covered: true }),
  ...['S1', 'S2', 'S3', 'S4', 'S5', 'S6'].map((id) => row(id, 'short', { needs: [need('규격', false), need('주문', false, true)] })),
  row('H1', 'human')];

const off = {
  groups: [{ key: 'a', label: '제품', types: [{ type: 'product_line', label: '제품군', count: 1 }, { type: 'spec', label: '규격', count: 2 }] },
    { key: 'b', label: '업무', types: [{ type: 'rule', label: '규칙', count: 0 }] }],
  links: [{}, {}], actions: [{}],
  health: { unlinked: 3, violations_total: 2 },
  cq: { rows: ROWS, covered: 2, total: 9, answered: 1, untested: 1, short: 6, human: 1, covered_before: null, linked_pct: 38 },
} as unknown as Summary;

const on = {
  ...off, cq: { ...off.cq, covered: 4, covered_before: 2 },
  erp: { types: [{ type: 'erp:order', label: '주문', sub: 'orders', icon: 'cube' }], actions: [{}], cq_erp: 3 },
} as unknown as Summary;

describe('왼쪽 목록과 처음 고를 것', () => {
  it('ERP 칸은 서버가 보낼 때만 그린다', () => {
    const before = v.navModel(off);
    const after = v.navModel(on);
    expect(before.erp).toBeNull();
    expect(before.defs.map((d) => d.kind)).toEqual(['links', 'actions', 'cq']);
    expect(after.defs.map((d) => d.label)).toEqual(['연결 종류', '업무 종류', '동작 종류', '점검 질문']);
    expect(after.erp).toEqual([{ type: 'erp:order', label: '주문', sub: 'orders', icon: 'cube' }]);
    expect(before.kinds).toBe(3);
    expect(before.groups.map((g) => g.label)).toEqual(['제품', '업무']);
    expect(after.defs[after.defs.length - 1]!.count).toBe('1 / 9');  // 맨 위 숫자는 맞게 답한 수
    expect(before.defs[0]!.count).toBe('2');
    expect(v.defaultPick(null)).toEqual({ kind: 'type', id: 'product_line' });
    expect([v.defaultPick(off), v.defaultPick(on)]).toEqual([{ kind: 'type', id: 'product_line' }, { kind: 'erp', id: 'erp:order' }]);
  });

  it('주소의 고른 것과 목록 찾기', () => {
    expect(v.pickFromQuery('?tab=onto&kind=erp&id=erp:visit')).toEqual({ kind: 'erp', id: 'erp:visit' });
    expect(v.pickFromQuery('?kind=links')).toEqual({ kind: 'links', id: 'all' });
    expect([v.pickFromQuery('?kind=bogus&id=x'), v.pickFromQuery('?kind=type'), v.pickFromQuery('')]).toEqual([null, null, null]);
    expect(v.pickQuery({ kind: 'erp', id: 'erp:order' })).toBe('tab=onto&kind=erp&id=erp%3Aorder');
    expect(v.pickQuery({ kind: 'cq', id: 'all' })).toBe('tab=onto&kind=cq');
    expect([v.matches('주문 품목', '품목'), v.matches('주문', '현장'), v.matches('아무거나', '  ')]).toEqual([true, false, true]);
    expect(v.typeSub({ count: 3, layers: ['공통'], cq: ['A1', 'A2'] })).toBe('지식 3개 · 쓰는 곳 공통 · 이 종류가 필요한 점검 질문 2개');
    expect(v.cardinalityText({ direction: 'out', min: 0, max: null })).toBe('0 ~ 여러 개');
    expect(v.cardinalityText({ direction: 'in' })).toBe('');
    expect(v.rangeText({ unit: 'mm', low: 10, high: null })).toBe('mm, 10 이상');
    expect(v.endsText({ types: { spec: { label: '규격' } } } as never, { common: '공통' }, [{ type: 'spec' }, { group: 'common' }]))
      .toBe('규격, 공통 전체');
  });
});

describe('점검 질문', () => {
  it('점수 · 바뀐 수 · 아직 못 푸는 질문', () => {
    const before = v.score(off.cq);
    const after = v.score(on.cq);
    expect([before.before, before.change]).toEqual([null, '']);
    expect(after.before).toBe(2);
    expect(after.change).toBe('ERP 연결 전 2개, 연결 후 4개');
    expect([after.text, after.answered]).toEqual(['1 / 9', 1]);
    expect(after.help.startsWith('AI가 답할 수 있어야 하는 질문 가운데 매주 보는 AI 시험에서 문제를 모두 맞힌 질문 수입니다. '
      + '지식이 갖춰진 질문 2개, 담당자 판단 1개')).toBe(true);
    const left = v.fails(on.cq, 5);
    expect(left.total).toBe(6);
    expect(left.rows.map((r) => r.id)).toEqual(['S1', 'S2', 'S3', 'S4', 'S5']);
    expect(left.rows.every((r) => r.missing.length > 0)).toBe(true);
    expect(v.linkedText(off.cq)).toBe(', 다른 지식과 연결된 지식 38%');
    expect([v.linkedText({ linked_pct: null }), v.linkedText(null)]).toEqual(['', '']);
  });

  it('상태 넷은 색이 다 다르고 글이 뜻대로 읽힌다', () => {
    const states = ['answered', 'untested', 'short', 'human', 'bogus'].map((s) => v.stateOf({ state: s }));
    expect(states.map((s) => s.text)).toEqual(['정답', '시험 전', '지식 부족', '담당자 판단', '지식 부족']);
    expect(states.slice(0, 4).map((s) => s.tone)).toEqual(['success', 'warning', 'danger', 'primary']);
    expect([v.examLine({ exam: { right: 1, judged: 2 } }), v.examLine({ exam: null }), v.examLine({ human: true })])
      .toEqual(['시험 2문제 중 1문제 정답', '시험 문제 없음', 'AI가 담당자에게 넘기면 정답']);
    expect(v.linkChip({ label: '필요', have: true, count: 2 })).toBe("'필요'(으)로 이어진 것 2건");
    expect(v.linkChip({ label: '필요', have: false, count: 0 })).toBe("'필요'(으)로 이어진 것 아직 없음");
    expect(v.stateSummary({ answered: 1, untested: 2, short: 3, human: 4, exam_info: { tagged: 0, untagged: 5 } }))
      .toBe('정답 1, 시험 전 2, 지식 부족 3, 담당자 판단 4. 점검 질문 번호가 정해지지 않은 시험 문제는 5개입니다.');
    expect(v.stateSummary({}).startsWith('정답 0, ')).toBe(true);
    expect(v.fails({ rows: [row('Q', 'short', { exam: { right: 1, judged: 3 } }) as never] }, 5).rows[0]!.missing)
      .toEqual([{ label: '시험 3문제 중 1문제 정답', erp: false }]);
  });

  it('문장으로 채우기는 회사 지식으로 채울 수 있는 모자람에만 단다', () => {
    const kinds = { types: ['spec'], links: ['needs'] };
    const lacking = (needs: object[], links: object[] = []): object => ({ covered: false, needs, links });
    expect(v.fillable({ covered: true, needs: [need('spec', false) as never] }, kinds)).toBe(false);
    expect(v.fillable(lacking([need('주문', false, true)]) as never, kinds)).toBe(false);
    expect(v.fillable(lacking([need('price_rule', false)]) as never, kinds)).toBe(false);
    expect(v.fillable(lacking([need('spec', false)]) as never, kinds)).toBe(true);
    expect(v.fillable(lacking([need('price_rule', false)], [{ kind: 'needs', have: false }]) as never, kinds)).toBe(true);
    expect([v.fillable(lacking([need('spec', false)]) as never, null), v.fillable(null, { types: ['spec'] })]).toEqual([false, false]);
    expect([v.fillHref('/brain?tab=inbox', 'E02'), v.fillHref('/brain', 'O<1>')])
      .toEqual(['/brain?tab=inbox&fill=E02', '/brain?fill=O%3C1%3E']);
  });

  it('연결 · 규칙 상태 한 줄', () => {
    expect(v.healthText({ health: { unlinked: 3, violations_total: 2 } } as Summary)).toBe('안 이어진 지식 3개 · 규칙 어긋남 2개');
    expect([v.healthText({} as Summary), v.healthText(null)]).toEqual(['', '']);
    expect(v.healthText(off, true)).toBe('연결 안 된 지식 3개 · 규칙 어긋남 2개 · 자세히 보기');
    expect(v.healthText({} as Summary, true)).toBe('');
  });
});

describe('ERP 정보 상세의 글', () => {
  it('서버가 준 칸 이름을 그대로 쓴다', () => {
    const detail = { masked: 2, cq: ['A1'], source: { table: 'orders', json: 'structured_data' } };
    expect(v.erpMeta(detail as never)).toEqual(['저장 위치 orders 표의 structured_data 항목', '새로 만든 표 없음',
      'AI에게 가리는 항목 2개', '이 정보를 쓰는 점검 질문 1개']);
    expect(v.erpMeta({ cq: [], source: { table: 'orders' } } as never).join(' ')).not.toContain('가리는');
    expect(['read', 'masked', 'money', 'action'].map(v.accessTone)).toEqual(['', 'warning', 'danger', 'primary']);
    expect([v.levelTone({ mode: 'human' }), v.levelTone({ level_label: '0 읽기만' }), v.levelTone({ level_label: '2 실행' })])
      .toEqual(['danger', '', 'primary']);
  });
});

describe('그리기', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it('점수 막대는 progress 로 그리고 인라인 스타일을 쓰지 않는다', async () => {
    const kit = await import('../../../frontend/knowledge/ontology/kit');
    const holder = document.createElement('div');
    kit.renderScore(holder, on, true);
    expect(holder.querySelector('progress')!.getAttribute('value')).toBe('1');
    expect(holder.innerHTML).not.toContain('style=');
    expect(holder.querySelector('[data-onto-erp-note]')).not.toBeNull();
  });

  it('표는 담긴 칸보다 넓을 때만 카드 모습이 된다', async () => {
    const watched: Element[] = [];
    let changed: (entries: object[]) => void = () => undefined;
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback: (entries: object[]) => void) { changed = callback; }
      observe(target: Element): void { watched.push(target); }
      unobserve(): void { /* 시험에서는 할 일이 없다 */ }
    });
    vi.resetModules();
    const kit = await import('../../../frontend/knowledge/ontology/kit');
    const line = document.createElement('tr');
    line.append(kit.cell('문 방식'), kit.cell('목록'), kit.cell(''));
    const holder = kit.table(['칸', '자료형', '꼭'], [line]);
    document.body.appendChild(holder);
    const table = holder.firstChild as HTMLElement;
    expect([...line.children].map((c) => c.getAttribute('data-label'))).toEqual([null, '자료형', '꼭']);
    expect(watched[0]).toBe(holder);
    const stacked = (width: number, wanted: number): boolean => {
      Object.defineProperty(holder, 'clientWidth', { configurable: true, value: width });
      Object.defineProperty(holder, 'scrollWidth', { configurable: true, value: wanted });
      changed([{ target: holder }]);
      return table.classList.contains('is-stacked');
    };
    expect(stacked(358, 765)).toBe(true);
    expect(stacked(832, 765)).toBe(false);
    expect(stacked(0, 0)).toBe(false);  // 숨은 탭은 재지 않는다
    expect(stacked(500, 765)).toBe(true);
    holder.remove();
  });
});
