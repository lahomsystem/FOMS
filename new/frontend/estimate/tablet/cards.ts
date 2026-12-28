/** 태블릿 오른쪽의 진행 견적 카드. 원래 목록에 그려진 글을 읽어 작게 다시 그린다. */
import { html, setHtml } from '../../shell/html';
import { estimateCards } from './figures';
import { button, make, pressIn, textOf } from './parts';

/** 칸 안의 줄을 하나씩 나눈다. 줄마다 상자가 없으면 '…원)' 에서 끊는다. */
function linesIn(node: Element | null): string[] {
  if (!node) return [];
  if (node.children.length) return Array.from(node.children, textOf).filter(Boolean);
  const whole = textOf(node);
  if (!whole || whole === '없음') return [];
  const pieces = whole.match(/.+?원\)/g) ?? [];
  return pieces.length > 1 ? pieces.map((piece) => piece.trim()) : [whole];
}

function headRow(card: HTMLElement, index: number): HTMLElement {
  const number = card.querySelector('.card-header strong');
  const row = make('div', 'wdc2-qcard__r1');
  row.append(
    make('span', 'wdc2-qcard__no', number ? textOf(number) : `견적 ${index + 1}`),
    make('span', 'wdc2-qcard__grow'),
    make('span', 'wdc2-qcard__amt', textOf(card.querySelector('.estimate-total-price'))),
  );
  return row;
}

function nameRow(card: HTMLElement, name: string): HTMLElement {
  const pen = button('wdc2-qcard__pen', '', () => pressIn(card, '.edit-estimate-name-btn'));
  pen.setAttribute('aria-label', '이름 수정');
  setHtml(pen, html`<i class="fas fa-pen" aria-hidden="true"></i>`);
  const row = make('div', 'wdc2-qcard__r2');
  row.append(make('span', 'wdc2-qcard__nm', name), pen);
  return row;
}

function detailRows(card: HTMLElement, name: string): HTMLElement[] {
  const base = linesIn(card.querySelector('.estimate-detail-base'));
  const toggle = document.getElementById('wdUnitPriceMetaToggle') as HTMLInputElement | null;
  const unit = toggle && !toggle.checked ? '' : textOf(card.querySelector('.wd-estimate-unit-meta'));
  // 구성이 하나뿐이고 이름과 같으면 같은 글이 두 번 보이므로 뺀다.
  const shown = base.length === 1 && base[0] === name ? [] : base;
  return [
    ...shown.map((line) => make('div', 'wdc2-qcard__ln', line)),
    ...(unit ? [make('div', 'wdc2-qcard__unit', unit)] : []),
    ...linesIn(card.querySelector('.estimate-detail-options')).map((line) => make('div', 'wdc2-qcard__opt', `+ ${line}`)),
    ...linesIn(card.querySelector('.estimate-detail-notes')).map((line) => make('div', 'wdc2-qcard__note', line)),
  ];
}

function drawCard(card: HTMLElement, index: number): HTMLElement {
  const title = card.querySelector('.estimate-display-name');
  const name = title?.getAttribute('title') || textOf(title);
  const actions = make('div', 'wdc2-qcard__acts');
  actions.append(
    button('wdc2-qcard__act', '수정', () => pressIn(card, '.edit-estimate-btn')),
    button('wdc2-qcard__act wdc2-qcard__act--danger', '삭제', () => pressIn(card, '.delete-estimate-btn')),
  );
  const made = make('div', 'wdc2-qcard');
  made.append(headRow(card, index), nameRow(card, name), ...detailRows(card, name), actions);
  return made;
}

export function drawCards(): void {
  const box = document.querySelector('.wdc2-qcards')!;
  box.textContent = '';
  box.append(...estimateCards().map(drawCard));
}
