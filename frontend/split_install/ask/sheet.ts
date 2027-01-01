/** 그날 시공할 도면을 고르는 창. 고르거나 나중으로 미룰 때까지 기다린다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { readSplit, saveDrawings } from './server';
import type { Drawing, OrderSplit, Question } from './types';

/** 창 뒤의 주문 화면이 창 안의 누름과 자판을 자기 일로 여기지 않게 막는다. */
const KEPT_INSIDE = ['focusin', 'pointerdown', 'mousedown', 'touchstart', 'keyup'];

function chip(drawing: Drawing, ask: Question, picked: ReadonlySet<string>): Html {
  const isPicked = picked.has(drawing.key);
  const day = isPicked ? ask.label : drawing.label || ask.rest;
  if (!picked.size || !day) return NOTHING;
  return html`<span class="spl-t${isPicked ? '' : ' is-done'}">${day}</span>`;
}

function card(drawing: Drawing, ask: Question, picked: ReadonlySet<string>): Html {
  return html`<button type="button" data-spl-pick="${drawing.key}" aria-pressed="${String(picked.has(drawing.key))}">${chip(drawing, ask, picked)}<img src="${drawing.picture}" alt="">도면 ${drawing.no}</button>`;
}

function draw(split: OrderSplit, ask: Question, picked: ReadonlySet<string>, error: string, isBusy: boolean): Html {
  return html`<div class="spl-ask__sheet" role="dialog" aria-modal="true" aria-labelledby="spl-ask-title" tabindex="-1">
    <h2 id="spl-ask-title">${ask.label}에 시공할 ${ask.names} 도면을 골라 주세요</h2>
    <p>고르지 않은 도면은 ${ask.rest ? `${ask.rest} 시공으로 남습니다.` : '모든 날짜에 보입니다.'}</p>
    <div class="spl-ask__files">${split.files.map((drawing) => card(drawing, ask, picked))}</div>
    ${error ? html`<p class="spl-ask__error" role="alert">${error}</p>` : NOTHING}
    <button type="button" class="spl-ask__go" data-spl-go${picked.size && !isBusy ? NOTHING : html` disabled`}>${ask.label}로 나누기</button>
    <button type="button" class="spl-ask__later" data-spl-later>도면은 나중에 고르기</button></div>`;
}

class Sheet {
  private readonly box = document.createElement('div');
  private readonly picked = new Set<string>();
  private readonly returnTo = document.activeElement;
  private error = '';
  private isBusy = false;

  constructor(
    private split: OrderSplit,
    private ask: Question,
    private readonly onSaved: (saved: OrderSplit) => void,
    private readonly finish: (latest: OrderSplit | null) => void,
  ) {
    this.box.className = 'spl-ask';
    for (const type of KEPT_INSIDE) this.box.addEventListener(type, (event) => event.stopPropagation());
    this.box.addEventListener('click', this.onClick);
    document.addEventListener('keydown', this.onKey, true);
    document.body.append(this.box);
    this.show();
    this.box.querySelector<HTMLElement>('.spl-ask__sheet')?.focus({ preventScroll: true });
  }

  private show(): void {
    setHtml(this.box, draw(this.split, this.ask, this.picked, this.error, this.isBusy));
  }

  /** 저장을 기다리다 나중으로 미루면 먼저 닫힌다. 답이 뒤늦게 오면 또 부르므로 한 번만 닫는다. */
  private close(latest: OrderSplit | null): void {
    if (!this.box.isConnected) return;
    document.removeEventListener('keydown', this.onKey, true);
    this.box.remove();
    if (this.returnTo instanceof HTMLElement) this.returnTo.focus({ preventScroll: true });
    this.finish(latest);
  }

  private readonly onClick = (event: MouseEvent): void => {
    event.stopPropagation();
    const target = event.target instanceof Element ? event.target.closest<HTMLElement>('button') : null;
    if (!target) return;
    const key = target.dataset.splPick;
    if ('splLater' in target.dataset) this.close(null);
    else if (this.isBusy) return;
    else if (key !== undefined) this.toggle(key);
    else if ('splGo' in target.dataset) void this.save();
  };

  private readonly onKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape') {
      event.preventDefault();
      this.close(null);
    } else if (event.key === 'Tab') this.keepTabInside(event);
    event.stopPropagation();
  };

  private keepTabInside(event: KeyboardEvent): void {
    const stops = [...this.box.querySelectorAll<HTMLElement>('button:not(:disabled)')];
    const at = stops.indexOf(document.activeElement as HTMLElement);
    if (event.shiftKey ? at > 0 : at >= 0 && at < stops.length - 1) return;
    event.preventDefault();
    stops[event.shiftKey ? stops.length - 1 : 0]?.focus();
  }

  private toggle(key: string): void {
    if (!this.picked.delete(key)) this.picked.add(key);
    this.error = '';
    this.show();
    [...this.box.querySelectorAll<HTMLElement>('[data-spl-pick]')].find((one) => one.dataset.splPick === key)?.focus({ preventScroll: true });
  }

  private async save(): Promise<void> {
    this.isBusy = true;
    this.error = '';
    this.show();
    const answer = await saveDrawings(this.split, this.ask.day, [...this.picked]);
    if (answer.ok) {
      if (answer.split) this.onSaved(answer.split);
      this.close(answer.split);
      return;
    }
    if (answer.status === 409) await this.readAgain();
    this.isBusy = false;
    this.error = answer.message;
    if (this.box.isConnected) this.show();
  }

  /** 그사이 주문이 바뀌었으면 최신 도면으로 다시 묻는다. 더 물을 것이 없으면 닫는다. */
  private async readAgain(): Promise<void> {
    const latest = await readSplit(this.split.order_id);
    if (!latest.ok) return;
    if (!latest.split?.ask) {
      this.close(latest.split);
      return;
    }
    this.split = latest.split;
    this.ask = latest.split.ask;
    for (const key of this.picked) if (!latest.split.files.some((drawing) => drawing.key === key)) this.picked.delete(key);
  }
}

/** 창을 띄운다. 물을 날이 더 있으면 이어서 묻고, 저장할 때마다 `onSaved` 를 부른다. 다 고르거나 나중으로 미루면 끝난다. */
export async function askDrawings(split: OrderSplit, onSaved: (saved: OrderSplit) => void): Promise<void> {
  const { ask } = split;
  if (!ask) return;
  const latest = await new Promise<OrderSplit | null>((resolve) => { new Sheet(split, ask, onSaved, resolve); });
  if (latest) await askDrawings(latest, onSaved);
}
