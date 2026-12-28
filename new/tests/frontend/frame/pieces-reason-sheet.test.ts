import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/foms/foms-reason-sheet.js?raw';
import template from '../../../templates/frame/pieces/reason_sheet.html?raw';
import { both, clean, click, press, put, runOld, watch, win } from './pieces_pair';

const load = () => import('../../../frontend/frame/pieces/reason-sheet');
const markup = template.replace(/\{#[\s\S]*?#\}/g, '').replace(/\{\{ T\('닫기'\) if [^}]*\}\}/, '취소').replace(/\{\{ T\('([^']*)'\) \}\}/g, '$1');

const REASONS = [{ code: 'a', label: '자재 없음' }, { code: 'b', label: '일정 변경' }];
const CASES: [string, Record<string, unknown> | undefined][] = [
  ['아무것도 없이', undefined],
  ['까닭 목록', { title: '제작 취소', actionLabel: '보류', reasons: REASONS, notice: '**꼭** 확인\n둘째 줄', detailPlaceholder: '여기에' }],
  ['꼭 적기', { reasons: [], requireDetail: true, detailLabel: '까닭', actionLabel: '진행' }],
];

const sheet = () => document.querySelector<HTMLElement>('[data-foms-reason-sheet]')!;
const detail = () => sheet().querySelector('textarea')!;
const look = () => [sheet().outerHTML, document.body.className, detail().value, sheet().querySelector<HTMLInputElement>('input:checked')?.value ?? null,
  document.activeElement?.getAttribute('data-foms-reason-option') ?? document.activeElement?.tagName];
const prepare = () => { document.body.innerHTML = markup; };

function english(): void {
  prepare();
  win.FomsProdLang = { on: () => true, text: (source: string) => `EN:${source}` };
}

afterEach(clean);

describe('까닭 창', () => {
  it.each(CASES)('열고 고르고 확인하는 일이 옛것과 같다: %s', async (_name, options) => {
    for (const setUp of [prepare, english]) {
      const [before, after] = await both(oldText, load, setUp, () => {
        const sent: unknown[] = [];
        const open = () => win.FomsReasonSheet.open(options && { ...options, onSubmit: (...args: unknown[]) => sent.push(args) });
        const seen: unknown[] = [];
        open();
        seen.push(look());
        seen.push(click('[data-foms-reason-submit]'), look());
        const second = sheet().querySelector<HTMLInputElement>('[data-foms-reason-option="b"]');
        if (second) {
          second.checked = true;
          second.dispatchEvent(new Event('change', { bubbles: true }));
        }
        open();
        detail().value = '  자세히  ';
        seen.push(look(), click('[data-foms-reason-submit]'), look());
        open();
        seen.push(press('Enter'), look(), press('Escape'), look());
        open();
        seen.push(click('.foms-reason-sheet__backdrop'), look());
        win.FomsReasonSheet.close();
        return [seen, sent];
      });
      expect(after).toEqual(before);
    }
  });

  it('고른 까닭과 적은 글을 넘긴다', async () => {
    watch();
    prepare();
    await load();
    const sent = vi.fn();
    win.FomsReasonSheet.open({ reasons: REASONS, onSubmit: sent });
    const second = sheet().querySelector<HTMLInputElement>('[data-foms-reason-option="b"]')!;
    second.checked = true;
    second.dispatchEvent(new Event('change', { bubbles: true }));
    detail().value = ' 내일 ';
    click('[data-foms-reason-submit]');
    expect(sent.mock.calls).toEqual([['b', '내일']]);
    expect(sheet().hidden).toBe(true);
  });

  it('옛 스크립트가 먼저 실렸으면 처리기를 또 달지 않는다', async () => {
    watch();
    prepare();
    runOld(oldText);
    const before = win.FomsReasonSheet;
    const add = vi.fn();
    put(document, 'addEventListener', add);
    await load();
    expect(add).not.toHaveBeenCalled();
    expect(win.FomsReasonSheet).toBe(before);
  });
});
