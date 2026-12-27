/** 불량 알리기 창을 옛 `defect-report` 와 견줄 장면. */
import { vi } from 'vitest';
import type { UploadOptions } from '../../../frontend/shell/bridges/photos';
import { need } from '../support/screen';
import { type Log, plain } from './browser';
import { type Answer, type Scene, type Seen, type Step, click, ok, same } from './home-screen';

export const BOX = '[data-foms-defect-report]';
export const at = (name: string): string => `[data-foms-defect-report-${name}]`;

export async function restart(): Promise<void> {
  (await import('../../../frontend/production_floor/actions/defect-report')).startDefectReport();
}

/**
 * 옛 스크립트는 자판을 두 번 듣지 않으려고 처음 열 때 창에 표시를 남긴다. 저만 읽는 표시라 새 코드는 남기지 않는다.
 * 나머지 화면을 글자까지 견주려고, 새것을 돌릴 때 이 표시만 여기서 똑같이 붙인다.
 */
async function start(): Promise<void> {
  await restart();
  document.addEventListener('click', (event) => {
    const opener = (event.target as Element).closest('[data-foms-defect-open]');
    if (opener?.closest('[data-foms-prod-sheet-page]')) document.querySelector(BOX)?.setAttribute('data-foms-defect-report-bound', '1');
  });
}

/** 사진 올리기가 끝나는 꼴. 'lost' 는 던지는 것이고, 'late' 는 1초 뒤에 올라간다. */
export type Upload = 'saved' | 'late' | 'refused' | 'no-id' | 'none' | 'lost';

const RESULTS: Record<Exclude<Upload, 'lost'>, unknown> = {
  saved: { ok: 1, total: 1, results: [{ success: true, attachment: { id: 77 } }] },
  late: { ok: 1, total: 1, results: [{ success: true, attachment: { id: 77 } }] },
  refused: { ok: 0, total: 1, results: [{ success: false, attachment: { id: 78 } }] },
  'no-id': { ok: 1, total: 1, results: [{ success: true }] },
  none: { ok: 0, total: 1, results: [null] },
};

/** 줄이는 크기를 적지 않으면 공용 스크립트가 1920 으로 줄인다. 적은 것과 적지 않은 것을 같은 요청으로 본다. */
function stubUpload(uploads: Upload[], log: Log): void {
  const left = [...uploads];
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', async (options: UploadOptions) => {
    log.push(['upload', plain({ maxLongSide: 1920, ...options })]);
    const how = left.shift() ?? 'none';
    if (how === 'late') await new Promise((resolve) => { setTimeout(resolve, 1000); });
    if (how === 'lost') throw new Error('끊김');
    return RESULTS[how];
  });
}

function stubPreview(log: Log): void {
  let turn = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { turn += 1; return `blob:${turn}`; });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { log.push(['revoke', url]); });
}

export type Extra = Partial<Omit<Scene, 'answers' | 'steps'>> & { uploads?: Upload[] };

export const scene = (answers: Answer[], steps: Step[], { uploads, before, ...more }: Extra = {}): Scene => ({
  page: 'sheet-lead-1', swap: { 'defect-report': start }, answers, steps, ...more,
  before: (log) => {
    // 창을 연 채 끝난 앞 장면의 표시가 본문에 남는다.
    document.body.removeAttribute('class');
    stubPreview(log);
    if (uploads) stubUpload(uploads, log);
    before?.(log);
  },
});
export const report = (answers: Answer[], steps: Step[], more: Extra = {}): Promise<Seen> => same(scene(answers, steps, more));

export const open = click('[data-foms-defect-open]');
export const reason = (nth: number): Step => click(at('reason'), nth);
export const send = click(at('send'));
export const shut = click(at('close'), 1);
export const saved = (latest: unknown = { reason: '파손', by_name: ' 홍길동 ', at: '2026-12-16T14:00:00' }): Answer => ok({ latest });

export const choose = (name: string | null, type = 'image/jpeg'): Step => () => {
  const input = need<HTMLInputElement>(document, at('file'));
  Object.defineProperty(input, 'files', { configurable: true, value: name ? [new File(['x'], name, { type })] : [] });
  input.dispatchEvent(new Event('change', { bubbles: true }));
};
export const isShown = (): boolean => !need(document, BOX).hidden;
export const errorText = (): string => need(document, at('error')).textContent ?? '';
export const uploadsIn = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === 'upload').map(([, options]) => options);
