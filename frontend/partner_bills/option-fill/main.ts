/** 옵션 채우기 화면을 시작한다. 저장하면 명세서 목록으로 돌아간다. */
import { part } from '../lib/dom';
import { call } from '../lib/request';
import { startOnce } from '../lib/start';
import { collect, draw, type Order } from './fill';

async function start(root: HTMLElement): Promise<void> {
  const url = root.dataset.api + '/orders/' + root.dataset.order + '/options';
  const res = await call<Order>(url);
  if (!res.ok) {
    status(root, res.error);
    return;
  }
  const order = res.data;
  order.items.forEach(function (it) { Object.assign(it, { state: '', lines: [], customs: [] }); });
  part(root, '[data-pof-meta]').textContent = (order.customer_name || '') + ' · ' + order.stage + ' 단계 · ' + (order.confirmed
    ? '협력사가 이미 도면을 확정한 주문입니다. 저장하면 바로 발행 대기에 뜹니다.'
    : '저장하면 도면팀 전달 · 협력사 도면 확인 때 이 값을 이어서 씁니다(확정은 협력사가).');
  draw(root, order);
  const save = part<HTMLButtonElement>(root, '[data-pof-save]');
  save.hidden = !order.items.some(function (it) { return !it.filled; });
  save.addEventListener('click', function () { send(root, url, order, save); });
}

async function send(root: HTMLElement, url: string, order: Order, save: HTMLButtonElement): Promise<void> {
  const picked = collect(order);
  if ('error' in picked) {
    status(root, picked.error);
    return;
  }
  save.disabled = true;
  const out = await call(url, { items: picked.data });
  save.disabled = false;
  if (!out.ok) status(root, out.error);
  else window.location.href = root.dataset.list || '';
}

function status(root: HTMLElement, text: string): void { part(root, '[data-pof-status]').textContent = text || ''; }

startOnce('[data-pof-root]', start);
