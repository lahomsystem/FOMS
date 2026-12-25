/** 지식 상세 화면 — 연결 그림의 계산과 제안 단추. 옛 파일을 돌리던 시험을 새 자리에서 같은 값으로 본다. */
import { beforeEach, describe, expect, test, vi } from 'vitest';

import { aroundElements, aroundParams, chipModel, listRows, related, toggleKind } from '../../../frontend/knowledge/item/graph-view';
import { DISPLAY, fakeFetch, log, pageHtml, replies, settle } from './item-page';

const press = (selector: string) => { document.querySelector<HTMLElement>(selector)!.click(); };
const text = (selector: string) => document.querySelector(selector)!.textContent;
const posts = () => log.filter((row) => (row as unknown[])[0] === 'fetch' && (row as unknown[])[1] === 'POST') as string[][];

async function openPage(save: string): Promise<void> {
  window.location.hash = '';
  document.body.innerHTML = pageHtml(false, save);
  vi.resetModules();
  await import('../../../frontend/knowledge/item/main');
}

async function send(reason: string): Promise<void> {
  document.querySelector<HTMLTextAreaElement>('[name="reason"]')!.value = reason;
  document.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
  await settle();
}

beforeEach(() => {
  log.length = 0;
  replies.length = 0;
  fakeFetch();
});

describe('연결 그림 계산', () => {
  const start = { key: 'common/door', name: '문짝', type: 'product_line', status: 'active' };
  const items = [{ key: 'common/slide', name: '미닫이', type: 'product_line', status: 'retired', depth: 2, via: ['requires'] },
                 { key: 'common/fit', name: '맞춤', type: 'build_rule', status: 'draft', stale: true, depth: 1, via: ['applies_to'] }];
  const edges = [{ kind: 'applies_to', from: 'common/fit', to: 'common/door' }, { kind: 'requires', from: 'common/fit', to: 'common/slide' }];
  const order = ['applies_to', 'requires', 'excludes'];

  test('요소 · 선', () => {
    const els = aroundElements({ start, items, edges }, DISPLAY);
    const node = (id: string) => els.find((e) => e.data.id === id)!;
    expect(node('common/door').classes).toBe('is-start');
    expect(node('common/door').data.color).toBe('#1d4ed8');
    expect(node('common/fit').classes).toBe('is-depth1 is-draft is-stale');
    expect(node('common/slide').classes).toBe('is-depth2 is-retired');
    expect(els.find((e) => e.group === 'edges')!.data).toEqual({ id: 'applies_to:common/fit>common/door', source: 'common/fit',
      target: 'common/door', kind: 'applies_to', color: '#2563eb', label: '적용' });
  });

  test('종류 칩 · 밝게 볼 키 · 목록 차례 · 물음 글', () => {
    const shown = (active: string[]) => chipModel({ requires: 1, applies_to: 3 }, DISPLAY, active, order);
    expect(shown([]).map((c) => [c.kind, c.count, c.on])).toEqual([['applies_to', 3, true], ['requires', 1, true]]);
    expect(shown(['requires']).map((c) => [c.kind, c.on])).toEqual([['applies_to', false], ['requires', true]]);
    expect(toggleKind([], 'requires', order)).toEqual(['applies_to', 'excludes']);
    expect(toggleKind(['applies_to'], 'requires', order)).toEqual(['applies_to', 'requires']);
    expect(toggleKind(['requires'], 'requires', order)).toEqual(['requires']);
    expect(toggleKind(['applies_to'], 'applies_to', order)).toEqual(['applies_to']);
    expect(toggleKind(['applies_to', 'requires'], 'excludes', order)).toEqual([]);
    expect(related(edges, 'common/fit')).toEqual(['common/door', 'common/fit', 'common/slide']);
    expect(related(edges, 'common/slide')).toEqual(['common/fit', 'common/slide']);
    expect(listRows({ items }).map((row) => row.key)).toEqual(['common/fit', 'common/slide']);
    expect(aroundParams({ key: 'calc:a b', depth: 2, kinds: ['requires', 'applies_to'], limit: 60 }))
      .toBe('key=calc%3Aa%20b&kinds=requires,applies_to&depth=2&limit=60');
    expect(aroundParams({ key: 'common/door', depth: 5 })).toBe('key=common%2Fdoor&depth=1');
  });
});

describe('제안 단추', () => {
  test('단추 글은 글 고침만 [저장], 경고 뒤에는 [그래도 저장]이고 ack 를 보낸다', async () => {
    await openPage('저장');
    const label = () => text('[data-brain-propose-submit]');
    press('[data-brain-propose-open="propose_retire"]');
    expect(label()).toBe('승인 요청');
    press('[data-brain-propose-open="propose_delete"]');
    expect(label()).toBe('승인 요청');
    press('[data-brain-propose-open="propose_edit"]');
    expect(label()).toBe('저장');
    document.querySelector<HTMLTextAreaElement>('[name="text"]')!.value = '새 글';
    replies.push({ status: 200, body: { success: true, data: { message: '확인해 주세요.', ask: true, warnings: ['경고'] }, error: null } });
    await send('바로잡기');
    expect(label()).toBe('그래도 저장');
    await send('바로잡기');
    expect(JSON.parse(posts()[1]![3]!)).toMatchObject({ ack: true, direct: true, after: { text: '새 글' } });
  });

  test('삭제 · 사용 중지의 안내 글은 AI 와 직원이 더 쓸 수 없다고 적고, 열기만 해서는 보내지 않는다', async () => {
    await openPage('승인 요청');
    press('[data-brain-propose-open="propose_delete"]');
    expect(text('[data-brain-propose-title]'))
      .toBe('승인되면 AI와 직원 모두 이 지식을 더 이상 쓸 수 없습니다. 연결도 해제되고, 변경 이력은 남습니다.');
    expect(document.querySelector('form')!.hidden).toBe(false);
    expect(document.querySelector<HTMLElement>('[data-brain-propose-fields]')!.hidden).toBe(true);
    press('[data-brain-propose-open="propose_retire"]');
    expect(text('[data-brain-propose-title]')).toBe('승인되면 AI가 이 지식을 더 이상 쓰지 않습니다.');
    expect(posts()).toEqual([]);
  });

  test('보내기가 거절되면 문제 줄을 칸 이름표와 해요체로 보인다', async () => {
    await openPage('승인 요청');
    press('[data-brain-propose-open="propose_edit"]');
    document.querySelector<HTMLInputElement>('[name="width"]')!.value = '9000';
    replies.push({ status: 400, body: { success: false, error: '보낼 수 없습니다.',
                                        data: { problems: ['payload.lead_days: 제작 기간 — 1 ~ 180일 안이어야 한다'] } } });
    await send('치수');
    expect(text('[data-brain-propose-status]')).toBe('보낼 수 없습니다. (제작 기간: 1 ~ 180일 안이어야 합니다)');
    expect(document.querySelector('form')!.hidden).toBe(false);
  });
});
