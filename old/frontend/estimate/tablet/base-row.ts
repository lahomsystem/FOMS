/** 태블릿의 구성품 한 줄과 그 밑에 딸린 줄. */
import { html, setHtml } from '../../shell/html';
import { type BaseMode, rebuildBaseGrid, refreshBasePrices, setBaseMode } from './base-rows';
import { button, chosenText, dropButton, type Field, make, mirrorAmount, mirrorInput, pressIn, removeButton, tell } from './parts';
import { choiceButtons, showPicker } from './picker';
import { openProductSheet } from './product-sheet';

const MODES: readonly (readonly [BaseMode, string])[] = [['select', '제품선택'], ['manual', '커스텀'], ['direct', '직접']];

/** 원래 줄이 다 바뀐 뒤에 다시 그린다. */
const rebuildSoon = (): number => window.setTimeout(rebuildBaseGrid, 0);

export function productLabel(row: Element): string {
  return chosenText(row.querySelector<HTMLSelectElement>('.base-product-select')) || '제품 선택';
}

function modeCell(row: HTMLElement, mode: string, index: number): HTMLElement {
  const special = { manual: ' wdc2-modesel--mine', direct: ' wdc2-modesel--direct' }[mode] ?? '';
  const cell = make('div', `wdc2-modesel${special}`);
  setHtml(cell, html`
    <span class="wdc2-modesel__n">${index + 1}</span>
    <select class="wdc2-modesel__select">${MODES.map(([value, label]) => html`<option value="${value}">${label}</option>`)}</select>`);
  const select = cell.querySelector('select')!;
  select.value = mode;
  select.addEventListener('change', () => setBaseMode(row, select.value as BaseMode, index));
  return cell;
}

function fitHeight(area: HTMLTextAreaElement): void {
  area.style.height = 'auto';
  area.style.height = `${area.scrollHeight}px`;
}

/** 아이패드 숫자판에는 '+' 가 없어 `4500+1200` 을 적을 수 있게 보통 자판을 쓴다. */
function widthCell(row: HTMLElement): HTMLElement {
  const source = row.querySelector<HTMLInputElement>('.base-width-input');
  const area = make('textarea', 'wdc2-win');
  area.rows = 1;
  area.placeholder = 'W';
  area.value = source?.value ?? '';
  area.addEventListener('input', () => {
    tell(source, area.value, 'input');
    fitHeight(area);
    refreshBasePrices();
  });
  area.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    area.blur();
  });
  window.setTimeout(() => fitHeight(area), 0);
  return area;
}

interface FeeFields {
  name: Field | null;
  amount: Field | null;
}

function feeFields(fee: Element): FeeFields {
  return { name: fee.querySelector<HTMLInputElement>('.base-additional-fee-name'), amount: fee.querySelector<HTMLInputElement>('.base-additional-fee-amount') };
}

function directCell(fee: Element | undefined): HTMLElement {
  const cell = make('div', 'wdc2-directcell wdc2-directcell--span');
  if (!fee) {
    cell.append(make('span', 'wdc2-directcell__empty', '항목 없음'));
    return cell;
  }
  const { name, amount } = feeFields(fee);
  cell.append(mirrorInput('wdc2-directcell__nm', '항목명 입력', name), mirrorAmount('wdc2-directcell__amt', '금액', amount, refreshBasePrices));
  return cell;
}

function detailCells(row: HTMLElement, mode: string, index: number, fees: readonly Element[]): HTMLElement[] {
  if (mode === 'direct') return [directCell(fees[0])];
  const name = mode === 'manual'
    ? mirrorInput('wdc2-dname', '제품명 입력', row.querySelector<HTMLInputElement>('.base-manual-name'))
    : dropButton('wdc2-prodbtn', 'nm', productLabel(row), () => openProductSheet(row, index));
  return [name, widthCell(row)];
}

function pricingRow(row: HTMLElement): HTMLElement {
  const type = row.querySelector<HTMLSelectElement>('.base-manual-pricing-type');
  const perMeter = type?.value === '1m';
  const current = perMeter ? '1m' : '30cm';
  const drop = dropButton('wdc2-ddrop', 'v', current, () => {
    const choices = [{ value: '30cm', label: '30cm / 1cm' }, { value: '1m', label: '1m' }];
    showPicker('단가 방식', choiceButtons(choices, type?.value || '30cm', (value) => {
      tell(type, value, 'change');
      rebuildBaseGrid();
    }));
  });
  const price = row.querySelector<HTMLInputElement>(perMeter ? '.base-manual-price1m' : '.base-manual-price30');
  const line = make('div', 'wdc2-subrow wdc2-msub');
  line.append(make('span', 'wdc2-tie'), drop, mirrorAmount('wdc2-dinput', '단가', price, refreshBasePrices), make('span', 'wdc2-subhint', '단가 — 방식 × W로 자동 계산'));
  return line;
}

function feeRow(fee: Element): HTMLElement {
  const { name, amount } = feeFields(fee);
  const line = make('div', 'wdc2-subrow wdc2-subfee');
  line.append(
    make('span', 'wdc2-tie'),
    mirrorInput('wdc2-subfee__nm', '항목명 입력', name),
    mirrorAmount('wdc2-subfee__amt', '금액', amount, refreshBasePrices),
    removeButton('wdc2-subfee__x', '직접입력 삭제', () => {
      pressIn(fee, '.base-remove-fee-btn');
      rebuildSoon();
    }),
  );
  return line;
}

function addFeeRow(row: HTMLElement): HTMLElement {
  const line = make('div', 'wdc2-addfee');
  line.append(button('wdc2-addfee__btn', '＋ 직접입력', () => {
    pressIn(row, '.base-add-fee-btn');
    rebuildSoon();
  }));
  return line;
}

export function drawBaseRow(row: HTMLElement, index: number): HTMLElement {
  const mode = row.dataset.mode || 'select';
  const fees = Array.from(row.querySelectorAll('.base-additional-fee-item'));
  const price = make('span', 'wdc2-price');
  price.setAttribute('data-price-idx', String(index));
  price.append(make('span', 'wdc2-price__v', '0'));
  const line = make('div', mode === 'direct' ? 'wdc2-brow wdc2-brow--direct' : 'wdc2-brow');
  // 한 줄만 남으면 원래 단추가 지우지 않는다.
  const remove = removeButton('wdc2-del', '구성 행 삭제', () => pressIn(row, '.base-remove-btn'));
  line.append(modeCell(row, mode, index), ...detailCells(row, mode, index, fees), price, remove);

  const wrap = make('div', `wdc2-brow-wrap${{ manual: ' is-mine', direct: ' is-direct' }[mode] ?? ''}`);
  wrap.append(line);
  if (mode === 'manual') wrap.append(pricingRow(row));
  // '직접' 줄의 첫 추가금은 줄 안에 이미 보인다.
  wrap.append(...fees.slice(mode === 'direct' ? 1 : 0).map(feeRow), addFeeRow(row));
  return wrap;
}
