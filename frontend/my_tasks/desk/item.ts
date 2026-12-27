/** 서랍의 줄 하나. 할 일과 내 일정이 같은 꼴을 쓴다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderNo } from '../lib/parts';

export interface Item {
  title: Html;
  /** 제목 오른쪽 끝에 붙는 것. */
  badge?: Html;
  line: Html | readonly Html[];
  text?: string;
  picture?: Html;
  actions?: Html;
}

export function item({ title, badge = NOTHING, line, text, picture = NOTHING, actions }: Item): Html {
  return html`<div class="dwrd-it">
    <div class="dwrd-it-row">
      <div class="dwrd-it-main">
        <div class="dwrd-it-top">
          <span class="dwrd-it-title">${title}</span>
          ${badge.text ? html`<span class="dwrd-it-st">${badge}</span>` : NOTHING}
        </div>
        <div class="dwrd-it-ord">${line}</div>
        ${text ? html`<div class="dwrd-it-txt">${text}</div>` : NOTHING}
      </div>
      ${picture}
    </div>
    ${actions ? html`<div class="dwrd-it-acts">${actions}</div>` : NOTHING}
  </div>`;
}

export function who(id: number, name: string): Html {
  return html`<b>${name}</b> ${orderNo(id)}`;
}

/** 있는 것만 가운뎃점으로 잇는다. */
export function dotted(...parts: (Html | string)[]): Html[] {
  return parts.filter(Boolean).map((part, i) => html`${i ? ' · ' : ''}${part}`);
}
