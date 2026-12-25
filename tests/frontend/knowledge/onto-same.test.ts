/** 온톨로지의 그리기 조각과 유형 지도가 옛 화면과 똑같이 그리고 똑같이 움직이는지 본다. */
import { describe, expect, it } from 'vitest';
import * as kit from '../../../frontend/knowledge/ontology/kit';
import * as view from '../../../frontend/knowledge/ontology/view';
import { oldFunctions, Picker } from './old-screen';

oldFunctions('FOMS_BRAIN_DOM', 'brain-view.js', 'brain-dom.js');
oldFunctions('FOMS_DS_WORDS', 'ds/ds-words.js');
oldFunctions('FOMS_DS_ONTO_VIEW', 'ds/ds-onto-view.js');
const oldKit = oldFunctions('FOMS_DS_ONTO_KIT', 'ds/ds-onto-kit.js');

type Draw = Record<string, (...given: never[]) => unknown>;
const newKit = kit as unknown as Draw;
const call = (screen: Draw, name: string, ...given: unknown[]): unknown => screen[name]!(...(given as never[]));

/** 옛 부품과 새 부품에 같은 자리를 주고 그린 결과를 견준다. */
function both(draw: (screen: Draw, holder: HTMLElement) => void): string {
  const [before, after] = [oldKit as unknown as Draw, newKit].map((screen) => {
    const holder = document.createElement('div');
    draw(screen, holder);
    return holder.innerHTML;
  });
  expect(after).toBe(before);
  return after!;
}

function summary(pick: Picker): Parameters<typeof view.navModel>[0] {
  const rows = Array.from({ length: pick.number(8) }, (_, n) => ({
    id: 'Q' + n, question: '질문 ' + n, state: pick.one(['answered', 'untested', 'short', 'human']), human: pick.one([true, false]),
    covered: pick.one([true, false]), needs: pick.some([{ label: '규격', have: false, erp: true, count: 0 },
      { label: '문', have: false, erp: false, count: 0 }, { label: '있음', have: true, erp: false, count: 1 }], 3),
    links: pick.some([{ kind: 'needs', label: '필요', have: false, count: 0 }], 1),
  }));
  return {
    groups: [{ key: 'a', label: '묶음', types: [{ type: 'spec', label: '규격 <b>', count: pick.number(9) },
      { type: 'door', label: '문', count: 0 }] }],
    links: [{ kind: 'x' }], actions: [{ name: 'a' }],
    health: pick.one([undefined, { unlinked: pick.number(9), violations_total: pick.number(3) }]),
    cq: { rows, covered: pick.number(9), total: rows.length, answered: pick.number(rows.length + 1),
      covered_before: pick.one([null, 1]), linked_pct: pick.one([null, 30]) },
    erp: pick.one([undefined, { types: [{ type: 'erp:order', label: '주문', sub: pick.one(['orders', '']), icon: 'cube' }],
      actions: [], cq_erp: pick.number(5) }]),
  } as unknown as Parameters<typeof view.navModel>[0];
}

const box = (holder: HTMLElement): HTMLElement => holder.appendChild(document.createElement('div'));

describe('그리기 조각', () => {
  it('꼬리표 · 코드 글 · 표 · 칸 · 탭 · 길 표시 · 머리가 같다', () => {
    const html = both((screen, holder) => {
      const node = (name: string, ...given: unknown[]): Node => call(screen, name, ...given) as Node;
      holder.appendChild(node('tag', '새', 'primary', { extra: 'f-push', icon: 'cube' }));
      holder.appendChild(node('tag', '속', '', { solid: true }));
      holder.appendChild(node('small', '작게', 'f-push'));
      for (const text of ['orders.structured_data/a_b,c', '...', '', null, 7]) holder.appendChild(node('code', text, 'x'));
      const cells = [null, undefined, '', 0, '값', document.createElement('b')].map((v, n) => node('cell', v, n % 2 ? 'c' : ''));
      const row = document.createElement('tr');
      row.append(...cells);
      holder.appendChild(node('table', ['가', '나', '', '라', '마', '바'], [row]));
      holder.appendChild(node('section', '제목', [node('small', '덧')], node('emptyLine', '비었다'), node('small', '더')));
      holder.appendChild(node('section', '제목', null, node('emptyLine', '비었다')));
      const [bar, body] = call(screen, 'tabs', [{ key: 'a', label: '하나', nodes: [node('small', '1'), null] },
        { key: 'b', label: '둘', nodes: [] }], 'a') as HTMLElement[];
      holder.append(bar!, body!);
      (bar!.lastChild as HTMLElement).click();
      bar!.click();
      holder.appendChild(node('crumbs', [{ text: '온톨로지', kind: 'home' }, { text: '중간' }, { text: '지금', kind: 'type' }]));
      holder.appendChild(node('header', { typeText: '유형', typeIcon: 'cube', title: '제목', tags: [node('tag', 't'), null] }));
      holder.appendChild(node('header', { typeText: '유형', typeIcon: 'cube', title: '제목' }));
    });
    expect(html).toContain('<wbr>');
  });

  it('왼쪽 목록 · 고른 줄 · 찾기가 같다', () => {
    const pick = new Picker(7);
    for (let turn = 0; turn < 60; turn += 1) {
      const model = view.navModel(summary(pick));
      const chosen = pick.one([null, { kind: 'type', id: 'spec' }, { kind: 'type', id: 'door' }, { kind: 'erp', id: 'erp:order' },
        { kind: 'cq', id: 'all' }, { kind: 'type', id: 'none' }]);
      const second = pick.one([null, { kind: 'links', id: 'all' }]);
      const query = pick.one(['', '  ', '규격', '문', '묶음', '없는말', '점검']);
      both((screen, holder) => {
        const nav = box(holder);
        call(screen, 'renderNav', nav, model);
        call(screen, 'markNav', nav, chosen);
        call(screen, 'setGroup', nav, 'a', turn % 2 === 0);
        call(screen, 'setGroup', nav, 'none', true);
        call(screen, 'markNav', nav, second);
        call(screen, 'filterNav', nav, query);
        call(screen, 'markNav', nav, chosen);
      });
    }
  });

  it('점검 점수 칸이 같다', () => {
    const pick = new Picker(11);
    for (let turn = 0; turn < 80; turn += 1) {
      const given = summary(pick);
      const more = pick.one([true, false, undefined]);
      both((screen, holder) => call(screen, 'renderScore', box(holder), given, more));
    }
  });

  it('원본 위치 칸이 같다', () => {
    const detail = { label: '주문', actions: [{}, {}], read_note: '읽는 법',
      source: { text: 'orders', read_path: '', history: '이력' } };
    for (const given of [detail, { label: '방문', actions: [] }, { ...detail, source: { read_path: '길' } }, null, undefined]) {
      both((screen, holder) => call(screen, 'renderSource', box(holder), given));
    }
    call(newKit, 'renderSource', null, detail);
  });
});
