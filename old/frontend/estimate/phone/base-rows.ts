/** 휴대폰에서 구성품 줄을 접었다 펴는 카드로 바꾼다. */
import { html, setHtml } from '../../shell/html';
import { formatNumber } from '../base/numbers';
import { readBaseRows } from '../form/base-rows';
import { watchRows } from './mirror';
import { describeRow, isEmptyRow, rowPrice } from './row-summary';
import { labelBadge, useNumberKeys } from './small-parts';

const LIST = 'baseComponentsContainer';
const READY = 'wd-bc-enh';

function rowsIn(container: Element): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>('.base-component-row'));
}

/** 방식 단추와 지우기 단추를 맨 위 한 줄로 모으고, 비게 된 칸은 감춘다. */
function addToolbar(row: HTMLElement, body: Element): void {
  const select = row.querySelector<HTMLElement>('.base-mode-select')!;
  const hooks = row.querySelector('.base-mode-btn-hooks')!;
  const remove = row.querySelector('.base-remove-btn')!;
  select.classList.add('wd-bc-mode-select-hidden');
  select.setAttribute('aria-hidden', 'true');
  select.tabIndex = -1;
  hooks.classList.remove('d-none');
  for (const part of [select.closest('[class*="col-"]'), hooks, remove.closest('[class*="col-"]')]) part?.classList.add('wd-bc-orphan-col');
  const modes = document.createElement('div');
  modes.className = 'btn-group wd-bc-mode-seg';
  modes.setAttribute('role', 'group');
  modes.setAttribute('aria-label', '방식');
  modes.append(...Array.from(row.querySelectorAll('.base-mode-btn')));
  const toolbar = document.createElement('div');
  toolbar.className = 'wd-bc-toolbar';
  toolbar.append(modes, remove);
  body.prepend(toolbar);
  row.querySelector('.base-manual-area')?.classList.add('wd-field-stack');
}

function makeCard(row: HTMLElement): void {
  row.classList.add(READY);
  const summary = document.createElement('button');
  summary.type = 'button';
  summary.className = 'wd-bc-summary';
  setHtml(summary, html`
    <span class="wd-bc-idx"></span>
    <span class="wd-bc-text"><span class="wd-bc-name"></span><span class="wd-bc-spec"></span></span>
    <span class="wd-bc-price"></span>
    <span class="wd-bc-chev">▾</span>`);
  summary.addEventListener('click', () => row.classList.toggle('wd-open'));
  row.prepend(summary);
  const body = row.querySelector('.card-body')!;
  const unitPrice = document.createElement('div');
  unitPrice.className = 'wd-bc-chip';
  body.insertBefore(unitPrice, body.querySelector('.base-additional-fees-list')!.closest('.mt-2'));
  const sum = document.createElement('div');
  sum.className = 'wd-bc-sub';
  setHtml(sum, html`<span>구성 소계</span><span class="wd-bc-subval">0원</span>`);
  body.append(sum);
  addToolbar(row, body);
}

function fillCards(container: Element): void {
  const values = readBaseRows();
  rowsIn(container).forEach((row, i) => {
    const value = values[i]!;
    const { name, spec, unitPrice } = describeRow(value);
    const price = `${formatNumber(rowPrice(value))}원`;
    const empty = isEmptyRow(value);
    const set = (selector: string, text: string): void => {
      const element = row.querySelector(selector);
      if (element) element.textContent = text;
    };
    set('.wd-bc-idx', String(i + 1));
    set('.wd-bc-name', empty ? '탭하여 제품·치수 입력' : name);
    set('.wd-bc-spec', spec);
    set('.wd-bc-price', price);
    set('.wd-bc-subval', price);
    row.querySelector('.wd-bc-summary')?.classList.toggle('wd-bc-empty', empty);
    const chip = row.querySelector<HTMLElement>('.wd-bc-chip')!;
    setHtml(chip, unitPrice);
    chip.style.display = unitPrice.text ? '' : 'none';
  });
  const badge = labelBadge(LIST);
  if (badge) badge.textContent = `${rowsIn(container).length}개 구성`;
  useNumberKeys(container);
}

export function startBaseCards(): void {
  const container = document.getElementById(LIST);
  if (!container) return;
  let waiting = false;
  // 큰 화면의 코드가 값을 다 고친 뒤에 읽는다.
  const refresh = (): void => {
    if (waiting) return;
    waiting = true;
    setTimeout(() => {
      waiting = false;
      fillCards(container);
    }, 0);
  };
  let openedFirst = false;
  // 처음 들어와 줄이 하나뿐이면 바로 적을 수 있게 한 번만 펴 둔다. 나중에 생긴 줄은 접혀 있다.
  const openFirst = (): void => {
    const rows = rowsIn(container);
    if (openedFirst || rows.length !== 1) return;
    openedFirst = true;
    rows[0]!.classList.add('wd-open');
  };
  const makeCards = (): void => rowsIn(container).filter((row) => !row.classList.contains(READY)).forEach(makeCard);
  makeCards();
  fillCards(container);
  openFirst();
  watchRows(container, () => {
    makeCards();
    refresh();
    openFirst();
  });
  container.addEventListener('input', refresh);
  container.addEventListener('change', refresh);
}
