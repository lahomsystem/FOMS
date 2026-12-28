/** 태블릿의 추가 옵션 표와 비고 표. */
import { showCounts } from './figures';
import { button, chosenText, dropButton, type Field, make, mirrorAmount, mirrorInput, pressIn, removeButton, slot, tell } from './parts';
import { choiceButtons, choicesOf, showPicker } from './picker';

const items = (selector: string): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>(selector));

export const optionItems = (): HTMLElement[] => items('#additionalOptionsContainer .additional-option-item');
export const noteItems = (): HTMLElement[] => items('#notesContainer .note-item');

function badge(choosing: boolean, name: string, press: () => void): HTMLElement {
  return button(choosing ? 'wdc2-obadge' : 'wdc2-obadge wdc2-obadge--mine', choosing ? name : 'CUSTOM', press);
}

/** 고르는 단추. 고르고 나면 `after` 를 부르고 단추 글을 새로 적는다. */
function chooser(title: string, select: HTMLSelectElement, label: () => string, picked: (show: () => void) => void): HTMLElement {
  const made = dropButton('wdc2-optbtn', 'nm', label(), () => {
    showPicker(title, choiceButtons(choicesOf(select), select.value, (value) => {
      tell(select, value, 'change');
      picked(() => {
        made.querySelector('.wdc2-optbtn__nm')!.textContent = label();
      });
    }));
  });
  return made;
}

function drawOption(item: HTMLElement): HTMLElement {
  const select = item.querySelector<HTMLSelectElement>('[data-category-option-select]');
  const name = item.querySelector<Field>('[data-option-name]');
  const price = item.querySelector<Field>('[data-option-price]');
  const choosing = Boolean(select && select.style.display !== 'none' && select.value);
  const amount = mirrorAmount('wdc2-oamt', '금액', price);
  const label = () => name?.value.trim() || chosenText(select) || '옵션 선택';
  // 고른 옵션의 이름과 금액을 원래 줄이 채운 뒤에 옮겨 적는다.
  const written = choosing
    ? chooser('옵션 선택', select!, label, (show) => window.setTimeout(() => {
      show();
      if (price) amount.value = price.value;
    }, 0))
    : mirrorInput('wdc2-optname', '옵션명 직접 입력', name);
  const row = make('div', 'wdc2-orow');
  row.append(
    badge(choosing, '옵션', () => {
      pressIn(item, '[data-toggle-direct-input]');
      window.setTimeout(rebuildOptionGrid, 0);
    }),
    written,
    amount,
    removeButton('wdc2-del', '옵션 삭제', () => pressIn(item, '.remove-option-btn')),
  );
  return row;
}

function drawNote(item: HTMLElement): HTMLElement {
  const select = item.querySelector<HTMLSelectElement>('.note-select');
  const choosing = Boolean(select && select.style.display !== 'none');
  const row = make('div', 'wdc2-nrow');
  row.append(
    badge(choosing, '문구', () => pressIn(item, '.toggle-note-type')),
    choosing
      ? chooser('비고 문구', select!, () => chosenText(select) || '문구 선택', (show) => show())
      : mirrorInput('wdc2-optname', '비고 직접 입력', item.querySelector<HTMLTextAreaElement>('.note-input')),
    removeButton('wdc2-del', '비고 삭제', () => pressIn(item, '.remove-note')),
  );
  return row;
}

function rebuild(name: string, rows: HTMLElement[]): void {
  const grid = slot(name);
  grid.textContent = '';
  grid.append(...rows);
  showCounts();
}

export function rebuildOptionGrid(): void {
  rebuild('optgrid', optionItems().map(drawOption));
}

export function rebuildNoteGrid(): void {
  rebuild('notegrid', noteItems().map(drawNote));
}
