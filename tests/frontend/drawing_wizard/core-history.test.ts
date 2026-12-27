/** 시트마다 따로 두는 되돌리기가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import type { Sheet, SheetHistory, UndoStep, WizardState } from '../../../frontend/drawing_wizard/core/types';
import { exact } from './mixed-values';
import { openWizard, runOld, stageJson } from './old-wizard';
import { runNew } from './new-wizard';

const text = (id: string, words: string): object => ({ id, type: 'text', x: 100, y: 300, w: 200, text: words, size: 20 });
const STATE = { v: 1, sheets: [
  { id: 's1', name: '첫째', presets_seeded: true, objects: [text('o1', '하나'), text('o2', '둘')] },
  { id: 's2', name: '둘째', presets_seeded: true, objects: [text('o3', '셋')] },
] };

/** 옛것과 새것을 같은 이름으로 다룬다. */
interface Hands {
  state: WizardState;
  goTo(index: number): void;
  stacks(): [UndoStep[], UndoStep[], Record<string, SheetHistory>];
  dirty(): boolean;
  call(name: string, ...args: unknown[]): unknown;
}

function act({ state, goTo, stacks, dirty, call }: Hands): string[] {
  const seen: string[] = [];
  const look = (): void => { seen.push(exact([state.sheets, stacks(), dirty(), document.getElementById('dws-form')!.innerHTML, stageJson()])); };
  const change = (words: string): void => { call('recordUndo'); (state.sheets[0]!.objects[0] as { text: string }).text = words; };
  call('undo'); look();
  change('고침 1'); change('고침 2'); look();
  call('undo'); look();
  state.sheets[0]!.calc = { mode: 'insert' } as Sheet['calc'];
  call('undo'); look();
  call('redo'); look();
  delete state.sheets[0]!.calc;
  call('redo'); call('redo'); look();
  call('undo'); change('갈래를 바꿈'); look();   // 새로 고치면 다시 할 것이 사라진다
  state.sheets[0]!.calc = { mode: 'insert' } as Sheet['calc'];
  change('계산이 있을 때'); delete state.sheets[0]!.calc; call('undo'); look();
  goTo(1); call('bindSheetHistory'); call('undo'); call('recordUndo'); look();
  goTo(0); call('bindSheetHistory'); look();
  for (let turn = 0; turn < 55; turn += 1) change(`고침 ${turn}`);
  seen.push(exact([stacks()[0].length, (stacks()[0][0]!.objects[0] as { text: string }).text]));
  seen.push(exact(['o1', 'o3', '', null, undefined].map((id) => call('findObj', id))));
  call('resetAllHistories'); look();
  goTo(7); call('bindSheetHistory');
  seen.push(exact([call('currentSheet'), call('findObj', 'o1'), stacks()]));
  return seen;
}

test('되돌리고 다시 하고 시트를 오가도 옛것과 같다', async () => {
  const old = await runOld(await openWizard({ loaded: { state: STATE } }));
  const before = act({
    get state() { return old.get<WizardState>('state'); },
    goTo: (index) => { old.set('current', index); },
    stacks: () => [old.get('undoStack'), old.get('redoStack'), old.get('sheetHistories')],
    dirty: () => old.get('dirty'),
    call: (name, ...args) => old.call(name, ...args),
  });
  await openWizard({ loaded: { state: STATE } });
  await runNew();
  const { wiz } = await import('../../../frontend/drawing_wizard/core/state');
  const history = await import('../../../frontend/drawing_wizard/core/history');
  const byName: Record<string, unknown> = { ...history };
  const after = act({
    get state() { return wiz.state; },
    goTo: (index) => { wiz.current = index; },
    stacks: () => [history.undoStack, history.redoStack, history.sheetHistories],
    dirty: () => wiz.dirty,
    call: (name, ...args) => (byName[name] as (...given: unknown[]) => unknown)(...args),
  });
  expect(after).toEqual(before);
  expect(before[10]).toBe('[50,"고침 4"]');
});
