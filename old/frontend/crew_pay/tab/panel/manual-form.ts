/** 날짜 표 안의 입력 줄. 새 줄을 넣을 때와 넣은 줄을 고칠 때 함께 쓴다. */

import { add, make } from '../dom';
import { numberInput, plainNumberInput, textInput } from '../fields';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Person } from '../types';
import { shortDay, weekday } from '../words';
import { bodyOf, draftsOf, emptyDraft, findOrder, firstWrong, manualUrl, orderNumber } from './manual-draft';
import type { Draft, Key } from './manual-draft';
import { dayRange, smallText, textButton } from './small-table';

/** 번호를 치다가 멈춘 뒤 이만큼 지나면 주문을 찾는다. */
const LOOKUP_MS = 350;
const COLUMN_COUNT = 8;
/** 브라우저가 한글을 짜맞추는 중에 누른 키에 붙이는 번호. */
const COMPOSING_KEY = 229;
const NAMES: Readonly<Record<Key, string>> = {
  date: '날짜', order: '주문 번호', item: '제품', units: '자수', work: '시공비', freight: '운임',
};
const KEYS = Object.keys(NAMES) as Key[];

export const dayText = (day: string): string => `${shortDay(day)}(${weekday(day)})`;

/** 적은 번호로 찾은 고객과 주소. */
function customerBox({ lookup, order }: Draft): HTMLDivElement {
  const box = make('div', 's-ipm-who');
  if (lookup?.number !== orderNumber(order)) return box;
  if (!lookup.done) return add(box, smallText('주문을 찾는 중입니다…'));
  if (lookup.refusal) return add(box, make('span', 's-ipm-bad', lookup.refusal));
  return add(box, smallText(lookup.found.customer_name || '고객 이름 없음'), smallText(lookup.found.address || '주소 없음'));
}

function daysOf(month: string): string[] {
  const range = dayRange(month);
  if (!range) return [];
  const count = Number(range.last.slice(8));
  return Array.from({ length: count }, (_empty, at) => `${month}-${String(at + 1).padStart(2, '0')}`);
}

function dateSelect(month: string, value: string): HTMLSelectElement {
  const days = daysOf(month);
  if (value && !days.includes(value)) days.push(value);
  const select = make('select', 's-ip-in');
  for (const day of ['', ...days]) {
    const option = make('option', '', day ? dayText(day) : NAMES.date);
    option.value = day;
    select.append(option);
  }
  select.value = value;
  return select;
}

function boxesOf(tab: Tab, draft: Draft) {
  const boxes = {
    date: dateSelect(tab.state.month, draft.date),
    order: plainNumberInput(draft.order, NAMES.order),
    item: textInput(draft.item, NAMES.item),
    units: numberInput(draft.units, NAMES.units),
    work: numberInput(draft.work, NAMES.work),
    freight: numberInput(draft.freight, NAMES.freight),
  };
  boxes.order.maxLength = 12;
  boxes.item.maxLength = 200;
  boxes.units.inputMode = 'decimal';
  return boxes;
}

/** 저장이 거절됐다. 쓰던 값은 그대로 두고, 남이 먼저 고쳤거나 마감한 달이면 지금 상태를 다시 받는다. */
async function showRefusal(tab: Tab, draft: Draft, { message, status }: RequestFailed): Promise<void> {
  draft.busy = false;
  draft.message = message;
  if (status === 409) {
    toast(tab.root, message);
    await reload(tab);
  }
  draft.repaint();
}

/** 잇달아 넣기 쉽게 새 줄의 주문 번호 칸으로 간다. 그사이 다른 기사님을 열었으면 그대로 둔다. */
function focusNextOrder(tab: Tab, person: Person): void {
  if (tab.state.panelKey !== person.worker_key) return;
  tab.boxes.panel.querySelector<HTMLElement>('.s-ipm-form.is-new [data-ipm="order"]')?.focus();
}

/** 번호로 주문을 찾은 뒤에만 보낸다. 없는 번호면 저장하지 않는다. */
async function send(tab: Tab, person: Person, draft: Draft): Promise<void> {
  const body = bodyOf(person, draft);
  const drafts = draftsOf(tab, person); // 저장하는 사이 달을 바꿔도 처음 자리를 비운다
  const isNew = draft.id === null;
  await findOrder(tab, draft);
  if (draft.lookup?.refusal) {
    Object.assign(draft, { busy: false, message: draft.lookup.refusal });
    draft.repaint('order');
    return;
  }
  try {
    await request('POST', manualUrl(tab), body);
  } catch (error) {
    await showRefusal(tab, draft, error as RequestFailed);
    return;
  }
  if (drafts.adding === draft) drafts.adding = emptyDraft(draft.date);
  if (drafts.editing === draft) drafts.editing = null;
  await reload(tab);
  toast(tab.root, `${dayText(body.work_date)} 줄을 ${isNew ? '넣었습니다' : '고쳤습니다'}.`);
  if (isNew) focusNextOrder(tab, person);
}

