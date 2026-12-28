/** 표의 줄을 끌고 글자 크기를 바꾸는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import type { Divider, SheetForm } from '../../../frontend/drawing_wizard/core/types';
import { drawing, everything, sameInBoth, type Hands } from './both-wizards';
import { exact, mixer } from './mixed-values';

const handles = (): HTMLElement[] => [...document.getElementById('dws-dividers')!.children] as HTMLElement[];

/** 도면 좌표 (x, y) 에서 손잡이에 난 일. 판의 왼쪽 위를 (10, 20) 으로 둔다. */
function touch(handle: HTMLElement, type: string, x: number, y: number, pointerId = 1): void {
  document.getElementById('dws-dividers')!.getBoundingClientRect = () => ({ left: 10, top: 20 }) as DOMRect;
  handle.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerId, clientX: x + 10, clientY: y + 20 }));
}

const table = (hands: Hands): string => { vi.advanceTimersByTime(20); return everything(hands); };

test('줄 자리와 글자 크기가 어떻든 칸 · 선 · 손잡이가 옛것과 같은 자리에 놓인다', async () => {
  const mix = mixer(5);
  const forms = Array.from({ length: 25 }, () => mix.build({
    layout: [null, {}, { top: 700 }, { cols: [100, 200, 300, 400, 700, 800, 1200, 1300], addr: 70, rows: [900, 940, 970], top: 880 }, { rows: [800, 900, 950], top: 500 }], cell_font: [12, 18, 99, null],
  }) as Partial<SheetForm>);
  await sameInBoth(drawing([]), (hands) => forms.map((form, index) => {
    hands.state.sheets[0]!.form = structuredClone(form) as SheetForm;
    hands.call('applyFormLayout', index % 2 ? undefined : hands.state.sheets[0]);
    return table(hands);
  }));
});

test('줄마다 멀리 · 조금 · 섞어서 옮겨도 옛것과 같은 데서 멈춘다', async () => {
  const mix = mixer(9);
  const moves = Array.from({ length: 400 }, () => ({
    layout: mix.pick([null, {}, undefined, { cols: [100, 200, 300, 400, 700, 800, 1200, 1300], addr: 70, rows: [900, 940, 970] }, 'keep', 'keep', 'keep', 'keep']),
    at: mix.pick(Array.from({ length: 13 }, (_, index) => index)), x: mix.pick([-999, 41, 90.4, 120, 333.3, 860, 1300.5, 9999]), y: mix.pick([-999, 119, 121.6, 700, 905, 930.5, 960, 9999]),
  }));
  // 주소 칸 이름이 둘째 줄보다 오른쪽이면 셋째 줄은 그 이름 앞에서 멈춘다.
  const pastAddress = Array.from({ length: 13 }, (_, at) => ({ layout: { cols: [100, 200, 300, 400, 700, 800, 1200, 1300], addr: 250, rows: [900, 940, 970] }, at, x: -999, y: -999 }));
  await sameInBoth(drawing([]), (hands) => [...moves, ...pastAddress].map(({ layout, at, x, y }) => {
    const { form } = hands.state.sheets[0]!;
    if (layout !== 'keep') form.layout = structuredClone(layout) as SheetForm['layout'];
    hands.call('commitDividerMove', hands.get<{ divEls: { meta: Divider }[] }>('els').divEls[at]!.meta, { x, y });
    return exact(form);
  }));
});

test('손잡이를 끌고, 끊기고, 두 번 누르는 일이 옛것과 같다', async () => {
  const seen = await sameInBoth(drawing([]), (hands) => {
    const looks: unknown[] = [table(hands)];
    handles().forEach((handle) => {
      const act = (...steps: (() => void)[]): void => { steps.forEach((step) => { step(); looks.push(table(hands)); }); vi.advanceTimersByTime(1000); };
      act(() => { touch(handle, 'pointerdown', 500, 500); }, () => { touch(handle, 'pointermove', 550, 890, 2); }, () => { touch(handle, 'pointermove', 550, 890); }, () => { touch(handle, 'pointermove', 170, 930); touch(handle, 'pointerup', 170, 930); });
      act(() => { touch(handle, 'pointerdown', 0, 0); }, () => { touch(handle, 'pointermove', 1200, 910); }, () => { touch(handle, 'pointercancel', 0, 0); }, () => { touch(handle, 'pointercancel', 0, 0); touch(handle, 'pointerup', 0, 0); });
      act(() => { touch(handle, 'pointerdown', 0, 0); touch(handle, 'pointerup', 0, 0); }, () => { touch(handle, 'pointerdown', 0, 0); touch(handle, 'pointerup', 0, 0); });
      act(() => { touch(handle, 'pointerdown', 0, 0); touch(handle, 'pointerup', 0, 0); vi.advanceTimersByTime(300); touch(handle, 'pointerdown', 0, 0); });
    });
    return looks;
  });
  expect(new Set(seen).size).toBeGreaterThan(26);
});

test('글자 크기를 끝까지 바꾸고 처음 모양으로 되돌리면 옛것과 같다', async () => {
  await sameInBoth(drawing([], { layout: { cols: [100, 200, 300, 400, 700, 800, 1200, 1300], addr: 70, rows: [900, 940, 970], top: 880 } }), (hands) => [
    ...[...Array(9).fill(1), ...Array(14).fill(-1)].map((delta) => { hands.call('bumpCellFont', delta); return table(hands); }),
    hands.call('resetTableLayout'), table(hands),
  ]);
});

test.each(['그리는 중', '보기만'])('%s 이면 옛것처럼 손잡이가 듣지 않는다', async (when) => {
  const canSave = when === '그리는 중';
  await sameInBoth({ loaded: { ...drawing([]).loaded, can_save: canSave } }, (hands) => {
    if (canSave) hands.call('setAnnoMode', 'rect');
    hands.call('updateDividerState');
    touch(handles()[3]!, 'pointerdown', 0, 0);
    touch(handles()[3]!, 'pointermove', 500, 0);
    if (!canSave) { hands.call('bumpCellFont', 1); hands.call('resetTableLayout'); }
    return [table(hands), document.getElementById('dws-root')!.className];
  });
});
