/** 협력사 입금 장부. 협력사를 고르면 다시 받고, 입금을 기록하거나 지운다. */
import { part } from '../lib/dom';
import { call } from '../lib/request';
import { drawLedger, today, type Ledger, type Payment } from './draw';

const REFUSED = '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.';

export function startLedger(root: HTMLElement): void {
  const api = String(root.getAttribute('data-api'));
  const form = part<HTMLFormElement>(root, '[data-pay-form]');
  const orgSel = part<HTMLSelectElement>(root, '[data-pay-org]');
  let state: Ledger | null = null;

  const field = (name: string): HTMLInputElement => form.elements.namedItem(name) as HTMLInputElement;

  function status(text: string): void { part(root, '[data-pay-status]').textContent = text || ''; }

  function draw(data: Ledger): void {
    state = data;
    drawLedger(root, data, remove);
  }

  /** 답을 받으면 장부를 다시 그리고 알림 글을 바꾼다. 막혔으면 까닭을 보이고 false 를 준다. */
  async function send(url: string, body?: object, done?: string): Promise<boolean> {
    const res = await call<Ledger>(url, body, REFUSED);
    if (!res.ok) { status(res.error); return false; }
    draw(res.data);
    if (done) status(done);
    return true;
  }

  async function remove(p: Payment): Promise<void> {
    const reason = window.prompt('입금을 지우는 이유를 적어 주세요.');
    if (reason) await send(api + '/' + p.id + '/void', { reason }, '입금을 지웠습니다.');
  }

  async function record(ev: Event): Promise<void> {
    ev.preventDefault();
    if (!state || !state.org_id) return;
    const btn = part<HTMLButtonElement>(form, 'button[type=submit]');
    btn.disabled = true;
    const saved = await send(api, { org_id: state.org_id, paid_on: field('paid_on').value, amount: field('amount').value,
      statement_id: field('statement_id').value || null, memo: field('memo').value }, '입금을 기록했습니다.');
    btn.disabled = false;
    if (!saved) return;
    field('amount').value = '';
    field('memo').value = '';
  }

  orgSel.addEventListener('change', function () { send(api + (orgSel.value ? '?org_id=' + orgSel.value : '')); });
  field('paid_on').value = today();
  form.addEventListener('submit', record);
  send(api);
}
