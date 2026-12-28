/** 할 일 탭과 내 일정 탭이 함께 쓰는 조각. */
import { html, NOTHING, type Html } from '../../shell/html';
import { phoneAddress } from '../lib/links';

export function section(title: string, right: string, alert: Html, rows: readonly Html[]): Html {
  return html`<section class="foms-tower__fsec">
    <div class="foms-tower__fsec-head">
      <h3 class="foms-tower__fsec-title">${title}</h3>
      ${right ? html`<span class="foms-tower__fsec-amt">${right}</span>` : NOTHING}
    </div>
    ${alert.text ? html`<p class="foms-tower__fsec-alert">${alert}</p>` : NOTHING}
    <div class="foms-tower__field-list">${rows}</div>
  </section>`;
}

export function callLink(name: string, phone: string): Html {
  if (!phone) return NOTHING;
  return html`<a class="foms-tower__field-call" href="${phoneAddress(phone)}" aria-label="${name} 고객에게 전화">
    <i class="fas fa-phone" aria-hidden="true"></i>
  </a>`;
}
