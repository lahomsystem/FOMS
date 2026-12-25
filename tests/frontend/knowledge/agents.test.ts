/** AI 직원 화면 부품이 화면 말과 켜는 약속을 지키는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { startGrow, verdictText } from '../../../frontend/knowledge/agents/grow';
import { failureText } from '../../../frontend/knowledge/agents/kit';
import { startMarks } from '../../../frontend/knowledge/agents/marks';

afterEach(() => vi.unstubAllGlobals());

describe('AI 직원 화면', () => {
  it('최근 실패의 코드는 쉬운 말로만 보인다', () => {
    const codes = ['ACTION_FAILED', 'ACTION_PRECONDITION', 'claim_expired', 'read_failed', 'send_provider_error',
      'SOMETHING_NEW', '', null];
    const said = codes.map(failureText);
    expect(said).toEqual(['실행하지 못했습니다', '주문 상태가 맞지 않았습니다', '너무 오래 걸려 중단됐습니다',
      '상담 내용을 읽지 못했습니다', '메모를 등록하지 못했습니다', '알 수 없는 오류', '', '']);
    for (const text of said) expect(text).not.toMatch(/[A-Za-z_]{3,}/);
  });

  it('AI 판정 코드는 한 줄 글이 된다', () => {
    expect(verdictText('')).toBe('');
    expect(verdictText('pass,pass')).toBe('AI 판정: 두 번 다 통과');
    expect(verdictText('pass,zzz')).toBe('AI 판정: 한 번은 통과, 한 번은 규칙에 걸림');
  });

  it('채점 · 고친 답 칸은 상담 AI 에서만 읽고 다른 직원이면 숨는다', async () => {
    const fetching = vi.fn(async (_url: string) => new Response(JSON.stringify({ success: true, data: {} })));
    vi.stubGlobal('fetch', fetching);
    document.body.innerHTML = `<div data-ds-evals-marks data-marks-url="/marks" hidden></div>
      <div data-ds-evals-grow data-grow-url="/grow" hidden></div>`;
    startMarks();
    startGrow();
    const open = (key: string): boolean => document.dispatchEvent(new CustomEvent('ds:agents-detail', { detail: { key } }));
    open('order');
    expect(fetching).not.toHaveBeenCalled();
    open('cs');
    expect(fetching.mock.calls.map((call) => call[0])).toEqual(['/marks', '/grow']);
    open('order');
    await new Promise((done) => setTimeout(done));
    expect([...document.querySelectorAll<HTMLElement>('div')].map((node) => node.hidden)).toEqual([true, true]);
  });
});
