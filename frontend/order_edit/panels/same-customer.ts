/** 새 주문을 적는 중에 같은 고객의 진행 중인 주문이 있으면 알려 준다. */
import { erpIsDraftBackedOrder, erpResolveCurrentOrderId } from '../shared/order-id';

const TITLE = '이 고객의 진행 중인 주문이 있습니다';
const OPEN_LABEL = '그 주문 열기';
const PHONE_ID = 'erp-customer-phone';
const ADDRESS_ID = 'erp-address';
const ADDRESS_MODAL_ID = 'erpAddressSearchModal';
const EMPTY_CLASS = 'visually-hidden';

/** 서버가 알려 주는 진행 중 주문 한 건. */
interface SameOrder {
  order_id: number | string;
  stage_label?: string;
  construction_dates?: unknown;
  address?: string;
  url?: string;
}

interface Found {
  orders?: unknown;
  more?: number | string;
}

interface LookupReply {
  success?: boolean;
  data?: Found;
}

let box: HTMLElement | null = null;
let lookupUrl = '';
let lastKey: string | null = null;
let requestSeq = 0;
let denied = false;
let modalBound = false;

function fieldValue(id: string): string {
  const el = document.getElementById(id) as HTMLInputElement | null;
  return el ? String(el.value || '').trim() : '';
}

/** 쓰고 있는 주문이 아직 등록 전(초안)인가. 등록된 주문을 고칠 때는 묻지 않는다. */
function isNewOrder(): boolean {
  return !!erpIsDraftBackedOrder();
}

/** 빼야 할 자기 주문 번호(초안 줄 · 복사본). */
function currentOrderId(): number {
  return erpResolveCurrentOrderId() || parseInt(box?.getAttribute('data-order-id') || '0', 10) || 0;
}

/** 연-월-일 꼴의 날은 월/일로 줄인다. 꼴이 다르면 그대로 둔다. */
function shortDate(value: unknown): string {
  const match = /^(\d{4})-(\d{1,2})-(\d{1,2})/.exec(String(value || ''));
  return match ? Number(match[2]) + '/' + Number(match[3]) : String(value || '');
}

/** 주문 한 줄 글. 번호 · 단계 · 시공일 · 주소를 차례로 잇는다. */
function orderText(order: SameOrder): string {
  const parts = ['주문 #' + order.order_id];
  if (order.stage_label) parts.push(order.stage_label + ' 단계');
  const dates: unknown[] = Array.isArray(order.construction_dates) ? order.construction_dates : [];
  if (dates.length) parts.push('시공 ' + dates.map(shortDate).join(', '));
  if (order.address) parts.push(order.address);
  return parts.join(' · ');
}

function hide(): void {
  if (!box) return;
  box.classList.add(EMPTY_CLASS);
  box.textContent = '';
}

/** JSON 이 아닌 답(권한 밖 역할이 받는 로그인 화면 따위)이면 null. */
async function readJson(response: Response): Promise<LookupReply | null> {
  const type = response.headers.get('Content-Type') || '';
  if (type.indexOf('application/json') === -1) return null;
  try {
    return (await response.json()) as LookupReply;
  } catch (parseError) {
    return null;
  }
}

function titleNode(): HTMLDivElement {
  const title = document.createElement('div');
  title.className = 'fw-bold';
  const icon = document.createElement('i');
  icon.className = 'fas fa-triangle-exclamation me-1';
  icon.setAttribute('aria-hidden', 'true');
  title.appendChild(icon);
  title.appendChild(document.createTextNode(TITLE));
  return title;
}

function openLink(order: SameOrder, url: string): HTMLAnchorElement {
  const link = document.createElement('a');
  link.className = 'alert-link text-nowrap';
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener';
  link.textContent = OPEN_LABEL;
  link.setAttribute('aria-label', OPEN_LABEL + ' (주문 #' + order.order_id + ')');
  return link;
}

