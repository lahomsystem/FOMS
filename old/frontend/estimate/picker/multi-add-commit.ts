/** 고른 것을 줄로 넣고, 결과 칸과 고치는 중인 견적 카드를 곧바로 맞춘다. */
import { addNotesBulk, collectNotes } from '../form/notes';
import { appendOptionRow } from '../form/option-rows';
import { calculateEstimate } from '../money/show-current';
import type { Mode, Picked } from './multi-add-model';
import { syncEditingCard } from './multi-add-sync';

function addOptions(picked: readonly Picked[]): void {
  const container = document.getElementById('additionalOptionsContainer');
  const base = Date.now();
  picked.forEach(({ value, name, price }, index) => {
    appendOptionRow(container, {
      optionId: `opt_${base}_${index}`,
      option: { name, price, quantity: 1 },
      matchedValue: value,
      forceMode: 'select',
      formatPriceOnInput: false,
    });
  });
}

/** 비고는 금액과 상관이 없어 다시 셈해도 바뀌지 않으므로 결과 칸의 비고를 따로 적는다. */
function showNotes(): void {
  const section = document.getElementById('notesDisplaySection');
  const display = document.getElementById('notesDisplay');
  if (!section || !display) return;
  const notes = collectNotes();
  if (notes.trim()) {
    display.textContent = notes;
    section.style.display = 'block';
  } else {
    section.style.display = 'none';
  }
}

/** 저장해 둔 견적이 없을 때 합계를 다시 셈하면 결과 칸이 0원이 되므로 지금 견적만 다시 셈한다. */
function recalculate(): void {
  try {
    calculateEstimate();
  } catch (error) {
    console.error('[multi-add-picker] 재계산 실패', error);
  }
}

export function commitPicked(mode: Mode, picked: readonly Picked[]): void {
  if (mode === 'options') addOptions(picked);
  else {
    addNotesBulk(picked.map(({ value }) => value));
    showNotes();
  }
  recalculate();
  syncEditingCard();
}
