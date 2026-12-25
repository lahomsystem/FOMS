/** 다시 확인 보기의 연결 줄 — 줄 글 · 단추 · 보내는 값 · 상태 글. 지어낸 자료만. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { startRecheck } from '../../../frontend/knowledge/inbox/recheck';
import { draw, serve, type Answer, type Sent } from './inbox-views-page';

const TEXT_ROW = { kind: 'applies_to', from: 'common/test-rule', to: 'common/test-door', version: 1, reason: 'from_text',
  from_name: '합성 문 규칙', to_name: '합성 여닫이문', kind_label: '적용', line: "이은 뒤 '합성 문 규칙' 글이 바뀌었어요.",
  then: '합성 옛 글', now: '합성 새 글', close_only: false, open: false };
const RETIRED_ROW = { ...TEXT_ROW, from: 'common/test-old', from_name: '합성 옛 규칙', reason: 'from_retired',
  line: "'합성 옛 규칙' 지식이 은퇴했어요. 이 연결도 닫을까요?", then: '', now: '', close_only: true };

const answer = (links: unknown[], total: number): Answer => ({ data: { items: [], links,
  counts: { overdue: 0, soon: 0, total: 0, line: `다시 볼 연결 ${total}개(오늘 ${links.length}개)`,
    links: { total, today: links.length, decided: 0, cap: 10 } } } });

async function open(links: unknown[], total: number, post?: Answer): Promise<Sent[]> {
  const sent = serve({ 'GET /api/brain/recheck': [answer(links, total)],
    'POST /api/brain/recheck/link': [post || { data: {} }] });
  vi.spyOn(window.performance, 'now').mockReturnValue(100);
  vi.spyOn(window, 'setTimeout').mockReturnValue(0 as unknown as ReturnType<typeof setTimeout>);
  startRecheck(draw('recheck'));
  await flush();
  return sent;
}

const flush = async (): Promise<void> => { for (let i = 0; i < 10; i += 1) await Promise.resolve(); };
const all = (selector: string): Element[] => [...document.querySelectorAll(selector)];
const text = (selector: string): string | null => document.querySelector(selector)?.textContent ?? null;
const rows = (): string[][] => all('[data-recheck-link]').map((row) => [...row.children].map((node) => node.textContent!));

async function keep(): Promise<void> {
  document.querySelector<HTMLElement>('[data-link-answer="keep"]')!.click();
  await flush();
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('연결 줄', () => {
  it('줄 글과 단추를 그리고 그대로 두기를 보낸다', async () => {
    const sent = await open([TEXT_ROW, RETIRED_ROW], 2);
    const [first, second] = rows();
    expect(first!.slice(0, 4)).toEqual(['합성 문 규칙적용 대상: 합성 여닫이문', "이은 뒤 '합성 문 규칙' 글이 바뀌었어요.",
      '연결 당시 내용: 합성 옛 글', '현재 내용: 합성 새 글']);
    expect(second!.slice(0, 2)).toEqual(['합성 옛 규칙적용 대상: 합성 여닫이문', "'합성 옛 규칙' 지식이 은퇴했어요. 이 연결도 닫을까요?"]);
    expect(second!.some((line) => line.startsWith('연결 당시 내용'))).toBe(false);
    expect(all('[data-recheck-link]').map((row) => [...row.querySelectorAll('[data-link-answer]')]
      .map((b) => [b.textContent, b.getAttribute('data-link-answer')])))
      .toEqual([[['연결 유지', 'keep'], ['연결 해제', 'close']], [['연결 해제', 'close']]]);
    expect(text('[data-ds-recheck-line]')).toBe('다시 볼 연결 2개(오늘 2개)');
    expect(document.querySelector('[data-recheck-links-done]')).toBeNull();
    expect(all('[data-ds-count="recheck"]').map((node) => node.textContent)).toEqual(['2']);
    await keep();
    expect(sent.filter((one) => one.method === 'POST')).toEqual([{ method: 'POST', url: '/api/brain/recheck/link',
      body: { kind: 'applies_to', from: 'common/test-rule', to: 'common/test-door', version: 1, answer: 'keep', view_ms: 0 } }]);
    expect(text('[data-recheck-status]')).toBe('연결을 유지했습니다. 내용이 또 바뀌면 다시 확인 목록에 올립니다.');
  });

  it('화면이 낡았으면 다시 불러온다고 알린다', async () => {
    await open([TEXT_ROW], 1, { error: '바뀜', data: { code: 'BRAIN_BASE_CHANGED', current_version: 2 } });
    await keep();
    expect(text('[data-recheck-status]')).toBe('그사이 연결이 바뀌었습니다. 목록을 다시 불러옵니다.');
  });

  it('오늘 몫을 다 보면 내일 다시 보여 준다는 한 줄이 남는다', async () => {
    await open([], 5);
    expect(rows()).toEqual([]);
    expect(text('[data-recheck-links-done]')).toBe('오늘 확인할 연결은 모두 확인했습니다. 내일 다시 보여 드립니다.');
  });
});
