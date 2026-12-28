/** 알림 쌓기: 합치기 · 고쳐 쓰기 · 세 개까지 · 닫히는 때 · 창 안으로 옮기기. */
import { expect, test, vi } from 'vitest';
import type * as Toast from '../../../frontend/drawing_wizard/frame/toast';
import { dice, pickOne } from '../drawing_detail/document';
import { exact } from './mixed-values';
import { sameFrame } from './frame-kit';

type Toasts = typeof Toast;
let toasts: Toasts | null = null;

/** 옛것과 새것에 같은 차례로 시키고, 할 때마다 떠 있는 알림을 적는다. */
function sameToasts(act: (toast: Toasts, look: () => string) => unknown[]): Promise<string[]> {
  toasts = null;
  return sameFrame({
    old: ['wizard-toast'],
    start: async () => { toasts = await import('../../../frontend/drawing_wizard/frame/toast'); },
  }, () => {
    const used = toasts ?? (Reflect.get(window, 'FomsWizardToast') as Toasts);
    return act(used, () => [...document.querySelectorAll('.dws-toast-host')].map((host) => `${host.className}|${host.innerHTML}`).join('\n'));
  });
}

const home = (): HTMLElement => document.getElementById('dws-toast-host')!;

function show(toast: Toasts, text: string | null, options: Toast.ToastOptions | undefined, ms: number): unknown {
  if (toast.reuse(text, options, ms)) return '고쳐 씀';
  const el = document.createElement('div');
  el.className = 'dws-toast';
  el.innerHTML = options?.error ? '<span class="dws-toast-text"></span><button>×</button>' : '';
  (el.querySelector('span') ?? el).textContent = text ?? '';
  return toast.add(home(), el, text, options, ms) === el;
}

test('같은 글은 수를 올리고, 같은 key 는 고쳐 쓰고, 시간이 되면 사라진다', async () => {
  const seen = await sameToasts((toast, look) => {
    const steps: unknown[] = [show(toast, '저장', undefined, 4000), look()];
    vi.advanceTimersByTime(3000);
    steps.push(show(toast, '저장', {}, 4000), look());
    vi.advanceTimersByTime(3999); steps.push(look());
    vi.advanceTimersByTime(1); steps.push(look());
    vi.advanceTimersByTime(239); steps.push(look());
    vi.advanceTimersByTime(1); steps.push(look());
    steps.push(show(toast, '1/3', { key: 'batch' }, 4000), show(toast, '2/3', { key: 'batch' }, 4000), show(toast, '2/3', { key: 'batch' }, 4000), look());
    steps.push(show(toast, '실패', { key: 'batch', error: true }, 0), look());
    toast.drop('batch'); toast.drop('');
    steps.push(look());
    vi.advanceTimersByTime(300);
    return [...steps, look()];
  });
  expect(seen[3]).toContain('저장 (2)');
  expect(seen[7]).not.toContain('저장');
});

test('창이 열려 있으면 그 창 안으로 옮기고, 닫히면 돌아온다', async () => {
  const seen = await sameToasts((toast, look) => {
    const dialog = document.createElement('dialog');
    document.body.append(dialog);
    show(toast, '먼저', undefined, 9000);
    const before = look(), modal = vi.spyOn(Element.prototype, 'matches').mockReturnValue(true);
    dialog.setAttribute('open', '');
    const reused = show(toast, '먼저', undefined, 9000), moved = look();
    show(toast, '나중', undefined, 9000);
    const both = look();
    dialog.removeAttribute('open');
    dialog.dispatchEvent(new Event('close'));
    const back = look();
    modal.mockReturnValue(false);   // 화면을 막지 않는 창이면 옮기지 않는다
    dialog.setAttribute('open', '');
    show(toast, '끝', undefined, 9000);
    const loose = look();
    modal.mockImplementation(() => { throw new Error('모르는 선택자'); });   // 옛 브라우저
    show(toast, '끝', undefined, 9000);
    return [before, reused, moved, both, back, loose, look()];
  });
  expect(seen[2]).toContain('dws-toast-host-modal|<div');
});

test('네 번째 알림은 오래된 일반 알림을 밀어내고, 섞어 불러도 옛것과 같다', async () => {
  await sameToasts((toast, look) => {
    const roll = dice(5), steps: unknown[] = [];
    for (let turn = 0; turn < 400; turn += 1) {
      const options = { ...(roll() < 0.3 ? { key: pickOne(roll, ['가', '나']) } : {}), ...(roll() < 0.3 ? { error: true } : {}), ...(roll() < 0.2 ? { retry: () => undefined } : {}) };
      const what = roll();
      if (what < 0.7) steps.push(show(toast, pickOne(roll, ['하나', '둘', '셋', '넷', '', null]), options, pickOne(roll, [4000, 6000, 0])));
      else if (what < 0.8) steps.push(toast.remove(pickOne(roll, [...document.querySelectorAll('.dws-toast'), document.body])));
      else if (what < 0.85) toast.drop(pickOne(roll, ['가', '나', '']));
      else vi.advanceTimersByTime(pickOne(roll, [100, 1000, 3000]));
      steps.push(look());
    }
    return steps;
  });
});

test('목록만 보는 셈', async () => {
  const list = [
    { text: '가', key: '', error: false, retry: false, n: 1, seq: 5 }, { text: '가', key: '', error: true, retry: false, n: 1, seq: 1 },
    { text: '가', key: 'k', error: false, retry: false, n: 1, seq: 3 }, { text: '나', key: '', error: true, retry: true, n: 1, seq: 2 },
  ];
  await sameToasts((toast) => [
    toast.MAX, toast.label('가', 1), toast.label('가', 2),
    ...[undefined, null, { error: true }, { key: 'k' }, { key: 'z' }, { error: true, retry: () => undefined }].flatMap((options) => ['가', '나'].map((text) => toast.findIndex(list, text, options))),
    ...[1, 2, 3, 4, 5].map((max) => exact(toast.evictList(list, max))),
  ]);
});
