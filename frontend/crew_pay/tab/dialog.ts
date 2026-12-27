/** 작은 입력 창. 추가 금액 · 시공비 고치기 · 확인 필요가 한 틀을 함께 쓴다. */

import { add, make, need } from './dom';
import { field, textArea } from './fields';
import { reload } from './load';
import type { Tab } from './state';

const SAVING = '저장하는 중입니다…';
const NEED_REASON = '까닭을 적어 주세요.';
const FIRST_FIELD = 'input:not([type="radio"]):not([type="checkbox"]), select, textarea';

/** 창 위의 안내 한 줄. 앞글을 굵게 하려면 나눠 적는다. */
export type ContextLine = string | { bold: string; text: string };

export interface DialogOptions {
  title: string;
  context?: readonly ContextLine[];
  build(body: HTMLElement): void;
  okText?: string;
  /** [저장] 옆에 둘 다른 단추. */
  altText?: string;
  /** 저장한다. 칸이 틀렸으면 안내 글을 단 Error 를 던진다. 끝나면 창을 닫고 자료를 다시 받는다. */
  onOk?(): unknown;
  onAlt?(): unknown;
  /** 창을 열 때와 칸이 바뀔 때마다 부른다. */
  onInput?(): void;
  /** 글을 돌려주면 [저장]을 막는다. 다른 단추는 막지 않는다. */
  check?(): string;
}

/** 칸을 그리고, 칸이 바뀔 때마다 미리 보기를 고치며 [저장]을 막을 까닭을 주는 양식. */
export interface DialogForm {
  draw(body: HTMLElement): void;
  refresh(): string;
}

/** 양식을 창에 잇는다. 저장하는 동안에는 check 를 부르지 않으므로, 그때 고친 칸도 미리 보기에 나오게 onInput 에서도 부른다. */
export function dialogOf(form: DialogForm): Pick<DialogOptions, 'build' | 'onInput' | 'check'> {
  return {
    build: (body) => { form.draw(body); },
    onInput: () => { form.refresh(); },
    check: () => form.refresh(),
  };
}

interface ReasonOptions extends Pick<DialogOptions, 'title' | 'context' | 'okText'> {
  /** 까닭 칸 위에 둘 안내. */
  hint?: string;
  run(reason: string): Promise<unknown>;
}

function contextRow(line: ContextLine): HTMLElement {
  if (typeof line === 'string') return make('div', 's-ip-dctx-line', line);
  return add(make('div', 's-ip-dctx-line'), make('b', '', line.bold), line.text);
}

/** 연 창 하나. 단추와 키를 덮어 이어, 여러 번 열어도 한 번 누를 때 한 번만 움직인다. */
class Dialog {
  private readonly backdrop: HTMLElement;
  private readonly body: HTMLElement;
  private readonly ok: HTMLButtonElement;
  private readonly alt: HTMLButtonElement;
  private busy = false;

  constructor(private readonly tab: Tab, private readonly options: DialogOptions) {
    this.backdrop = need(tab.root, 'dbackdrop');
    this.body = need(this.backdrop, 'dbody');
    this.ok = need(this.backdrop, 'dok');
    this.alt = need(this.backdrop, 'dalt');
  }

  open(): void {
    this.fill();
    this.listen();
    this.say('');
    this.options.onInput?.();
    this.lockOk();
    this.backdrop.hidden = false;
    this.body.querySelector<HTMLElement>(FIRST_FIELD)?.focus();
  }

  private fill(): void {
    const { title, context = [], okText, altText, build } = this.options;
    need(this.backdrop, 'dtitle').textContent = title;
    const box = need(this.backdrop, 'dsub');
    box.textContent = '';
    add(box, ...context.filter(Boolean).map(contextRow));
    box.hidden = !box.childNodes.length;
    this.body.textContent = '';
    build(this.body);
    this.ok.textContent = okText || '저장';
    this.alt.textContent = altText || '';
    this.alt.hidden = !altText;
  }

  private listen(): void {
    const { backdrop, options } = this;
    const changed = (): void => {
      options.onInput?.();
      this.lockOk();
    };
    this.ok.onclick = () => { if (!options.check?.()) void this.run(options.onOk); };
    this.alt.onclick = () => { void this.run(options.onAlt); };
    need(backdrop, 'dcancel').onclick = this.close;
    need(backdrop, 'dclose').onclick = this.close;
    backdrop.onmousedown = (event) => { if (event.target === backdrop) this.close(); };
    backdrop.oninput = changed;
    backdrop.onchange = changed;
    // 내역 창도 Esc 로 닫히므로 먼저 받아 이 창만 닫는다.
    document.addEventListener('keydown', this.closeOnEscape, true);
    this.tab.stops.push(this.stopListening);
  }

  private readonly closeOnEscape = (event: KeyboardEvent): void => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    this.close();
  };

  private readonly stopListening = (): void => {
    document.removeEventListener('keydown', this.closeOnEscape, true);
  };

  private readonly close = (): void => {
    this.backdrop.hidden = true;
    this.stopListening();
  };

  private say(text: string, bad = false): void {
    const box = need(this.backdrop, 'dmsg');
    box.textContent = text;
    box.classList.toggle('is-bad', bad);
  }

  private lockOk(): void {
    this.ok.disabled = this.busy || !!this.options.check?.();
  }

  /** 저장하는 동안에는 두 단추를 모두 막아 한 번만 보낸다. */
  private async run(save: (() => unknown) | undefined): Promise<void> {
    if (this.busy || !save) return;
    this.busy = true;
    this.ok.disabled = true;
    this.alt.disabled = true;
    this.say(SAVING);
    try {
      await save();
      this.close();
      await reload(this.tab);
    } catch (error) {
      this.say((error as Error).message, true);
    } finally {
      this.busy = false;
      this.alt.disabled = false;
      this.lockOk();
    }
  }
}

export function openDialog(tab: Tab, options: DialogOptions): void {
  new Dialog(tab, options).open();
}

/** 까닭만 받는 창. 까닭을 쓰기 전에는 단추가 막혀 있다. */
export function askReason(tab: Tab, { title, context, okText, hint, run }: ReasonOptions): void {
  const box = textArea('', '까닭');
  openDialog(tab, {
    title,
    context,
    okText,
    check: () => box.value.trim() ? '' : NEED_REASON,
    build: (body) => { add(body, hint ? make('p', 's-ip-hint', hint) : null, field('까닭 (꼭 적어 주세요)', box)); },
    onOk: () => run(box.value.trim()),
  });
}