function orderRow(order: SameOrder): HTMLDivElement {
  const row = document.createElement('div');
  row.appendChild(document.createTextNode(orderText(order) + ' '));
  if (order.url) row.appendChild(openLink(order, order.url));
  return row;
}

function render(data: Found): void {
  const orders = Array.isArray(data.orders) ? (data.orders as SameOrder[]) : [];
  if (!orders.length) {
    hide();
    return;
  }
  const nodes: HTMLElement[] = [titleNode(), ...orders.map(orderRow)];
  const more = parseInt(String(data.more), 10) || 0;
  if (more > 0) {
    const rest = document.createElement('div');
    rest.className = 'small';
    rest.textContent = '외 ' + more + '건';
    nodes.push(rest);
  }
  if (!box) return;
  box.textContent = '';
  box.append(...nodes);
  box.classList.remove(EMPTY_CLASS);
}

/** 서버의 답을 화면에 옮긴다. mine 은 이 물음의 차례 번호다. */
async function show(response: Response, mine: number): Promise<void> {
  const data = response.status === 403 ? null : await readJson(response);
  if (response.status === 403 || data === null) {
    denied = true; // 막힌 역할이다. 이 화면에서는 다시 묻지 않는다.
    hide();
    return;
  }
  if (mine !== requestSeq) return; // 늦게 온 옛 답은 버린다.
  if (!response.ok || !data || !data.success) {
    hide();
    return;
  }
  render(data.data || {});
}

/** 서버에 물어 한 줄을 그린다. 같은 값이면 다시 묻지 않는다. */
async function lookup(phone: string, address: string): Promise<void> {
  if (denied) return;
  const orderId = currentOrderId();
  const key = [phone, address, orderId].join('|');
  if (key === lastKey) return;
  lastKey = key;
  const mine = ++requestSeq;
  if (!phone && !address) {
    hide();
    return;
  }
  const params = new URLSearchParams({ phone, address });
  if (orderId) params.set('exclude_order_id', String(orderId));
  try {
    const response = await fetch(lookupUrl + '?' + params.toString(), {
      credentials: 'same-origin',
      headers: { Accept: 'application/json' }
    });
    await show(response, mine);
  } catch (error) {
    if (mine === requestSeq) hide();
    console.warn('[erp-same-customer-notice] 진행 중 주문 확인 실패', error);
  }
}

function checkForm(): void {
  if (!box || !isNewOrder()) return;
  void lookup(fieldValue(PHONE_ID), fieldValue(ADDRESS_ID));
}

function bindFields(): void {
  [PHONE_ID, ADDRESS_ID].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener('blur', checkForm);
    el.addEventListener('change', checkForm);
  });
}

/** 주소 찾기 창에서 고른 주소는 칸을 벗어나지 않고 들어온다. 창이 닫힐 때 한 번 본다. */
function onModalHidden(event: Event): void {
  if (event.target instanceof Element && event.target.id === ADDRESS_MODAL_ID) checkForm();
}

/** 화면이 새로 그려질 때마다 부른다. 새 알림 자리면 처음부터 다시 시작한다. */
export function startSameCustomer(): void {
  const found = document.getElementById('erp-same-customer-notice');
  if (found && found === box) return;
  lookupUrl = found?.getAttribute('data-lookup-url') || '';
  box = lookupUrl ? found : null;
  lastKey = null;
  denied = false;
  requestSeq += 1; // 앞 화면에서 물은 답이 새 자리에 그려지지 않게 한다.
  if (!box) return;

  bindFields();
  if (!modalBound) {
    modalBound = true;
    document.addEventListener('hidden.bs.modal', onModalHidden); // perf-ok: 위 modalBound 표시로 탭마다 한 번만 묶는다
  }

  // 복사로 만든 주문에 왔을 때 한 번 본다. 원본이 아직 진행 중이면 그 주문이 걸린다.
  if (box.getAttribute('data-copy-arrival') === 'true') {
    void lookup(
      String(box.getAttribute('data-copy-phone') || '').trim(),
      String(box.getAttribute('data-copy-address') || '').trim()
    );
  }
}
