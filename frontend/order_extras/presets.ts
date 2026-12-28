/** 자주 적는 항목을 골라 넣는 작은 목록. 관리자는 그 자리에서 만들고 지운다. */
import type { Line } from './lines';
import { coerce, moneyInput, won } from './money';
import { put } from './rows';

const URL_PRESETS = '/api/order-extras/presets';
const FAILED = '프리셋을 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.';

interface Presets {
  items: Line[];
  version: number;
  can_edit: boolean;
}

interface Answer {
  success?: boolean;
  data?: Presets | null;
  error?: string | null;
}

async function call(init?: RequestInit): Promise<Presets> {
  let answer: Answer;
  try {
    const response = await fetch(URL_PRESETS, { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, ...init });
    answer = (await response.json()) as Answer;
  } catch {
    throw new Error(FAILED);
  }
  if (!answer.success || !answer.data) throw new Error(answer.error || FAILED);
  return answer.data;
}

function button(className: string, text: string, onClick: () => void): HTMLButtonElement {
  const made = document.createElement('button');
  made.type = 'button';
  made.className = className;
  made.textContent = text;
  made.addEventListener('click', onClick);
  return made;
}

class PresetMenu {
  private presets: Presets | null = null;

  constructor(private readonly opener: HTMLElement, private readonly menu: HTMLElement) {}

  start(): void {
    this.opener.addEventListener('click', () => (this.menu.hidden ? this.open() : this.close()));
    // 프리셋을 만들며 적는 글은 주문 내용이 아니다. 주문이 고쳐진 것으로 보고 자동 저장하지 않게 막는다.
    ['input', 'change'].forEach((name) => this.menu.addEventListener(name, (event) => event.stopPropagation()));
    void this.load();
    this.watchReturn();
  }

  /** 다른 화면에 갔다 돌아오면 목록을 다시 읽는다. 열어 둔 주문에도 그사이 만든 프리셋이 보이게 한다. */
  private watchReturn(): void {
    const onReturn = (): void => {
      if (!this.opener.isConnected) document.removeEventListener('visibilitychange', onReturn);
      else if (!document.hidden && this.menu.hidden) void this.load();
    };
    document.addEventListener('visibilitychange', onReturn); // perf-ok: 주문 화면이 사라지면 스스로 뗀다
  }

  /** 고를 것이 없고 만들 수도 없는 사람에게는 단추를 보이지 않는다. */
  private async load(evenIfOpen = false): Promise<void> {
    const before = this.presets;
    try {
      const read = await call();
      // 읽는 사이 목록을 열었거나 고쳤으면 그대로 둔다. 적던 글이 지워지거나 옛 목록으로 돌아가지 않게 한다.
      if (this.presets === before && (evenIfOpen || !before || this.menu.hidden)) this.show(read);
    } catch {
      if (!before) this.opener.hidden = true; // 프리셋을 못 읽어도 항목은 손으로 적을 수 있다.
    }
  }

  private open(): void {
    this.menu.hidden = false;
    this.opener.setAttribute('aria-expanded', 'true');
  }

  private close(): void {
    this.menu.hidden = true;
    this.opener.setAttribute('aria-expanded', 'false');
  }

  private show(presets: Presets): void {
    this.presets = presets;
    this.opener.hidden = !presets.can_edit && presets.items.length === 0;
    this.menu.textContent = '';
    this.menu.append(...presets.items.map((item) => this.row(item)));
    if (presets.can_edit) this.menu.append(this.maker());
  }

  private row(item: Line): HTMLElement {
    const row = document.createElement('div');
    row.className = 'order-extras__preset';
    const pick = button('order-extras__pick', item.label, () => {
      put(item);
      this.close();
    });
    if (item.amount > 0) {
      const amount = document.createElement('span');
      amount.textContent = won(item.amount);
      pick.append(amount);
    }
    row.append(pick);
    if (this.presets?.can_edit) row.append(this.remover(item));
    return row;
  }

  private remover(item: Line): HTMLElement {
    const remove = button('order-extras__delete', '삭제', () => {
      if (window.confirm(`'${item.label}' 프리셋을 지울까요?`)) void this.save((items) => items.filter((one) => one !== item));
    });
    remove.setAttribute('aria-label', `${item.label} 프리셋 지우기`);
    return remove;
  }

  private maker(): HTMLElement {
    const row = document.createElement('div');
    row.className = 'order-extras__maker';
    const label = document.createElement('input');
    label.type = 'text';
    label.maxLength = 40;
    label.placeholder = '새 프리셋';
    label.setAttribute('aria-label', '새 프리셋 항목명');
    const amount = moneyInput('', 0);
    const add = (): void => {
      if (!label.value.trim()) {
        label.focus();
        return;
      }
      void this.save((items) => [...items, { label: label.value.trim(), amount: coerce(amount.value) }]);
    };
    [label, amount].forEach((input) => input.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter' || event.isComposing) return;
      event.preventDefault();
      add();
    }));
    row.append(label, amount, button('order-extras__link', '저장', add));
    return row;
  }

  private async save(change: (items: Line[]) => Line[]): Promise<void> {
    if (!this.presets) return;
    const body = JSON.stringify({ items: change(this.presets.items), version: this.presets.version });
    try {
      this.show(await call({ method: 'POST', body }));
    } catch (error) {
      window.alert((error as Error).message);
      void this.load(true);
    }
  }
}

export function startPresets(place: HTMLElement): void {
  const opener = place.querySelector<HTMLElement>('[data-extras-presets]');
  const menu = place.querySelector<HTMLElement>('.order-extras__menu');
  if (opener && menu) new PresetMenu(opener, menu).start();
}