async function save(tab: Tab, person: Person, draft: Draft): Promise<void> {
  if (draft.busy) return;
  const wrong = firstWrong(draft);
  draft.busy = !wrong;
  draft.message = wrong?.text ?? '';
  draft.repaint(wrong?.key);
  if (!wrong) await send(tab, person, draft);
}

/** 화면에 그린 입력 줄 하나와 그 밑의 안내 줄. */
class ManualForm {
  readonly row: HTMLTableRowElement;
  readonly note = make('tr', 's-ipm-note');
  private readonly boxes: ReturnType<typeof boxesOf>;
  private readonly message = make('td', 's-ipm-bad');
  private readonly buttons: HTMLButtonElement[];
  private customer: HTMLElement;
  private timer = 0;

  constructor(private readonly tab: Tab, private readonly person: Person, private readonly draft: Draft, cancel?: () => void) {
    this.boxes = boxesOf(tab, draft);
    this.customer = customerBox(draft);
    this.buttons = [textButton('s-ipa-btn s-ipa-btn--p s-ipm-save', '저장', this.save)];
    if (cancel) this.buttons.push(textButton('s-ipa-btn s-ipm-save', '취소', cancel));
    for (const key of KEYS) this.listen(key);
    this.row = this.buildRow(!cancel);
    this.message.colSpan = COLUMN_COUNT;
    this.message.setAttribute('role', 'alert');
    this.note.append(this.message);
    draft.repaint = this.paint;
    this.paint();
    if (orderNumber(draft.order) && !draft.lookup) void findOrder(tab, draft);
  }

  private buildRow(isNew: boolean): HTMLTableRowElement {
    const { date, order, item, units, work, freight } = this.boxes;
    return add(make('tr', `s-ipm-form${isNew ? ' is-new' : ''}`),
      add(make('td', 's-ipp-date'), date), add(make('td'), order, this.customer), add(make('td'), item), add(make('td'), units),
      add(make('td'), work), make('td'), add(make('td'), freight), add(make('td', 's-ipm-act'), ...this.buttons));
  }

  private readonly save = (): void => { void save(this.tab, this.person, this.draft); };

  private readonly paint = (focus?: Key): void => {
    const { boxes, draft } = this;
    const next = customerBox(draft);
    this.customer.replaceWith(next);
    this.customer = next;
    this.message.textContent = draft.message;
    this.note.hidden = !draft.message;
    for (const control of [...Object.values(boxes), ...this.buttons]) control.disabled = draft.busy;
    if (focus) boxes[focus].focus();
  };

  private listen(key: Key): void {
    const box: HTMLElement = this.boxes[key];
    box.setAttribute('aria-label', NAMES[key]);
    box.setAttribute('data-ipm', key);
    box.addEventListener('input', () => this.keep(key));
    if (key !== 'date') box.addEventListener('keydown', this.saveOnEnter);
  }

  private keep(key: Key): void {
    const { draft, tab } = this;
    draft[key] = this.boxes[key].value;
    draft.message = '';
    this.draft.repaint();
    if (key !== 'order') return;
    window.clearTimeout(this.timer);
    if (orderNumber(draft.order)) this.timer = window.setTimeout(() => { void findOrder(tab, draft); }, LOOKUP_MS);
  }

  /** 한글을 짜맞추는 중에 누른 Enter 는 저장이 아니다. */
  private readonly saveOnEnter = (event: KeyboardEvent): void => {
    if (event.key !== 'Enter' || event.isComposing || event.keyCode === COMPOSING_KEY) return;
    event.preventDefault();
    this.save();
  };
}

/** 입력 줄과 안내 줄을 차례로 준다. `cancel` 을 주면 고치는 줄이라 [취소]도 둔다. */
export function formRows(tab: Tab, person: Person, draft: Draft, cancel?: () => void): HTMLTableRowElement[] {
  const { row, note } = new ManualForm(tab, person, draft, cancel);
  return [row, note];
}
